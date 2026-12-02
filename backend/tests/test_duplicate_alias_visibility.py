"""Confirmed catalog duplicates stay addressable but leave discovery results."""

import pytest

from app.engines.matcher import Matcher
from app.engines.text_norm import normalize
from app.models import Drug, DrugDuplicateAlias
from tests.conftest import make_drug


@pytest.fixture()
def confirmed_duplicate_catalog(client, db):
    legacy = db.get(Drug, 1)
    legacy.name_en = "BrandA 500 (N/A YET)"
    legacy.name_normalized = normalize(legacy.name_en)
    legacy.barcode = "6224009552078"
    legacy.possible_duplicate = True
    # A tentative flag without a confirmed alias must not hide a real product.
    db.get(Drug, 3).possible_duplicate = True
    db.add(make_drug(13, "BrandA 500", barcode=legacy.barcode, possible_duplicate=True))
    db.flush()
    db.add(DrugDuplicateAlias(
        duplicate_drug_id=1,
        canonical_drug_id=13,
        reason="Reviewed duplicate catalog record",
    ))
    db.commit()
    client.app.state.matcher = Matcher.from_session(db)
    return client


def test_matcher_hides_confirmed_alias_only(confirmed_duplicate_catalog, db):
    matcher = Matcher.from_session(db)
    assert len(matcher) == 12
    matches = matcher.search("branda").items
    assert matches[0].drug_id == 13
    assert 1 not in {item.drug_id for item in matches}
    assert 3 in {item.drug_id for item in matcher.search("brandc").items}


def test_confirmed_alias_keeps_existing_detail_link_and_raw_health_count(confirmed_duplicate_catalog):
    client = confirmed_duplicate_catalog
    legacy = client.get("/api/v1/drugs/1")
    canonical = client.get("/api/v1/drugs/13")
    assert legacy.status_code == canonical.status_code == 200
    assert legacy.json()["data"]["id"] == 1
    assert canonical.json()["data"]["id"] == 13
    assert client.get("/api/v1/health").json()["data"]["drug_count"] == 13


def test_confirmed_alias_is_excluded_before_category_counts_and_pagination(confirmed_duplicate_catalog):
    client = confirmed_duplicate_catalog
    categories = client.get("/api/v1/categories").json()["data"]
    assert sum(category["total_count"] for category in categories) == 12
    assert sum(category["core_count"] for category in categories) == 11
    pain = next(category for category in categories if category["slug"] == "pain-fever")
    assert pain["total_count"] == 10
    assert pain["core_count"] == 9

    path = "/api/v1/categories/pain-fever/drugs"
    first = client.get(path, params={"limit": 2}).json()["data"]
    second = client.get(path, params={"limit": 2, "page": 2}).json()["data"]
    assert first["total"] == second["total"] == 9
    assert first["total_pages"] == second["total_pages"] == 5
    assert [item["id"] for item in first["items"]] == [13, 2]
    assert [item["id"] for item in second["items"]] == [3, 4]
    all_rows = client.get(path, params={"core_only": False, "limit": 100}).json()["data"]
    assert all_rows["total"] == 10
    assert 1 not in {item["id"] for item in all_rows["items"]}
    assert {3, 11, 13} <= {item["id"] for item in all_rows["items"]}


def test_barcode_routes_hide_confirmed_alias_even_when_legacy_id_sorts_first(confirmed_duplicate_catalog):
    client = confirmed_duplicate_catalog
    barcode = "6224009552078"
    detail = client.get(f"/api/v1/drugs/by-barcode/{barcode}")
    assert detail.status_code == 200
    assert detail.json()["data"]["id"] == 13
    search = client.get("/api/v1/drugs/search", params={"q": barcode}).json()["data"]
    assert [item["id"] for item in search["items"]] == [13]
    assert search["items"][0]["matched_on"] == "barcode"


def test_search_rechecks_confirmed_aliases_when_matcher_snapshot_is_stale(confirmed_duplicate_catalog):
    client = confirmed_duplicate_catalog
    client.app.state.matcher = Matcher([
        (1, normalize("BrandA 500 (N/A YET)"), None, "paracetamol"),
        (13, normalize("BrandA 500"), None, "paracetamol"),
    ])
    items = client.get("/api/v1/drugs/search", params={"q": "branda"}).json()["data"]["items"]
    assert [item["id"] for item in items] == [13]


def test_old_detail_link_does_not_offer_its_canonical_as_an_alternative(confirmed_duplicate_catalog):
    response = confirmed_duplicate_catalog.get("/api/v1/drugs/1/alternatives")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["drug"]["id"] == 1
    candidates = data["equivalents"] + data["related_options"] + data["therapeutic_alternatives"]
    assert not {1, 13} & {item["id"] for item in candidates}
