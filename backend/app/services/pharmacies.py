"""Merge bundled pharmacies with cached OSM lookups and proxy Egyptian area search."""

import asyncio
import json
import math
import re
import time
import unicodedata
from collections import OrderedDict, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

from ..config import Settings
from ..errors import AppError
from ..schemas import NearbyPharmaciesResponse, Pharmacy, PharmacyArea, PharmacyDistrict

OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
CACHE_TTL_SECONDS = 1800
CACHE_MAX_ENTRIES = 128
CACHE_GRID_BUFFER_M = 100
UPSTREAM_TIMEOUT_SECONDS = 5.5
PHARMACY_RETRY_AFTER_SECONDS = "15"
NOMINATIM_REQUEST_INTERVAL_SECONDS = 1.0
EARTH_RADIUS_M = 6_371_000
LOCAL_PHARMACIES_PATH = Path(__file__).resolve().parents[1] / "data" / "aswan_pharmacies.json"
DEDUPLICATION_DISTANCE_M = 50
PHARMACIES_UNAVAILABLE_AR = "تعذر تحميل الصيدليات القريبة مؤقتًا. يرجى المحاولة مرة أخرى أو اختيار منطقة أخرى."
LOCAL_FALLBACK_AR = (
    "تعذر تحديث نتائج OpenStreetMap مؤقتًا؛ تُعرض الصيدليات المحلية المتاحة ضمن النطاق والفلاتر المحددة."
)
AREAS_UNAVAILABLE_AR = "تعذر البحث عن المنطقة حاليًا. اختر مدينة من القائمة أو حاول مرة أخرى لاحقًا."
_INVISIBLE_CHARACTERS = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
_UNNAMED_PHARMACY_NAME = "صيدلية (بدون اسم مسجل)"
_GENERIC_NAME_WORDS = frozenset({
    "صيدليه", "صيدليات", "pharmacy", "pharmacies", "drugstore", "chemist",
    "dr", "doctor", "د", "دكتور", "الدكتور", "دكتوره", "الدكتوره",
})
_ARABIC_NAME_TRANSLATION = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ـ": "",
})


class _LocalPharmacy(BaseModel):
    """Validate the bundled dataset without guessing missing contact/service details."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    id: str = Field(pattern=r"^aswan-[1-9][0-9]*$")
    name: str = Field(min_length=1)
    district: str = Field(min_length=1)
    address: str = Field(min_length=1)
    phone: str | None = Field(default=None, min_length=1)
    opening_hours: str | None = Field(default=None, min_length=1)
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    is_24_7: bool | None = None
    has_delivery: bool | None = None


def load_local_pharmacies(path: Path = LOCAL_PHARMACIES_PATH) -> tuple[Pharmacy, ...]:
    """Load once per service; malformed deployment data must not silently disappear."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not payload:
        raise ValueError("The bundled pharmacy dataset must be a nonempty list.")
    records = [_LocalPharmacy.model_validate(row) for row in payload]
    if len({record.id for record in records}) != len(records):
        raise ValueError("The bundled pharmacy dataset contains duplicate IDs.")
    return tuple(
        Pharmacy(
            id=f"local:{record.id}",
            name=record.name,
            name_en=None,
            lat=record.lat,
            lon=record.lon,
            distance_m=0,
            address=record.address,
            phone=record.phone,
            opening_hours=record.opening_hours,
            # This existing boolean means "recorded as 24/7", not verified open now.
            is_24_7=record.is_24_7 is True,
            navigation_url=f"https://www.google.com/maps/dir/?api=1&destination={record.lat},{record.lon}",
            district=record.district,
            has_delivery=record.has_delivery,
        )
        for record in records
    )


def _local_districts(pharmacies: tuple[Pharmacy, ...]) -> tuple[PharmacyDistrict, ...]:
    groups: dict[str, list[Pharmacy]] = defaultdict(list)
    for pharmacy in pharmacies:
        if pharmacy.district:
            groups[pharmacy.district].append(pharmacy)
    return tuple(
        PharmacyDistrict(
            district=district,
            lat=math.fsum(pharmacy.lat for pharmacy in members) / len(members),
            lon=math.fsum(pharmacy.lon for pharmacy in members) / len(members),
        )
        for district, members in sorted(groups.items())
    )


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


def _delivery(value: Any) -> bool | None:
    normalized = (_text(value) or "").casefold()
    if normalized in {"yes", "true", "1"}:
        return True
    if normalized in {"no", "false", "0"}:
        return False
    return None


def _name_words(name: str) -> tuple[str, ...]:
    if name == _UNNAMED_PHARMACY_NAME:
        return ()
    normalized = unicodedata.normalize("NFKD", name.casefold()).translate(_ARABIC_NAME_TRANSLATION)
    normalized = "".join(character for character in normalized if not unicodedata.combining(character))
    return tuple(word for word in re.findall(r"[^\W_]+", normalized) if word not in _GENERIC_NAME_WORDS)


def _name_variants(pharmacy: Pharmacy) -> set[tuple[str, ...]]:
    variants = set()
    for name in (pharmacy.name, pharmacy.name_en):
        if name and name != _UNNAMED_PHARMACY_NAME:
            # Bilingual bundled labels may put the English name in parentheses.
            labels = [name, re.sub(r"\([^()]*\)", "", name), *re.findall(r"\(([^()]+)\)", name)]
            variants.update(words for label in labels if (words := _name_words(label)))
    return variants


def _one_edit_apart(first: str, second: str) -> bool:
    if abs(len(first) - len(second)) > 1:
        return False
    left = right = differences = 0
    while left < len(first) and right < len(second):
        if first[left] == second[right]:
            left += 1
            right += 1
            continue
        differences += 1
        if differences > 1:
            return False
        if len(first) >= len(second):
            left += 1
        if len(second) >= len(first):
            right += 1
    return differences + (left < len(first) or right < len(second)) <= 1


def _similar_name_words(first: tuple[str, ...], second: tuple[str, ...]) -> bool:
    if not first or not second:
        return False
    if min(len(first), len(second)) == 1 and len(first) != len(second):
        # A shared common first name must not swallow a distinct multiword pharmacy.
        return False
    unmatched = list(second)
    matches = 0
    for word in first:
        for index, other in enumerate(unmatched):
            if word == other or (min(len(word), len(other)) >= 4 and _one_edit_apart(word, other)):
                unmatched.pop(index)
                matches += 1
                break
    return matches / max(len(first), len(second)) >= 0.75


def _same_pharmacy(first: Pharmacy, second: Pharmacy) -> bool:
    if haversine_distance(first.lat, first.lon, second.lat, second.lon) > DEDUPLICATION_DISTANCE_M:
        return False
    return any(
        _similar_name_words(left, right)
        for left in _name_variants(first)
        for right in _name_variants(second)
    )


def _merge_pharmacies(local: list[Pharmacy], upstream: list[Pharmacy]) -> list[Pharmacy]:
    """Prefer bundled identity/coordinates; fill absent metadata from matching OSM rows."""
    merged: list[Pharmacy] = []
    for pharmacy in [*local, *sorted(upstream, key=lambda item: item.id)]:
        for index, known in enumerate(merged):
            if known.id == pharmacy.id or _same_pharmacy(known, pharmacy):
                updates = {
                    field: getattr(known, field) or getattr(pharmacy, field)
                    for field in ("name_en", "address", "phone", "opening_hours", "district")
                }
                updates["has_delivery"] = (
                    known.has_delivery if known.has_delivery is not None else pharmacy.has_delivery
                )
                updates["is_24_7"] = (
                    known.is_24_7 if known.opening_hours is not None or known.is_24_7 else pharmacy.is_24_7
                )
                merged[index] = known.model_copy(update=updates)
                break
        else:
            merged.append(pharmacy)
    return merged


def _within_radius(pharmacies: tuple[Pharmacy, ...], lat: float, lon: float, radius: int) -> list[Pharmacy]:
    nearby = []
    for pharmacy in pharmacies:
        distance = haversine_distance(lat, lon, pharmacy.lat, pharmacy.lon)
        if distance <= radius:
            nearby.append(pharmacy.model_copy(update={"distance_m": distance}))
    return nearby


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
            or _UNNAMED_PHARMACY_NAME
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
            district=_text(tags.get("addr:district")) or _text(tags.get("addr:suburb")),
            has_delivery=_delivery(tags.get("delivery")),
        )
    return tuple(pharmacies.values())


class PharmacyService:
    def __init__(self, settings: Settings, *, clock: Callable[[], float] = time.monotonic) -> None:
        self.settings = settings
        self.clock = clock
        self._local_pharmacies = load_local_pharmacies()
        self._districts = _local_districts(self._local_pharmacies)
        self._pharmacy_cache: OrderedDict[
            tuple[float, float, int], tuple[float, tuple[Pharmacy, ...]]
        ] = OrderedDict()
        self._area_cache: OrderedDict[str, tuple[float, tuple[PharmacyArea, ...]]] = OrderedDict()
        self._in_flight: dict[tuple[float, float, int], asyncio.Task[tuple[Pharmacy, ...]]] = {}
        self._area_lock = asyncio.Lock()
        self._last_area_request: float | None = None

    def _cached_pharmacies(self, key: tuple[float, float, int]) -> tuple[Pharmacy, ...] | None:
        now = self.clock()
        cached = self._pharmacy_cache.get(key)
        if cached is not None:
            expires, pharmacies = cached
            if expires <= now:
                self._pharmacy_cache.pop(key, None)
            else:
                self._pharmacy_cache.move_to_end(key)
                return pharmacies

        lat_bucket, lon_bucket, radius = key
        best_key: tuple[float, float, int] | None = None
        best_pharmacies: tuple[Pharmacy, ...] | None = None
        expired_keys: list[tuple[float, float, int]] = []
        for cached_key, (expires, pharmacies) in self._pharmacy_cache.items():
            if expires <= now:
                expired_keys.append(cached_key)
                continue
            if (
                cached_key[0] == lat_bucket
                and cached_key[1] == lon_bucket
                and cached_key[2] >= radius
            ):
                if best_key is None or cached_key[2] < best_key[2]:
                    best_key = cached_key
                    best_pharmacies = pharmacies
        for expired_key in expired_keys:
            self._pharmacy_cache.pop(expired_key, None)
        if best_key is not None and best_pharmacies is not None:
            self._pharmacy_cache.move_to_end(best_key)
            return best_pharmacies
        return None

    async def nearby(
        self,
        lat: float,
        lon: float,
        radius: int,
        limit: int,
        *,
        only_24_hours: bool = False,
        only_delivery: bool = False,
    ) -> NearbyPharmaciesResponse:
        radius = min(10000, max(500, radius))
        limit = min(60, max(1, limit))
        local = _within_radius(self._local_pharmacies, lat, lon, radius)
        warnings = []
        key = (round(lat, 3), round(lon, 3), radius)
        try:
            pharmacies = self._cached_pharmacies(key)
            if pharmacies is None:
                task = self._in_flight.get(key)
                if task is None or task.get_loop() is not asyncio.get_running_loop():
                    if len(self._in_flight) >= 16:
                        raise AppError(
                            503,
                            "PHARMACIES_UNAVAILABLE",
                            PHARMACIES_UNAVAILABLE_AR,
                            headers={"Retry-After": PHARMACY_RETRY_AFTER_SECONDS},
                        )
                    task = asyncio.create_task(self._fetch_pharmacies(key))
                    self._in_flight[key] = task
                    task.add_done_callback(lambda finished, cache_key=key: self._finish_fetch(cache_key, finished))
                pharmacies = await asyncio.shield(task)
        except AppError as error:
            if error.status != 503 or error.code != "PHARMACIES_UNAVAILABLE" or not local:
                raise
            pharmacies = ()
            warnings.append(LOCAL_FALLBACK_AR)

        # Filter geography before deduplication so an out-of-radius local record
        # cannot hide an in-radius OSM counterpart. Never mutate cached distances.
        nearby = _merge_pharmacies(local, _within_radius(pharmacies, lat, lon, radius))
        nearby = [
            pharmacy for pharmacy in nearby
            if (not only_24_hours or pharmacy.is_24_7)
            # Preserve unknown delivery availability; exclude only recorded "no".
            and (not only_delivery or pharmacy.has_delivery is not False)
        ]
        nearby.sort(key=lambda pharmacy: (pharmacy.distance_m, pharmacy.id))
        return NearbyPharmaciesResponse(
            lat=lat,
            lon=lon,
            radius=radius,
            total=len(nearby),
            items=nearby[:limit],
            districts=list(self._districts),
            warnings=warnings,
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
            "[out:json][timeout:5];("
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
        raise AppError(
            503,
            "PHARMACIES_UNAVAILABLE",
            PHARMACIES_UNAVAILABLE_AR,
            headers={"Retry-After": PHARMACY_RETRY_AFTER_SECONDS},
        )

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
            raise AppError(
                503,
                "GEOCODING_UNAVAILABLE",
                AREAS_UNAVAILABLE_AR,
                headers={"Retry-After": PHARMACY_RETRY_AFTER_SECONDS},
            ) from error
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
