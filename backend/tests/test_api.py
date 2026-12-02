from dataclasses import replace
from datetime import date

import pytest

from app.chat.triage.kb import Question, load_kb
from app.chat.triage.otc_identity import identity_digest
from app.chat.triage.products import ReviewedProductContext
from app.config import Settings
from app.models import Drug, OtcLink, OtcProduct


def test_health(client):
    j = client.get("/api/v1/health").json()
    assert j["success"] and j["data"]["drug_count"] == 12 and j["data"]["data_version"] == "test"
    assert "meta" not in j


def test_search_and_envelope(client):
    j = client.get("/api/v1/drugs/search", params={"q": "branda"}).json()
    assert j["success"] and j["data"]["items"][0]["id"] == 1
    assert "meta" not in j and j["data"]["normalized_query"] == "branda"


def test_search_short_query_uses_error_envelope(client):
    r = client.get("/api/v1/drugs/search", params={"q": "a"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "QUERY_TOO_SHORT"
    r = client.get("/api/v1/drugs/search")  # missing parameter: still the envelope, not FastAPI's
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_missing_price_is_null_never_zero(client):
    items = client.get("/api/v1/drugs/search", params={"q": "brandc"}).json()["data"]["items"]
    assert items[0]["price_egp"] is None


def test_drug_detail_and_404(client):
    assert client.get("/api/v1/drugs/1").json()["data"]["name_en"] == "BrandA 500"
    r = client.get("/api/v1/drugs/9999")
    assert r.status_code == 404 and r.json() == {
        "success": False, "error": {"code": "DRUG_NOT_FOUND", "message": "Drug not found.", "details": []}}


def test_alternatives_contract(client):
    d = client.get("/api/v1/drugs/1/alternatives").json()["data"]
    assert [i["id"] for i in d["equivalents"]] == [7, 2, 3]
    assert d["equivalents_note"] is None and d["disclaimer"]["message_ar"]
    bad = client.get("/api/v1/drugs/9/alternatives").json()["data"]
    assert bad["equivalents_note"] == "INSUFFICIENT_DATA" and bad["insufficient_reason"]


def test_rx_rejects_invalid_image_with_envelope(client):
    r = client.post("/api/v1/rx/extract", files={"image": ("x.png", b"123", "image/png")})
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"
    assert "meta" not in r.json()


def test_unexpected_errors_do_not_leak(client, db, monkeypatch):
    import app.api.routes as routes

    monkeypatch.setattr(routes, "find_alternatives", lambda *a, **k: 1 / 0)
    r = client.get("/api/v1/drugs/1/alternatives")
    assert r.status_code == 500
    assert "ZeroDivision" not in r.text and "Traceback" not in r.text


def chat(client, message, state=None):
    r = client.post("/api/v1/chat", json={"message": message, "state": state})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_chat_drug_info_and_alternatives(client):
    info = chat(client, "BrandA 500")
    assert info["intent"] == "DRUG_INFO" and "السعر 32 جنيه" in info["answer"]
    assert info["drug_ids"] == [1] and info["disclaimer"]["message_en"]
    alts = chat(client, "بديل BrandA 500")
    assert alts["intent"] == "ALTERNATIVES" and "BrandB 500" in alts["answer"]
    assert "قارن السعر" in alts["answer"]  # stale/missing prices never become "savings"


def test_chat_combined_price_and_alternatives_uses_clean_product_query(client):
    response = chat(client, "سعر BrandA 500 وبدائله")
    assert response["intent"] == "ALTERNATIVES"
    assert response["drug_ids"] == [1]
    assert "BrandA 500: السعر 32 جنيه" in response["answer"]
    assert "BrandB 500" in response["answer"]


def test_unknown_skin_rash_stays_in_symptom_guidance_without_catalog_search(client, monkeypatch):
    def never_search(*_args, **_kwargs):
        raise AssertionError("An unknown symptom must not become a drug-name search.")

    monkeypatch.setattr(client.app.state.matcher, "search", never_search)
    response = chat(client, "عندي طفح جلدي")
    assert response["intent"] == "SYMPTOM_GUIDE"
    assert response["drug_ids"] == []
    assert response["next_question"] is None
    assert "الأعراض المتاحة" in response["answer"]


@pytest.mark.parametrize("message,symptom_id", [
    ("عندي حساسية في الأنف", "allergic_rhinitis"),
    ("عندي حكة في العين", "allergic_eyes"),
    ("عندي انسداد في الأنف", "nasal_congestion"),
    ("عندي ألم في العضلات", "muscle_pain"),
    ("عندي ألم في المفاصل", "joint_pain"),
])
def test_shipped_symptom_routes_accept_common_connective_phrasing(client, monkeypatch, message, symptom_id):
    settings = Settings(_env_file=None)
    client.app.state.triage_kb = load_kb(settings.triage_dir, settings.otc_whitelist_path)

    def never_search(*_args, **_kwargs):
        raise AssertionError("A known symptom must not become a drug-name search.")

    monkeypatch.setattr(client.app.state.matcher, "search", never_search)
    response = chat(client, message)
    assert response["intent"] == "SYMPTOM_GUIDE"
    assert response["state"]["symptom_id"] == symptom_id
    assert response["next_question"] is not None
    assert response["drug_ids"] == []


def test_chat_refuses_and_escalates(client):
    assert chat(client, "كام حباية BrandA")["refusal_reason"] == "DOSE"
    assert chat(client, "عندي ألم في الصدر")["intent"] == "EMERGENCY"
    assert chat(client, "أنا حامل")["refusal_reason"] == "SPECIAL_POPULATION"


def test_chat_symptom_flow_end_to_end(client, db):
    """A result requires the adult gate and an exact reviewed OTC product/link."""
    kb = client.app.state.triage_kb
    kb.questions["q_adult"] = Question(
        "q_adult", "Adult test gate", gate=True, handoff_if=("no",), reviewed=True,
    )
    kb.adult_question_id = "q_adult"
    context = ReviewedProductContext(
        otc_id="test-otc-paracetamol", ingredient_key="paracetamol", dosage_form="TABLET",
        route="ORAL", release_type="IMMEDIATE", max_duration_days=7,
        reviewed_by="test reviewer", reviewed_at=date(2026, 1, 1), source="test source",
        clinical_status="PHARMACIST_REVIEWED", symptom_id="test_symptom",
    )
    kb.rules["paracetamol"] = replace(
        kb.rules.pop("ingredient_x"), ingredient="paracetamol", product_contexts=(context,),
    )
    kb.symptoms["test_symptom"] = replace(kb.symptoms["test_symptom"], candidates=("paracetamol",))
    drug = db.get(Drug, 12)
    drug.active_ingredient_key = "paracetamol"
    drug.active_ingredients = ["paracetamol"]
    db.add(OtcProduct(
        otc_id=context.otc_id, trade_name="Test OTC paracetamol", ingredient_names="paracetamol",
        form_group="TABLET", release_hint="IMMEDIATE_OR_UNSPECIFIED", strength_raw="500 mg",
        adult_ok=True, pediatric_only=False, min_age_years=18, as_in_leaflet=False,
        needs_review=False, source="test source", verification_status="PHARMACIST_REVIEWED",
        reviewed_by="test reviewer", reviewed_at=date(2026, 1, 1),
    ))
    db.add(OtcLink(
        otc_id=context.otc_id, product_id=drug.id, match_class="STRONG", source="test source",
        verification_status="PHARMACIST_REVIEWED", needs_review=False, reviewed_by="test reviewer",
        reviewed_at=date(2026, 1, 1), catalog_identity_sha256=identity_digest(drug),
        validated_catalog_sha256="0" * 64,
    ))
    db.commit()
    symptom_message = "".join(map(chr, [
        0x639, 0x646, 0x62f, 0x64a, 0x20, 0x639, 0x631, 0x636, 0x20,
        0x62a, 0x62c, 0x631, 0x64a, 0x628, 0x64a,
    ]))
    r = chat(client, symptom_message)
    assert r["intent"] == "SYMPTOM_GUIDE" and r["next_question"]["id"] == "rf_one"
    state = r["state"]
    for qid, ans in [("rf_one", "no"), ("q_adult", "yes"), ("gate_other", "no"), ("fact_a", "no")]:
        assert state["answers"].get(qid) is None
        state["answers"][qid] = ans
        message = "".join(map(chr, [0x646,0x639,0x645])) if ans == "yes" else "".join(map(chr, [0x644,0x627]))
        r = chat(client, message, state)
        state = r["state"] or state
    assert r["answer"] and "TestDrugX 500" in r["answer"]
    assert r["drug_ids"] == [12]
    assert not r["refused"]


def test_chat_symptom_red_flag_stops(client):
    state = {"symptom_id": "test_symptom", "answers": {"rf_one": "yes"}}
    r = chat(client, "نعم", state)
    assert r["intent"] == "EMERGENCY" and r["refused"]


def test_chat_rejects_tampered_state(client):
    r = client.post("/api/v1/chat", json={"message": "x1", "state": {"symptom_id": None,
                    "answers": {"made_up": "yes"}}})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    r = client.post("/api/v1/chat", json={"message": "x1", "state": {"symptom_id": "test_symptom",
                    "answers": {"fact_a": "maybe"}}})
    assert r.status_code == 422


def test_symptom_service_unavailable_without_kb(db):
    from fastapi.testclient import TestClient

    from app.chat.triage.kb import TriageKB
    from app.database import get_db
    from app.engines.matcher import Matcher
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.state.matcher = Matcher.from_session(db)
    app.state.triage_kb = TriageKB()
    r = TestClient(app).post("/api/v1/chat", json={"message": "عايز دوا للصداع"}).json()["data"]
    assert r["refused"] and r["refusal_reason"] == "SYMPTOM_UNAVAILABLE"
