"""Tests for Schema v2 features: barcode lookup, search filters, salt-aware safety, FTS5, and indices."""

import csv
import sqlite3

import pytest

from app.engines.matcher import Matcher
from app.engines.safety import get_flags
from app.engines.text_norm import normalize
from app.models import DrugInteraction, SafetyFlag
from scripts import normalize_db
from scripts.importers.base import REQUIRED_FORMAT_A_COLUMNS
from tests.conftest import make_drug


def test_safety_matches_salt_variants(db):
    db.add(
        SafetyFlag(
            flag_type="NTI",
            match_ingredient_key="warfarin",
            severity="CAUTION",
            message_ar="دواء حساس للجرعة",
            message_en="Sensitive medicine",
            source="FDA NTI",
            verification_status="PRELIMINARY",
        )
    )
    drug = make_drug(
        101,
        "Marevan 5 mg",
        active_ingredient_key="warfarinsodium",
        active_ingredients=["warfarinsodium"],
    )
    db.add(drug)
    db.commit()

    flags = get_flags(db, drug)
    assert len(flags) == 1
    assert flags[0].type == "NTI"
    assert flags[0].message_en == "Sensitive medicine"


def test_barcode_endpoint_valid_404_and_422(client, db):
    d = db.get(make_drug(1, "tmp").__class__, 1)
    d.barcode = "6221025032348"
    d.old_price_egp = 25.0
    d.pack_size = 20
    d.unit_price_egp = 1.6
    d.usage_source = "direct"
    d.therapeutic_uses = ["المسكنات", "خافض حرارة"]
    db.commit()

    r_ok = client.get("/api/v1/drugs/by-barcode/6221025032348")
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["success"] is True
    assert body["data"]["id"] == 1
    assert body["data"]["barcode"] == "6221025032348"
    assert body["data"]["old_price_egp"] == 25.0
    assert body["data"]["pack_size"] == 20
    assert body["data"]["therapeutic_uses"] == ["المسكنات", "خافض حرارة"]

    # Also supports GS1 DataMatrix / QR (01) + GTIN-14 strings from Egyptian medicine boxes
    r_gs1 = client.get("/api/v1/drugs/by-barcode/01062210250323481728050010BATCH9")
    assert r_gs1.status_code == 200
    assert r_gs1.json()["data"]["id"] == 1

    r_gtin14 = client.get("/api/v1/drugs/by-barcode/06221025032348")
    assert r_gtin14.status_code == 200
    assert r_gtin14.json()["data"]["id"] == 1

    r_miss = client.get("/api/v1/drugs/by-barcode/9999999999999")
    assert r_miss.status_code == 404
    assert r_miss.json()["error"]["code"] == "DRUG_NOT_FOUND"

    r_bad = client.get("/api/v1/drugs/by-barcode/abc-123")
    assert r_bad.status_code == 422
    assert r_bad.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "query",
    [
        "6224009552078",
        "06224009552078",
        "(01)06224009552078",
        "(01)06224009552078(17)280500(10)BATCH9",
        "01062240095520781728050010BATCH9",
    ],
)
def test_search_resolves_barcode_and_gs1_strings(client, db, query):
    drug = db.get(make_drug(1, "tmp").__class__, 1)
    drug.barcode = "6224009552078"
    db.commit()

    response = client.get("/api/v1/drugs/search", params={"q": query})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["id"] == drug.id
    assert data["items"][0]["barcode"] == "6224009552078"
    assert data["items"][0]["matched_on"] == "barcode"
    assert data["items"][0]["match_score"] == 100


def test_search_merges_deduplicates_and_filters_barcode_matches(client, db):
    query = "6224009552078"
    barcode_drug = db.get(make_drug(1, "tmp").__class__, 1)
    barcode_drug.barcode = query
    barcode_drug.name_en = query
    barcode_drug.name_normalized = normalize(query)
    db.add_all(
        [
            make_drug(101, query, dosage_form="CAPSULE", price_egp=24.0,
                      active_ingredient_key="ibuprofen", active_ingredients=["ibuprofen"]),
            make_drug(102, "Another pack", barcode=query, in_core=False),
        ]
    )
    db.commit()
    client.app.state.matcher = Matcher.from_session(db)

    response = client.get("/api/v1/drugs/search", params={"q": query, "limit": 3})

    assert response.status_code == 200
    items = response.json()["data"]["items"]
    assert [item["id"] for item in items] == [1, 102, 101]
    assert [item["matched_on"] for item in items] == ["barcode", "barcode", "name_en"]
    assert len({item["id"] for item in items}) == len(items)

    limited = client.get("/api/v1/drugs/search", params={"q": query, "limit": 1})
    assert [item["id"] for item in limited.json()["data"]["items"]] == [1]

    filtered = client.get(
        "/api/v1/drugs/search",
        params={
            "q": query,
            "limit": 3,
            "dosage_form": "CAPSULE",
            "max_price": 25,
            "exclude_ingredient": "paracetamol",
        },
    )
    filtered_items = filtered.json()["data"]["items"]
    assert [item["id"] for item in filtered_items] == [101]
    assert filtered_items[0]["barcode"] is None


def test_search_ignores_invalid_and_unmatched_barcode_candidates(client, db):
    invalid = client.get("/api/v1/drugs/search", params={"q": "000000"})
    missing = client.get("/api/v1/drugs/search", params={"q": "9999999999999"})

    assert invalid.status_code == 200
    assert missing.status_code == 200
    assert invalid.json()["data"]["total"] == 0
    assert missing.json()["data"]["total"] == 0


def test_search_optional_filters(client):
    r_form = client.get("/api/v1/drugs/search", params={"q": "Brand", "dosage_form": "syrup"})
    assert r_form.status_code == 200
    items = r_form.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["dosage_form"] == "SYRUP"

    r_price = client.get("/api/v1/drugs/search", params={"q": "Brand", "max_price": 25})
    assert r_price.status_code == 200
    prices = [it["price_egp"] for it in r_price.json()["data"]["items"]]
    assert all(p is not None and p <= 25 for p in prices)

    r_excl = client.get(
        "/api/v1/drugs/search", params={"q": "paracetamol", "exclude_ingredient": "paracetamol"}
    )
    assert r_excl.status_code == 200
    assert r_excl.json()["data"]["total"] == 0

    r_core = client.get("/api/v1/drugs/search", params={"q": "Excluded", "in_core_only": "true"})
    assert r_core.status_code == 200
    assert r_core.json()["data"]["total"] == 0


def test_normalizer_builds_v2_tables_and_fts5(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai_v2.db"

    cols = list(REQUIRED_FORMAT_A_COLUMNS) + [
        "barcode",
        "old_price_egp",
        "pack_size",
        "unit_price_egp",
        "volume",
        "usage_source",
        "pharmacology_source",
        "therapeutic_uses",
    ]
    row = {c: "" for c in cols}
    row.update(
        {
            "product_id": "abcdef0123456789",
            "name_en": "Concor 5 mg 30 tabs",
            "name_ar": "كونكور 5 مجم 30 قرص",
            "active_ingredient_key": "bisoprolol+hydrochlorothiazide",
            "strength_display": "5 mg",
            "strength_key": "5mg",
            "dosage_form": "TABLET",
            "release_type": "IMMEDIATE",
            "release_assumed": "False",
            "route": "ORAL",
            "price_egp": "72",
            "price_missing": "False",
            "price_updated_at": "2026-09-19",
            "price_stale": "False",
            "savings_allowed": "True",
            "compare_basis": "PER_UNIT",
            "compare_price_egp": "2.4",
            "manufacturer": "Amoun",
            "category": "Antihypertensive",
            "usage_ar": "لعلاج ضغط الدم المرتفع",
            "pharmacology_en": "Beta blocker",
            "equivalence_key": "bisoprolol|5mg||TABLET||IMMEDIATE|ORAL",
            "equivalence_status": "OK",
            "product_type": "MEDICINE",
            "unavailable_marker": "False",
            "possible_duplicate": "False",
            "needs_review": "False",
            "image_url": "https://pub-843223ddc562452ba36cfb7886363622.r2.dev/drugs/concor.webp",
            "source_url": "https://dwaprices.com/med.php?id=2975",
            "data_sources": "dwaprices",
            "barcode": "6221025032348",
            "old_price_egp": "51",
            "pack_size": "30",
            "unit_price_egp": "2.4",
            "usage_source": "direct",
            "pharmacology_source": "direct",
            "therapeutic_uses": "الضغط;القلب",
        }
    )

    with (in_dir / "dawai_core.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerow(row)

    rc = normalize_db.main(
        ["--input", str(in_dir), "--out", str(out_db), "--version", "2026-11-29"]
    )
    assert rc == 0

    conn = sqlite3.connect(str(out_db))
    try:
        ings = conn.execute("SELECT ingredient_key FROM drug_ingredients ORDER BY 1").fetchall()
        assert [r[0] for r in ings] == ["bisoprolol", "hydrochlorothiazide"]

        uses = conn.execute("SELECT use_name FROM drug_therapeutic_uses ORDER BY 1").fetchall()
        assert [r[0] for r in uses] == ["الضغط", "القلب"]

        fts_hits = conn.execute(
            "SELECT drug_id FROM drugs_fts WHERE drugs_fts MATCH 'concor'"
        ).fetchall()
        assert len(fts_hits) == 1
        assert conn.execute("SELECT barcode FROM drugs_normalized").fetchone()[0] == "6221025032348"
    finally:
        conn.close()


def test_controlled_pregnancy_flags_and_dedup(db):
    db.add_all(
        [
            SafetyFlag(
                flag_type="CONTROLLED",
                match_ingredient_key="tramadol",
                severity="CAUTION",
                message_ar="دواء جدول",
                message_en="Controlled schedule medicine",
                source="Egypt EDA",
                verification_status="PRELIMINARY",
            ),
            SafetyFlag(
                flag_type="PREGNANCY_RISK",
                match_ingredient_key="valproicacid",
                severity="CAUTION",
                message_ar="تحذير حمل",
                message_en="High pregnancy risk",
                source="FDA/BNF",
                verification_status="PRELIMINARY",
            ),
            SafetyFlag(
                flag_type="PREGNANCY_RISK",
                match_ingredient_key="sodiumvalproate",
                severity="CAUTION",
                message_ar="تحذير حمل",
                message_en="High pregnancy risk",
                source="FDA/BNF",
                verification_status="PRELIMINARY",
            ),
        ]
    )
    tram = make_drug(
        201,
        "Tramal 50 mg",
        active_ingredient_key="tramadolhydrochloride",
        active_ingredients=["tramadolhydrochloride"],
    )
    dep = make_drug(
        202,
        "Depakine 500 mg",
        active_ingredient_key="valproatesodium",
        active_ingredients=["valproatesodium"],
    )
    db.add_all([tram, dep])
    db.commit()

    tram_flags = get_flags(db, tram)
    assert [f.type for f in tram_flags] == ["CONTROLLED"]

    # Synonym expansion hits both valproicacid & sodiumvalproate; dedup returns 1 flag
    dep_flags = get_flags(db, dep)
    assert len(dep_flags) == 1
    assert dep_flags[0].type == "PREGNANCY_RISK"


def test_interactions_check_endpoint_and_validation(client, db):
    db.add_all(
        [
            make_drug(
                301,
                "Marevan 5 mg",
                active_ingredient_key="warfarinsodium",
                active_ingredients=["warfarinsodium"],
            ),
            make_drug(
                302,
                "Aspocid 75 mg",
                active_ingredient_key="acetylsalicylicacid",
                active_ingredients=["acetylsalicylicacid"],
            ),
            make_drug(
                303,
                "Viagra 50 mg",
                active_ingredient_key="sildenafilcitrate",
                active_ingredients=["sildenafilcitrate"],
            ),
            make_drug(
                304,
                "Dinitra 5 mg",
                active_ingredient_key="isosorbidedinitrate",
                active_ingredients=["isosorbidedinitrate"],
            ),
            DrugInteraction(
                ingredient_a="aspirin",
                ingredient_b="warfarin",
                severity="MAJOR",
                message_ar="خطر نزيف",
                message_en="Bleeding risk",
                source="FDA/BNF",
                verification_status="PRELIMINARY",
            ),
            DrugInteraction(
                ingredient_a="isosorbidedinitrate",
                ingredient_b="sildenafil",
                severity="CONTRAINDICATED",
                message_ar="هبوط حاد في الضغط",
                message_en="Severe hypotension",
                source="FDA/BNF",
                verification_status="PRELIMINARY",
            ),
        ]
    )
    db.commit()

    r = client.get("/api/v1/interactions/check", params={"drug_ids": "301,302,303,304"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["total_interactions"] == 2
    assert data["has_contraindicated"] is True
    assert len(data["checked_drugs"]) == 4
    # CONTRAINDICATED must always be sorted first
    assert data["interactions"][0]["severity"] == "CONTRAINDICATED"
    assert data["interactions"][1]["severity"] == "MAJOR"

    # Safe pair (no interaction)
    r_safe = client.get("/api/v1/interactions/check", params={"drug_ids": "302,303"})
    assert r_safe.status_code == 200
    assert r_safe.json()["data"]["total_interactions"] == 0
    assert r_safe.json()["data"]["has_contraindicated"] is False

    # Validation errors: <2 unique IDs, >10 IDs, non-integer
    assert client.get("/api/v1/interactions/check", params={"drug_ids": "301"}).status_code == 422
    assert (
        client.get("/api/v1/interactions/check", params={"drug_ids": "301,301"}).status_code == 422
    )
    assert (
        client.get("/api/v1/interactions/check", params={"drug_ids": "301,abc"}).status_code == 422
    )
    many = ",".join(str(i) for i in range(1, 12))
    assert client.get("/api/v1/interactions/check", params={"drug_ids": many}).status_code == 422

    # Unknown ID returns 404
    assert (
        client.get("/api/v1/interactions/check", params={"drug_ids": "301,999999"}).status_code
        == 404
    )


def test_hide_unavailable_and_dispensing_status(client, db):
    d = db.get(make_drug(1, "tmp").__class__, 1)
    d.unavailable = True
    d.dispensing_status = "CONTROLLED"
    db.commit()

    r_detail = client.get("/api/v1/drugs/1")
    assert r_detail.status_code == 200
    assert r_detail.json()["data"]["dispensing_status"] == "CONTROLLED"

    r_all = client.get("/api/v1/drugs/search", params={"q": "Brand A 500"})
    assert any(it["id"] == 1 for it in r_all.json()["data"]["items"])

    r_avail = client.get(
        "/api/v1/drugs/search", params={"q": "Brand A 500", "hide_unavailable": "true"}
    )
    assert all(it["id"] != 1 for it in r_avail.json()["data"]["items"])


def test_normalizer_loads_controlled_pregnancy_and_interactions(tmp_path):
    in_dir = tmp_path / "in"
    safety_dir = tmp_path / "safety"
    in_dir.mkdir()
    safety_dir.mkdir()
    out_db = tmp_path / "dawai_clinical.db"

    cols = list(REQUIRED_FORMAT_A_COLUMNS) + ["dispensing_status"]
    row = {c: "" for c in cols}
    row.update(
        {
            "product_id": "1234567890abcdef",
            "name_en": "Tramal 50 mg",
            "active_ingredient_key": "tramadol",
            "dosage_form": "CAPSULE",
            "release_type": "IMMEDIATE",
            "release_assumed": "False",
            "route": "ORAL",
            "price_egp": "50",
            "price_missing": "False",
            "price_stale": "False",
            "savings_allowed": "False",
            "product_type": "MEDICINE",
            "unavailable_marker": "False",
            "possible_duplicate": "False",
            "needs_review": "False",
            "dispensing_status": "CONTROLLED",
        }
    )
    with (in_dir / "dawai_core.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerow(row)

    (safety_dir / "egypt_controlled_substances.csv").write_text(
        "match_ingredient_key,match_release_type,match_dosage_form,severity,dispensing_status,"
        "message_ar,message_en,source,verification_status,reviewed_at\n"
        "tramadol,,,CAUTION,CONTROLLED,دواء جدول,Controlled medicine,Egypt EDA,PRELIMINARY,\n",
        encoding="utf-8-sig",
    )
    (safety_dir / "pregnancy_lactation_flags.csv").write_text(
        "match_ingredient_key,match_release_type,match_dosage_form,severity,"
        "message_ar,message_en,source,verification_status,reviewed_at\n"
        "isotretinoin,,,CAUTION,تحذير حمل,Pregnancy risk,FDA,PRELIMINARY,\n",
        encoding="utf-8-sig",
    )
    (safety_dir / "drug_interactions.csv").write_text(
        "ingredient_a,ingredient_b,severity,message_ar,message_en,source,"
        "verification_status,reviewed_at\n"
        "warfarin,ibuprofen,MAJOR,تداخل خطير,Major bleeding risk,FDA,PRELIMINARY,\n",
        encoding="utf-8-sig",
    )

    rc = normalize_db.main(
        [
            "--input",
            str(in_dir),
            "--out",
            str(out_db),
            "--safety-dir",
            str(safety_dir),
            "--version",
            "2026-11-29",
        ]
    )
    assert rc == 0

    conn = sqlite3.connect(str(out_db))
    try:
        assert conn.execute("SELECT dispensing_status FROM drugs_normalized").fetchone()[0] == "CONTROLLED"
        flag_types = sorted(
            r[0] for r in conn.execute("SELECT flag_type FROM patient_safety_flags").fetchall()
        )
        assert flag_types == ["CONTROLLED", "PREGNANCY_RISK"]
        inter = conn.execute(
            "SELECT ingredient_a, ingredient_b, severity FROM drug_interactions"
        ).fetchall()
        assert inter == [("ibuprofen", "warfarin", "MAJOR")]
    finally:
        conn.close()


def test_search_pagination_returns_non_overlapping_pages(client):
    p1 = client.get("/api/v1/drugs/search", params={"q": "Brand", "limit": 2, "page": 1})
    p2 = client.get("/api/v1/drugs/search", params={"q": "Brand", "limit": 2, "page": 2})
    assert p1.status_code == 200 and p2.status_code == 200
    ids1 = [item["id"] for item in p1.json()["data"]["items"]]
    ids2 = [item["id"] for item in p2.json()["data"]["items"]]
    assert len(ids1) == 2 and len(ids2) >= 1
    assert not (set(ids1) & set(ids2))

    bad_page = client.get("/api/v1/drugs/search", params={"q": "Brand", "page": 0})
    assert bad_page.status_code == 422
    assert bad_page.json()["error"]["code"] == "VALIDATION_ERROR"
