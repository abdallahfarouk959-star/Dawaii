"""Cached OpenStreetMap pharmacy lookup and submit-only Egyptian area search."""

import asyncio
import math
import re
import time
import unicodedata
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

import httpx

from ..config import Settings
from ..errors import AppError
from ..schemas import NearbyPharmaciesResponse, Pharmacy, PharmacyArea

OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
CACHE_TTL_SECONDS = 1800
CACHE_MAX_ENTRIES = 128
CACHE_GRID_BUFFER_M = 100
UPSTREAM_TIMEOUT_SECONDS = 8.0
NOMINATIM_REQUEST_INTERVAL_SECONDS = 1.0
EARTH_RADIUS_M = 6_371_000
PHARMACIES_UNAVAILABLE_AR = "تعذر تحميل الصيدليات القريبة مؤقتًا. يرجى المحاولة مرة أخرى أو اختيار منطقة أخرى."
AREAS_UNAVAILABLE_AR = "تعذر البحث عن المنطقة حاليًا. اختر مدينة من القائمة أو حاول مرة أخرى لاحقًا."
_INVISIBLE_CHARACTERS = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")


def haversine_distance(lat: float, lon: float, other_lat: float, other_lon: float) -> float:
    latitude_delta = math.radians(other_lat - lat)
    longitude_delta = math.radians(other_lon - lon)
    a = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(math.radians(lat))
        * math.cos(math.radians(other_lat))
        * math.sin(longitude_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(_INVISIBLE_CHARACTERS.sub("", value).split())
    return cleaned or None


def _coordinate(value: Any, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        coordinate = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return coordinate if math.isfinite(coordinate) and minimum <= coordinate <= maximum else None


def normalize_pharmacies(elements: list[Any], lat: float, lon: float) -> tuple[Pharmacy, ...]:
    pharmacies: dict[str, Pharmacy] = {}
    for element in elements:
        if not isinstance(element, dict) or element.get("type") not in ("node", "way"):
            continue
        osm_id = element.get("id")
        if isinstance(osm_id, bool) or not isinstance(osm_id, int) or osm_id < 1:
            continue
        position = element if element["type"] == "node" else element.get("center")
        if not isinstance(position, dict):
            continue
        latitude = _coordinate(position.get("lat"), -90, 90)
        longitude = _coordinate(position.get("lon"), -180, 180)
        if latitude is None or longitude is None:
            continue
        tags = element.get("tags")
        if not isinstance(tags, dict):
            tags = {}
        if tags.get("amenity") not in (None, "pharmacy"):
            continue
        name = (
            _text(tags.get("name:ar"))
            or _text(tags.get("name"))
            or _text(tags.get("name:en"))
            or "صيدلية (بدون اسم مسجل)"
        )
        english_name = _text(tags.get("name:en"))
        if english_name and english_name.casefold() == name.casefold():
            english_name = None
        address_parts = [
            part
            for key in ("addr:street", "addr:district", "addr:city")
            if (part := _text(tags.get(key))) is not None
        ]
        address = "، ".join(dict.fromkeys(address_parts)) or None
        opening_hours = _text(tags.get("opening_hours"))
        identifier = f"{element['type']}/{osm_id}"
        pharmacies[identifier] = Pharmacy(
            id=identifier,
            name=name,
            name_en=english_name,
            lat=latitude,
            lon=longitude,
            distance_m=haversine_distance(lat, lon, latitude, longitude),
            address=address,
            phone=_text(tags.get("phone")) or _text(tags.get("contact:phone")),
            opening_hours=opening_hours,
            is_24_7=opening_hours is not None and "24/7" in opening_hours,
            navigation_url=f"https://www.google.com/maps/dir/?api=1&destination={latitude},{longitude}",
        )
    return tuple(pharmacies.values())


class PharmacyService:
    def __init__(self, settings: Settings, *, clock: Callable[[], float] = time.monotonic) -> None:
        self.settings = settings
        self.clock = clock
        self._pharmacy_cache: OrderedDict[
            tuple[float, float, int], tuple[float, tuple[Pharmacy, ...]]
        ] = OrderedDict()
        self._area_cache: OrderedDict[str, tuple[float, tuple[PharmacyArea, ...]]] = OrderedDict()
        self._in_flight: dict[tuple[float, float, int], asyncio.Task[tuple[Pharmacy, ...]]] = {}
        self._area_lock = asyncio.Lock()
        self._last_area_request: float | None = None

    def _cached_pharmacies(self, key: tuple[float, float, int]) -> tuple[Pharmacy, ...] | None:
        cached = self._pharmacy_cache.get(key)
        if cached is None:
            return None
        expires, pharmacies = cached
        if expires <= self.clock():
            self._pharmacy_cache.pop(key, None)
            return None
        self._pharmacy_cache.move_to_end(key)
        return pharmacies

    async def nearby(self, lat: float, lon: float, radius: int, limit: int) -> NearbyPharmaciesResponse:
        radius = min(10000, max(500, radius))
        limit = min(60, max(1, limit))
        key = (round(lat, 3), round(lon, 3), radius)
        pharmacies = self._cached_pharmacies(key)
        if pharmacies is None:
            task = self._in_flight.get(key)
            if task is None or task.get_loop() is not asyncio.get_running_loop():
                if len(self._in_flight) >= 16:
                    raise AppError(503, "PHARMACIES_UNAVAILABLE", PHARMACIES_UNAVAILABLE_AR)
                task = asyncio.create_task(self._fetch_pharmacies(key))
                self._in_flight[key] = task
                task.add_done_callback(lambda finished, cache_key=key: self._finish_fetch(cache_key, finished))
            pharmacies = await asyncio.shield(task)
        nearby = []
        for pharmacy in pharmacies:
            distance = haversine_distance(lat, lon, pharmacy.lat, pharmacy.lon)
            if distance <= radius:
                nearby.append(pharmacy.model_copy(update={"distance_m": distance}))
        nearby.sort(key=lambda pharmacy: (pharmacy.distance_m, pharmacy.id))
        return NearbyPharmaciesResponse(
            lat=lat, lon=lon, radius=radius, total=len(nearby), items=nearby[:limit]
        )

    def _finish_fetch(self, key: tuple[float, float, int], task: asyncio.Task[tuple[Pharmacy, ...]]) -> None:
        if self._in_flight.get(key) is task:
            self._in_flight.pop(key, None)
        if not task.cancelled():
            task.exception()

    async def _fetch_pharmacies(self, key: tuple[float, float, int]) -> tuple[Pharmacy, ...]:
        lat, lon, radius = key
        upstream_radius = radius + CACHE_GRID_BUFFER_M
        query = (
            "[out:json][timeout:7];("
            f'node["amenity"="pharmacy"](around:{upstream_radius},{lat},{lon});'
            f'way["amenity"="pharmacy"](around:{upstream_radius},{lat},{lon});'
            ");out center tags;"
        )
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(UPSTREAM_TIMEOUT_SECONDS, connect=3.0),
            headers={"User-Agent": self.settings.osm_user_agent, "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            for mirror in OVERPASS_MIRRORS:
                try:
                    response = await asyncio.wait_for(
                        client.post(mirror, data={"data": query}), timeout=UPSTREAM_TIMEOUT_SECONDS
                    )
                    response.raise_for_status()
                    payload = response.json()
                    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
                        continue
                    if payload.get("remark"):
                        continue
                    pharmacies = normalize_pharmacies(payload["elements"], lat, lon)
                except (httpx.HTTPError, TimeoutError, ValueError, TypeError):
                    continue
                self._pharmacy_cache[key] = (self.clock() + CACHE_TTL_SECONDS, pharmacies)
                self._pharmacy_cache.move_to_end(key)
                while len(self._pharmacy_cache) > CACHE_MAX_ENTRIES:
                    self._pharmacy_cache.popitem(last=False)
                return pharmacies
        raise AppError(503, "PHARMACIES_UNAVAILABLE", PHARMACIES_UNAVAILABLE_AR)

    def _cached_areas(self, key: str) -> tuple[PharmacyArea, ...] | None:
        cached = self._area_cache.get(key)
        if cached is None:
            return None
        expires, areas = cached
        if expires <= self.clock():
            self._area_cache.pop(key, None)
            return None
        self._area_cache.move_to_end(key)
        return areas

    async def areas(self, query: str) -> list[PharmacyArea]:
        cleaned = _text(unicodedata.normalize("NFKC", query)) or ""
        if not 2 <= len(cleaned) <= 120:
            raise AppError(422, "VALIDATION_ERROR", "اكتب اسم منطقة من حرفين إلى ١٢٠ حرفًا.")
        key = cleaned.casefold()
        cached = self._cached_areas(key)
        if cached is not None:
            return list(cached)
        async with self._area_lock:
            cached = self._cached_areas(key)
            if cached is not None:
                return list(cached)
            if self._last_area_request is not None:
                delay = NOMINATIM_REQUEST_INTERVAL_SECONDS - (self.clock() - self._last_area_request)
                if delay > 0:
                    await asyncio.sleep(delay)
            self._last_area_request = self.clock()
            areas = await self._fetch_areas(cleaned)
            self._area_cache[key] = (self.clock() + CACHE_TTL_SECONDS, tuple(areas))
            self._area_cache.move_to_end(key)
            while len(self._area_cache) > CACHE_MAX_ENTRIES:
                self._area_cache.popitem(last=False)
            return areas

    async def _fetch_areas(self, query: str) -> list[PharmacyArea]:
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(UPSTREAM_TIMEOUT_SECONDS, connect=3.0),
                headers={"User-Agent": self.settings.osm_user_agent, "Accept": "application/json"},
                follow_redirects=False,
            ) as client:
                response = await asyncio.wait_for(
                    client.get(self.settings.nominatim_search_url, params={
                        "format": "json",
                        "countrycodes": "eg",
                        "q": query,
                        "accept-language": "ar",
                        "limit": "5",
                        "addressdetails": "1",
                    }),
                    timeout=UPSTREAM_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, list):
                    raise ValueError("Invalid area response")
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError) as error:
            raise AppError(503, "GEOCODING_UNAVAILABLE", AREAS_UNAVAILABLE_AR) from error
        areas = []
        identifiers = set()
        for element in payload:
            if not isinstance(element, dict):
                continue
            latitude = _coordinate(element.get("lat"), -90, 90)
            longitude = _coordinate(element.get("lon"), -180, 180)
            name = _text(element.get("display_name"))
            address = element.get("address")
            if isinstance(address, dict):
                country_code = _text(address.get("country_code", "eg"))
                if country_code is None or country_code.casefold() != "eg":
                    continue
            if latitude is None or longitude is None or name is None:
                continue
            place_id = element.get("place_id")
            if isinstance(place_id, bool) or not isinstance(place_id, (int, str)):
                continue
            identifier = str(place_id)
            if not identifier or identifier in identifiers:
                continue
            identifiers.add(identifier)
            areas.append(PharmacyArea(id=identifier, display_name=name, lat=latitude, lon=longitude))
            if len(areas) >= 5:
                break
        return areas
