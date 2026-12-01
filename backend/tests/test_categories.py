import pytest

from app.config import DEFAULT_ALLOWED_IMAGE_HOST
from app.models import Drug
from app.services.categories import normalize_category
from tests.conftest import make_drug


@pytest.mark.parametrize(("raw", "slug"), [
    ("NSAID.propionic acid derivatives", "pain-fever"),
    ("Couch.expectorant", "cold-flu-cough"),
    ("Couph suppressant", "cold-flu-cough"),
    ("Antibiotic.quinolone", "antibiotics"),
    ("Peptic ulcer.proton pump inhibitor", "digestive-stomach"),
    ("Antihistamine.antiallergy", "allergy-sinus"),
    ("Myltivitamin", "vitamins-supplements"),
    ("Multivitamins.minerals", "vitamins-supplements"),
    ("Antihyperlipidemic.statins", "heart-blood-pressure"),
    ("Anti-hypertensive", "heart-blood-pressure"),
    ("GLP-1", "diabetes-endocrine"),
    ("Muscle relaxants", "bones-joints-muscles"),
    ("Psychiatric.antipsychotics", "neurology-psychiatry"),
    ("Anti-epileptic.gaba analogs", "neurology-psychiatry"),
    ("Moisturizing topicals", "dermatology-skin"),
    ("Hair care.topical", "hair-care"),
    ("Ophthalmic.antibiotic", "eye-ear-nasal"),
    ("Infant milk", "pediatrics-infant"),
    ("Vaginal.antifungal", "womens-health"),
    ("Antineoplastic", "oncology-specialty"),
    ("Unrecognized source label", "oncology-specialty"),
    (None, "oncology-specialty"),
    ("", "oncology-specialty"),
])
def test_patient_categories_normalize_real_source_labels(raw, slug):
    assert normalize_category(raw).slug == slug


def test_normalizer_does_not_match_fragments_inside_unrelated_words():
    # "flu" and "ear" must not match fluorine or heart.
    assert normalize_category("Fluorine").slug == "oncology-specialty"
    assert normalize_category("Heart").slug == "heart-blood-pressure"
    assert normalize_category("scarlet").slug == "oncology-specialty"


def test_all_categories_counts_and_core_filter(client):
    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    categories = {category["slug"]: category for category in payload["data"]}
    assert len(categories) == 16
    assert sum(category["total_count"] for category in categories.values()) == 12
    assert sum(category["core_count"] for category in categories.values()) == 11
    assert categories["pain-fever"]["total_count"] == 10
    assert categories["pain-fever"]["core_count"] == 9
    assert categories["hair-care"]["total_count"] == 0
    assert all(category["name_ar"] and category["icon_key"] for category in categories.values())

    default = client.get("/api/v1/categories/pain-fever/drugs").json()["data"]
    assert default["core_only"] is True and default["total"] == 9
    assert default["page"] == 1 and default["limit"] == 20
    assert all(item["in_core"] for item in default["items"])
    all_rows = client.get("/api/v1/categories/pain-fever/drugs?core_only=false").json()["data"]
    assert all_rows["total"] == 10
    assert 11 in {item["id"] for item in all_rows["items"]}
    assert any(item["price_egp"] is None for item in all_rows["items"])


def test_pagination_is_stable_and_has_no_duplicates(client, db):
    # Duplicate names must use the ID as a deterministic tie-breaker.
    db.get(Drug, 2).name_en = db.get(Drug, 1).name_en
    db.commit()
    first = client.get("/api/v1/categories/pain-fever/drugs?limit=2").json()["data"]
    second = client.get("/api/v1/categories/pain-fever/drugs?limit=2&page=2").json()["data"]
    assert first["total_pages"] == second["total_pages"] == 5
    assert [item["id"] for item in first["items"]] == [1, 2]
    assert not {item["id"] for item in first["items"]} & {item["id"] for item in second["items"]}
    beyond = client.get("/api/v1/categories/pain-fever/drugs?page=100").json()["data"]
    assert beyond["items"] == [] and beyond["total"] == 9
    empty = client.get("/api/v1/categories/hair-care/drugs").json()["data"]
    assert empty["items"] == [] and empty["total_pages"] == 0


def test_counts_and_pages_cover_null_unknown_and_overlapping_categories_once(client, db):
    db.add_all([
        make_drug(13, "Unknown category", category=None),
        make_drug(14, "Hair topical", category="Hair care.topical", product_type="COSMETIC"),
        make_drug(15, "Other product", category="", in_core=False),
        make_drug(16, "Vaginal antifungal", category="Vaginal.antifungal"),
    ])
    db.commit()
    categories = client.get("/api/v1/categories").json()["data"]
    all_ids = []
    core_ids = []
    for category in categories:
        path = f"/api/v1/categories/{category['slug']}/drugs"
        total = client.get(path, params={"core_only": False, "limit": 100}).json()["data"]
        core = client.get(path, params={"core_only": True, "limit": 100}).json()["data"]
        assert total["total"] == category["total_count"] == len(total["items"])
        assert core["total"] == category["core_count"] == len(core["items"])
        all_ids.extend(item["id"] for item in total["items"])
        core_ids.extend(item["id"] for item in core["items"])
    assert len(all_ids) == len(set(all_ids)) == 16
    assert len(core_ids) == len(set(core_ids)) == 14


@pytest.mark.parametrize("query", [
    "page=0", "page=-1", "page=10001", "page=x",
    "limit=0", "limit=101", "core_only=invalid",
])
def test_category_parameters_use_validation_error_envelope(client, query):
    response = client.get(f"/api/v1/categories/pain-fever/drugs?{query}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_slug_and_degraded_catalog(client):
    response = client.get("/api/v1/categories/not-a-category/drugs")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"
    client.app.state.db_ready = False
    for path in ("/api/v1/categories", "/api/v1/categories/pain-fever/drugs"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_category_images_and_detail_description_fields(client, db):
    drug = db.get(Drug, 1)
    drug.image_url = f"https://{DEFAULT_ALLOWED_IMAGE_HOST}/drugs/test.webp"
    drug.pharmacology_en = "Source pharmacology text."
    drug.category = "Peptic ulcer.proton pump inhibitor"
    db.commit()
    detail = client.get("/api/v1/drugs/1").json()["data"]
    assert detail["category"] == drug.category
    assert detail["category_name_ar"] == "الجهاز الهضمي والمعدة والقولون"
    assert detail["pharmacology_en"] == drug.pharmacology_en
    assert detail["usage_ar"] is None
    page = client.get("/api/v1/categories/digestive-stomach/drugs").json()["data"]
    assert page["items"][0]["image_url"] == drug.image_url

    drug.category = None
    drug.pharmacology_en = None
    db.commit()
    detail = client.get("/api/v1/drugs/1").json()["data"]
    assert detail["category_name_ar"] is None and detail["pharmacology_en"] is None
