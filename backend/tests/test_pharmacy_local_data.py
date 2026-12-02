"""Regression coverage for the backend-owned Aswan pharmacy catalog."""

import asyncio
import json

import httpx
import pytest

from app.config import Settings
from app.schemas import Pharmacy
from app.services import pharmacies
from app.services.pharmacies import PharmacyService, _merge_pharmacies, haversine_distance, normalize_pharmacies

from .test_pharmacies import mock_upstream, node


def local_pharmacy(identifier="local:test-1", name="صيدلية الدكتور أحمد حسن", **values):
    fields = {
        "id": identifier,
        "name": name,
        "name_en": None,
        "lat": 30.0,
        "lon": 31.0,
        "distance_m": 0,
        "address": None,
        "phone": None,
        "opening_hours": None,
        "is_24_7": False,
        "navigation_url": "https://www.google.com/maps/dir/?api=1&destination=30.0,31.0",
        "district": "حي النيل",
        "has_delivery": None,
    }
    fields.update(values)
    return Pharmacy(**fields)


def with_local_pharmacies(monkeypatch, *records):
    monkeypatch.setattr(pharmacies, "load_local_pharmacies", lambda: tuple(records))


@pytest.mark.parametrize("changes", [
    {"lat": 91.0}, {"lon": -181.0}, {"lat": float("nan")}, {"phone": 123}, {"has_delivery": "yes"},
])
def test_local_loader_rejects_invalid_coordinates_and_metadata(tmp_path, changes):
    records = json.loads(pharmacies.LOCAL_PHARMACIES_PATH.read_text(encoding="utf-8"))[:1]
    records[0].update(changes)
    source = tmp_path / "pharmacies.json"
    source.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError):
        pharmacies.load_local_pharmacies(source)


def test_local_loader_rejects_duplicate_source_ids(tmp_path):
    records = json.loads(pharmacies.LOCAL_PHARMACIES_PATH.read_text(encoding="utf-8"))[:1] * 2
    source = tmp_path / "pharmacies.json"
    source.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate IDs"):
        pharmacies.load_local_pharmacies(source)


def test_backend_seed_preserves_all_38_pharmacies_and_source_fields(client, monkeypatch):
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": []}))
    response = client.get(
        "/api/v1/pharmacies/nearby", params={"lat": 24.04, "lon": 32.88, "radius": 10000, "limit": 60}
    )
    assert response.status_code == 200
    data = response.json()["data"]
    records = {record["id"]: record for record in data["items"]}
    assert data["total"] == len(records) == 38
    assert set(records) == {f"local:aswan-{index}" for index in range(1, 39)}
    first = records["local:aswan-1"]
    assert first["name"] == "صيدلية الإخوة"
    assert first["district"] == "أبو الريش قبلي - أول أسوان"
    assert first["address"] == "أبو الريش قبلي، أول أسوان، محافظة أسوان 81511"
    assert first["phone"] == "01115355986"
    assert first["opening_hours"] == "يغلق عند 1 ص"
    assert first["lat"] == 24.099013765112662
    assert first["lon"] == 32.901572925254904
    assert first["is_24_7"] is False and first["has_delivery"] is None
    assert records["local:aswan-2"]["has_delivery"] is True
    assert records["local:aswan-3"]["phone"] is None
    assert records["local:aswan-3"]["opening_hours"] is None
    assert records["local:aswan-3"]["has_delivery"] is None
    assert records["local:aswan-6"]["is_24_7"] is True
    assert records["local:aswan-6"]["opening_hours"] == "مفتوح على مدار الساعة"
    assert data["warnings"] == []
    assert all(record["distance_m"] <= 10000 for record in records.values())
    assert [record["distance_m"] for record in data["items"]] == sorted(
        record["distance_m"] for record in records.values()
    )
    assert calls == []


def test_district_centers_cover_entire_seed_independent_of_limit_and_origin(client, monkeypatch):
    mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": []}))
    full = client.get(
        "/api/v1/pharmacies/nearby", params={"lat": 24.04, "lon": 32.88, "radius": 10000, "limit": 60}
    ).json()["data"]
    far = client.get(
        "/api/v1/pharmacies/nearby", params={"lat": 30, "lon": 31, "radius": 500, "limit": 1}
    ).json()["data"]
    assert full["districts"] == far["districts"]
    districts = {record["district"]: record for record in full["districts"]}
    assert set(districts) == {record["district"] for record in full["items"]}
    for name, district in districts.items():
        members = [record for record in full["items"] if record["district"] == name]
        assert district["lat"] == pytest.approx(sum(record["lat"] for record in members) / len(members))
        assert district["lon"] == pytest.approx(sum(record["lon"] for record in members) / len(members))


def test_merge_deduplicates_nearby_arabic_variants_and_enriches_local_metadata():
    local = local_pharmacy()
    upstream = normalize_pharmacies([
        node(1, lat=30.0001, tags={
            "name": "صيدليه د. احمد حسن", "phone": "01234567890", "delivery": "yes",
            "addr:street": "شارع النيل", "addr:district": "منطقة من الخرائط",
        }),
        node(2, lat=30.001, tags={"name": "صيدلية الدكتور أحمد حسن"}),
        node(3, lat=30.00005, tags={"name": "صيدلية أحمد علي"}),
    ], 30, 31)
    records = {record.id: record for record in _merge_pharmacies([local], list(upstream))}
    assert len(records) == 3
    assert set(records) == {"local:test-1", "node/2", "node/3"}
    merged = records["local:test-1"]
    assert merged.name == local.name
    assert merged.lat == local.lat and merged.lon == local.lon
    assert merged.phone == "01234567890" and merged.has_delivery is True
    assert merged.address == "شارع النيل، منطقة من الخرائط"
    assert merged.district == "حي النيل" and merged.distance_m == 0


def test_deduplication_uses_english_alias_when_primary_name_is_arabic():
    local = local_pharmacy(name="David Major Pharmacy")
    upstream = normalize_pharmacies([
        node(1, lat=30.0001, tags={"name:ar": "صيدلية ديفيد ماجور", "name:en": "DAVID MAJOR PHARMACY"}),
    ], 30, 31)
    merged = _merge_pharmacies([local], list(upstream))
    assert [record.id for record in merged] == ["local:test-1"]


def test_common_single_token_does_not_merge_distinct_nearby_pharmacies():
    local = local_pharmacy(name="صيدلية أحمد")
    upstream = normalize_pharmacies([
        node(1, lat=30.0001, tags={"name": "صيدلية أحمد حسن"}),
    ], 30, 31)
    merged = _merge_pharmacies([local], list(upstream))
    assert len(merged) == 2
    assert {record.id for record in merged} == {"local:test-1", "node/1"}


def test_unnamed_pharmacies_do_not_merge_using_placeholder_parenthetical_alias(client, monkeypatch):
    with_local_pharmacies(monkeypatch)
    mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": [
        node(1, lat=30.0001),
        node(2, lat=30.0002),
        {"type": "way", "id": 3, "center": {"lat": 30.0003, "lon": 31}, "tags": {}},
    ]}))
    data = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31&radius=500").json()["data"]
    assert data["total"] == 3
    assert {record["id"] for record in data["items"]} == {"node/1", "node/2", "way/3"}
    assert {record["name"] for record in data["items"]} == {"صيدلية (بدون اسم مسجل)"}


def test_outside_radius_local_record_does_not_suppress_inside_osm_record(client, monkeypatch):
    with_local_pharmacies(monkeypatch, local_pharmacy(lat=30.0046))
    mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": [
        node(1, lat=30.0044, tags={"name": "صيدلية الدكتور أحمد حسن"}),
    ]}))
    data = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31&radius=500").json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["id"] == "node/1"
    assert data["items"][0]["distance_m"] == pytest.approx(haversine_distance(30, 31, 30.0044, 31))


@pytest.mark.parametrize("failure", ["timeout", 503])
def test_local_records_skip_overpass_even_when_upstream_is_unavailable(client, monkeypatch, failure):
    def handler(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("private upstream detail", request=request)
        return httpx.Response(failure, text="private upstream detail")

    calls = mock_upstream(monkeypatch, handler)
    response = client.get(
        "/api/v1/pharmacies/nearby", params={"lat": 24.0889, "lon": 32.8998, "radius": 3000, "limit": 60}
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["items"] and data["total"] == len(data["items"])
    assert all(record["id"].startswith("local:aswan-") for record in data["items"])
    assert all(record["distance_m"] <= 3000 for record in data["items"])
    assert data["warnings"] == []
    assert "private" not in response.text
    assert calls == []


def test_overpass_failure_does_not_return_local_records_outside_radius(client, monkeypatch):
    with_local_pharmacies(monkeypatch, local_pharmacy(lat=30.01))
    mock_upstream(monkeypatch, lambda _: httpx.Response(503, text="private detail"))
    response = client.get("/api/v1/pharmacies/nearby?lat=30&lon=31&radius=500")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PHARMACIES_UNAVAILABLE"
    assert "private" not in response.text


@pytest.mark.parametrize("parameter", ["only_24_hours", "only_delivery"])
def test_local_matches_skip_upstream_even_when_filters_remove_every_result(client, monkeypatch, parameter):
    with_local_pharmacies(monkeypatch, local_pharmacy(is_24_7=False, has_delivery=False))
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(503))
    response = client.get(f"/api/v1/pharmacies/nearby?lat=30&lon=31&radius=500&{parameter}=true")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 0 and data["items"] == [] and data["warnings"] == []
    assert data["districts"] == [{"district": "حي النيل", "lat": 30.0, "lon": 31.0}]
    assert calls == []


def test_local_matches_bypass_cache_and_recalculate_exact_origin_distances(monkeypatch):
    local = local_pharmacy()
    with_local_pharmacies(monkeypatch, local)
    service = PharmacyService(Settings())

    def unexpected_cache_lookup(_):
        pytest.fail("Local coverage must bypass upstream cache and fetch tasks")

    monkeypatch.setattr(service, "_cached_pharmacies", unexpected_cache_lookup)

    async def scenario():
        pending = asyncio.create_task(asyncio.Event().wait())
        key = (30.0, 31.0, 500)
        service._in_flight[key] = pending
        try:
            first = await asyncio.wait_for(service.nearby(30.0001, 31, 500, 1), timeout=0.25)
            second = await asyncio.wait_for(service.nearby(30.0004, 31, 500, 60), timeout=0.25)
            assert first.items[0].distance_m == pytest.approx(haversine_distance(30.0001, 31, 30, 31))
            assert second.items[0].distance_m == pytest.approx(haversine_distance(30.0004, 31, 30, 31))
            assert local.distance_m == 0
            assert service._in_flight == {key: pending}
        finally:
            pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)

    asyncio.run(scenario())


def test_filters_precede_limit_and_do_not_poison_cached_upstream_candidates(monkeypatch):
    with_local_pharmacies(monkeypatch)
    calls = mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": [
        node(1, lat=30.0001, tags={"delivery": "no"}),
        node(2, lat=30.0002, tags={"opening_hours": "24/7", "delivery": "no"}),
        node(3, lat=30.0003, tags={"opening_hours": "24/7", "delivery": "yes"}),
        node(4, lat=30.0004, tags={"opening_hours": "24/7"}),
        node(5, lat=30.0005, tags={"delivery": "yes"}),
    ]}))
    service = PharmacyService(Settings())

    async def scenario():
        first = await service.nearby(30, 31, 500, 1)
        filtered = await service.nearby(30, 31, 500, 1, only_24_hours=True, only_delivery=True)
        full_filtered = await service.nearby(30, 31, 500, 60, only_24_hours=True, only_delivery=True)
        delivery = await service.nearby(30, 31, 500, 60, only_delivery=True)
        assert first.total == 5 and [record.id for record in first.items] == ["node/1"]
        assert filtered.total == 2 and [record.id for record in filtered.items] == ["node/3"]
        assert [record.id for record in full_filtered.items] == ["node/3", "node/4"]
        assert [record.id for record in delivery.items] == ["node/3", "node/4", "node/5"]
        assert full_filtered.items[0].has_delivery is True
        assert full_filtered.items[1].has_delivery is None

    asyncio.run(scenario())
    assert len(calls) == 1


def test_route_applies_filters_to_local_data_before_limit(client, monkeypatch):
    with_local_pharmacies(
        monkeypatch,
        local_pharmacy(is_24_7=False, has_delivery=True),
        local_pharmacy("local:test-2", "صيدلية النيل", lat=30.001, is_24_7=True, has_delivery=False),
        local_pharmacy("local:test-3", "صيدلية الشفاء", lat=30.002, is_24_7=True, has_delivery=True),
    )
    mock_upstream(monkeypatch, lambda _: httpx.Response(200, json={"elements": []}))
    response = client.get(
        "/api/v1/pharmacies/nearby?lat=30&lon=31&radius=500&limit=1&only_24_hours=true&only_delivery=true"
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1 and [record["id"] for record in data["items"]] == ["local:test-3"]
    assert data["items"][0]["distance_m"] == pytest.approx(haversine_distance(30, 31, 30.002, 31))


@pytest.mark.parametrize("parameter", ["only_24_hours", "only_delivery"])
def test_invalid_filter_values_use_validation_envelope(client, parameter):
    response = client.get(f"/api/v1/pharmacies/nearby?lat=30&lon=31&{parameter}=sometimes")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
