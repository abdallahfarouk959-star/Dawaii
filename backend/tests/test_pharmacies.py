import asyncio
import math
from urllib.parse import parse_qs

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.services import pharmacies
from app.services.pharmacies import (
    CACHE_TTL_SECONDS,
    OVERPASS_MIRRORS,
    PharmacyService,
    haversine_distance,
    normalize_pharmacies,
)


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    async def sleep(self, delay):
        self.value += delay


def node(identifier=1, lat=30.001, lon=31.0, tags=None):
    return {"type": "node", "id": identifier, "lat": lat, "lon": lon, "tags": tags or {}}


def mock_upstream(monkeypatch, handler):
    real_client = httpx.AsyncClient
    calls = []

    async def handle(request):
        calls.append(request)
        result = handler(request)
        return await result if asyncio.iscoroutine(result) else result

    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs))
    return calls


def test_haversine_known_distances_and_antipodes():
    assert haversine_distance(30, 31, 30, 31) == 0
    assert haversine_distance(0, 0, 0, 1) == pytest.approx(111194.9266, rel=1e-8)
    assert haversine_distance(0, 179.999, 0, -179.999) == pytest.approx(222.38985, rel=1e-7)
    assert math.isfinite(haversine_distance(90, 0, -90, 180))


def test_nearby_normalizes_way_centers_and_sorts_exact_distances(client, monkeypatch):
    elements = [
        node(1, lat=30.02),
        {"type": "way", "id": 2, "center": {"lat": 30.001, "lon": 31.0}, "tags": {
            "name:ar": "  صيدلية   الشفاء  ", "name": "Generic", "name:en": "Al Shifa Pharmacy",
            "addr:street": "شارع النيل", "addr:district": "وسط البلد", "addr:city": "القاهرة",
            "contact:phone": "+20 100 000 0000", "opening_hours": "24/7",
        }},
        node(3, lat=30.0001),
    ]
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": elements}))
    response = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    data = payload["data"]
    assert (data["lat"], data["lon"], data["radius"], data["total"]) == (30, 31, 3000, 3)
    assert [item["id"] for item in data["items"]] == ["node/3", "way/2", "node/1"]
    way = data["items"][1]
    assert way["distance_m"] == pytest.approx(haversine_distance(30, 31, 30.001, 31))
    assert way["lat"] == 30.001 and way["lon"] == 31
    assert way["name"] == "صيدلية الشفاء" and way["name_en"] == "Al Shifa Pharmacy"
    assert way["address"] == "شارع النيل، وسط البلد، القاهرة"
    assert way["phone"] == "+20 100 000 0000" and way["is_24_7"] is True
    assert way["navigation_url"] == "https://www.google.com/maps/dir/?api=1&destination=30.001,31.0"
    query = parse_qs(calls[0].content.decode())["data"][0]
    assert 'node["amenity"="pharmacy"]' in query
    assert 'way["amenity"="pharmacy"]' in query
    assert "around:3100,30.0,31.0" in query and "out center tags;" in query
    assert "Dawaii" in calls[0].headers["User-Agent"]


@pytest.mark.parametrize(("tags", "name", "english"), [
    ({"name:ar": "عربي", "name": "Generic", "name:en": "English"}, "عربي", "English"),
    ({"name:ar": " ", "name": "Generic", "name:en": "English"}, "Generic", "English"),
    ({"name:en": "English"}, "English", None),
    ({"name": "English", "name:en": " english "}, "English", None),
    ({}, "صيدلية (بدون اسم مسجل)", None),
    ({"name": 123, "name:ar": []}, "صيدلية (بدون اسم مسجل)", None),
])
def test_arabic_first_names_and_missing_fields(tags, name, english):
    pharmacy = normalize_pharmacies([node(tags=tags)], 30, 31)[0]
    assert pharmacy.name == name and pharmacy.name_en == english
    assert pharmacy.address is None and pharmacy.phone is None and pharmacy.opening_hours is None
    assert pharmacy.is_24_7 is False


def test_normalization_rejects_invalid_geometry_and_preserves_distinct_osm_types():
    elements = [
        None, {}, {"type": []}, node(lat="nan"), node(lat=91), node(lon=181), node(lat=True),
        {"type": "way", "id": 4, "lat": 30, "lon": 31},
        {"type": "relation", "id": 5, "center": {"lat": 30, "lon": 31}},
        node(identifier=True), node(identifier=-1), node(tags={"amenity": "hospital"}),
        node(identifier=7), node(identifier=7),
        {"type": "way", "id": 7, "center": {"lat": 30, "lon": 31}},
    ]
    normalized = normalize_pharmacies(elements, 30, 31)
    assert {pharmacy.id for pharmacy in normalized} == {"node/7", "way/7"}


def test_phone_priority_clean_address_and_partial_24_hour_notation():
    pharmacy = normalize_pharmacies([node(tags={
        "phone": "123", "contact:phone": "456", "addr:street": "النيل",
        "addr:district": "النيل", "addr:city": " ", "opening_hours": "Mo-Fr 24/7",
    })], 30, 31)[0]
    assert pharmacy.phone == "123" and pharmacy.address == "النيل"
    assert pharmacy.is_24_7 is True


def test_cache_reuses_bucket_without_caching_limit_or_origin_distances(monkeypatch):
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={
        "elements": [node(1, lat=30.00004), node(2, lat=30.00044)]
    }))
    service = PharmacyService(Settings())

    async def scenario():
        first = await service.nearby(30.0001, 31, 3000, 1)
        second = await service.nearby(30.0004, 31, 3000, 60)
        assert [pharmacy.id for pharmacy in first.items] == ["node/1"]
        assert [pharmacy.id for pharmacy in second.items] == ["node/2", "node/1"]
        assert first.total == second.total == 2
        assert second.items[0].distance_m == pytest.approx(haversine_distance(30.0004, 31, 30.00044, 31))
        assert first.lat == 30.0001 and second.lat == 30.0004

    asyncio.run(scenario())
    assert len(calls) == 1


def test_rounding_buffer_keeps_edge_pharmacy_but_excludes_items_beyond_requested_radius(client, monkeypatch):
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={
        "elements": [node(1, lat=30.0048), node(2, lat=30.0051)]
    }))
    data = client.get("/api/v1/pharmacies/nearby?lat=30.00049&lon=31&radius=500").json()["data"]
    assert [item["id"] for item in data["items"]] == ["node/1"]
    assert data["items"][0]["distance_m"] < 500
    assert "around:600,30.0,31.0" in parse_qs(calls[0].content.decode())["data"][0]


@pytest.mark.parametrize(("radius", "limit", "expected_radius", "expected_length"), [
    (1, 0, 500, 1), (-100, -20, 500, 1), (999999, 999, 10000, 60),
])
def test_radius_and_limit_are_clamped(client, monkeypatch, radius, limit, expected_radius, expected_length):
    mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={
        "elements": [node(identifier, lat=30 + 0.00001 * identifier) for identifier in range(1, 71)]
    }))
    data = client.get(
        f"/api/v1/pharmacies/nearby?lat=30&lon=31&radius={radius}&limit={limit}"
    ).json()["data"]
    assert data["radius"] == expected_radius
    assert data["total"] == 70 and len(data["items"]) == expected_length


@pytest.mark.parametrize("query", [
    "lon=31", "lat=30", "lat=91&lon=31", "lat=-91&lon=31", "lat=30&lon=181",
    "lat=30&lon=-181", "lat=nan&lon=31", "lat=inf&lon=31", "lat=30&lon=-inf",
    "lat=x&lon=31", "lat=30&lon=31&radius=1.5", "lat=30&lon=31&limit=invalid",
])
def test_invalid_parameters_return_validation_envelope(client, query):
    response = client.get(f"/api/v1/pharmacies/nearby?{query}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("failure", ["timeout", "connect", 429, 500, 503, "invalid_json", "shape", "remark"])
def test_overpass_falls_back_to_next_mirror(client, monkeypatch, failure):
    def handler(request):
        if request.url.host == "overpass-api.de":
            if failure == "timeout":
                raise httpx.ReadTimeout("upstream private detail", request=request)
            if failure == "connect":
                raise httpx.ConnectError("upstream private detail", request=request)
            if failure == "invalid_json":
                return httpx.Response(200, text="not json")
            if failure == "shape":
                return httpx.Response(200, json={"elements": {}})
            if failure == "remark":
                return httpx.Response(200, json={"elements": [], "remark": "runtime timeout"})
            return httpx.Response(failure)
        return httpx.Response(200, json={"elements": [node()]})

    calls = mock_upstream(monkeypatch, handler)
    response = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31")
    assert response.status_code == 200
    assert [str(request.url) for request in calls] == list(OVERPASS_MIRRORS[:2])


def test_third_mirror_and_all_mirror_failures_return_clean_arabic_503(client, monkeypatch):
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(503, text="private upstream detail"))
    response = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31")
    assert [str(request.url) for request in calls] == list(OVERPASS_MIRRORS)
    assert response.status_code == 503
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "PHARMACIES_UNAVAILABLE"
    assert "تعذر" in response.json()["error"]["message"]
    assert "private" not in response.text
    client.get("/api/v1/pharmacies/nearby?lat=30&lon=31")
    assert len(calls) == 6


def test_third_mirror_can_succeed(client, monkeypatch):
    calls = mock_upstream(monkeypatch, lambda request: httpx.Response(
        200, json={"elements": [node()]}
    ) if request.url.host == "maps.mail.ru" else httpx.Response(429))
    assert client.get("/api/v1/pharmacies/nearby?lat=30&lon=31").status_code == 200
    assert [str(request.url) for request in calls] == list(OVERPASS_MIRRORS)


def test_successful_empty_results_are_cached_and_catalog_readiness_is_independent(client, monkeypatch):
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": []}))
    client.app.state.db_ready = False
    for _ in range(2):
        response = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31")
        assert response.status_code == 200
        assert response.json()["data"]["items"] == []
        assert response.json()["data"]["total"] == 0
    assert len(calls) == 1


def test_cache_ttl_and_memory_bound(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(pharmacies, "CACHE_MAX_ENTRIES", 2)
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": []}))
    service = PharmacyService(Settings(), clock=clock)

    async def scenario():
        await service.nearby(30, 31, 3000, 30)
        clock.value = CACHE_TTL_SECONDS - 1
        await service.nearby(30, 31, 3000, 30)
        assert len(calls) == 1
        clock.value = CACHE_TTL_SECONDS
        await service.nearby(30, 31, 3000, 30)
        assert len(calls) == 2
        await service.nearby(30.01, 31, 3000, 30)
        await service.nearby(30.02, 31, 3000, 30)
        assert len(service._pharmacy_cache) == 2
        await service.nearby(30, 31, 3000, 30)

    asyncio.run(scenario())
    assert len(calls) == 5


def test_concurrent_identical_queries_share_upstream_request(monkeypatch):
    async def handler(_):
        await asyncio.sleep(0)
        return httpx.Response(200, json={"elements": [node()]})

    calls = mock_upstream(monkeypatch, handler)
    service = PharmacyService(Settings())

    async def scenario():
        first, second = await asyncio.gather(
            service.nearby(30, 31, 3000, 30), service.nearby(30, 31, 3000, 10)
        )
        assert first.items == second.items

    asyncio.run(scenario())
    assert len(calls) == 1


def test_area_search_is_egypt_only_arabic_and_normalizes_coordinates(client, monkeypatch):
    def handler(request):
        assert request.method == "GET"
        assert request.url.params["format"] == "json"
        assert request.url.params["countrycodes"] == "eg"
        assert request.url.params["accept-language"] == "ar"
        assert request.url.params["limit"] == "5"
        assert "Dawaii" in request.headers["User-Agent"]
        return httpx.Response(200, json=[
            {"place_id": 100, "display_name": " القاهرة، مصر ", "lat": "30.0444", "lon": "31.2357",
             "address": {"country_code": "eg"}},
            {"place_id": 100, "display_name": "Duplicate", "lat": "30", "lon": "31"},
            {"place_id": 101, "display_name": "Invalid", "lat": "nan", "lon": "31"},
            {"place_id": 102, "display_name": "Invalid", "lat": "91", "lon": "31"},
            {"place_id": 103, "display_name": "France", "lat": "48", "lon": "2",
             "address": {"country_code": "fr"}},
            {"place_id": 104, "display_name": "Invalid", "lat": "30", "lon": "31",
             "address": {"country_code": None}},
        ])

    mock_upstream(monkeypatch, handler)
    response = client.get("/api/v1/pharmacies/areas", params={"q": "القاهرة"})
    assert response.status_code == 200
    assert response.json()["data"] == [
        {"id": "100", "display_name": "القاهرة، مصر", "lat": 30.0444, "lon": 31.2357}
    ]


def test_area_cache_empty_results_and_global_request_spacing(monkeypatch):
    clock = Clock()
    starts = []

    def handler(_):
        starts.append(clock())
        return httpx.Response(200, json=[])

    calls = mock_upstream(monkeypatch, handler)
    monkeypatch.setattr(pharmacies.asyncio, "sleep", clock.sleep)
    service = PharmacyService(Settings(), clock=clock)

    async def scenario():
        assert await service.areas(" Cairo ") == []
        assert await service.areas("cairo") == []
        await service.areas("Giza")
        clock.value += CACHE_TTL_SECONDS
        await service.areas("Cairo")

    asyncio.run(scenario())
    assert len(calls) == 3
    assert starts[1] - starts[0] >= 1
    assert starts[2] - starts[1] >= 1


@pytest.mark.parametrize("query", ["a", " ", "  ", "x" * 121, "\u2060\u200b"])
def test_area_query_validation(client, query):
    response = client.get("/api/v1/pharmacies/areas", params={"q": query})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("failure", ["timeout", 429, 503, "invalid_json", "shape"])
def test_area_upstream_errors_are_safe_arabic_503(client, monkeypatch, failure):
    def handler(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("private detail", request=request)
        if failure == "invalid_json":
            return httpx.Response(200, text="private detail")
        if failure == "shape":
            return httpx.Response(200, json={})
        return httpx.Response(failure, text="private detail")

    mock_upstream(monkeypatch, handler)
    response = client.get("/api/v1/pharmacies/areas?q=Cairo")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "GEOCODING_UNAVAILABLE"
    assert "تعذر" in response.json()["error"]["message"] and "private" not in response.text


@pytest.mark.parametrize("url", ["http://example.org/search", "https://user:secret@example.org/search", "https://example.org/search?q=x"])
def test_nominatim_provider_configuration_is_safe(url):
    with pytest.raises(ValidationError):
        Settings(nominatim_search_url=url)


def test_superset_radius_cache_hit_and_retry_after_on_503(client, monkeypatch):
    def handler(request):
        query = parse_qs(request.content.decode())["data"][0]
        if "31.0,31.0" in query:
            return httpx.Response(503)
        return httpx.Response(200, json={
            "elements": [node(1, lat=30.005), node(2, lat=30.02)]
        })

    calls = mock_upstream(monkeypatch, handler)
    wide = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31&radius=3000")
    assert wide.status_code == 200
    assert [item["id"] for item in wide.json()["data"]["items"]] == ["node/1", "node/2"]

    narrow = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31&radius=1000")
    assert narrow.status_code == 200
    assert [item["id"] for item in narrow.json()["data"]["items"]] == ["node/1"]
    assert len(calls) == 1

    failed = client.get("/api/v1/pharmacies/nearby?lat=31&lon=31&radius=1000")
    assert failed.status_code == 503
    assert int(failed.headers["retry-after"]) >= 1
