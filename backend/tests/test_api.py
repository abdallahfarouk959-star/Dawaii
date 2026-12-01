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


def test_chat_refuses_and_escalates(client):
    assert chat(client, "كام حباية BrandA")["refusal_reason"] == "DOSE"
    assert chat(client, "عندي ألم في الصدر")["intent"] == "EMERGENCY"
    assert chat(client, "أنا حامل")["refusal_reason"] == "SPECIAL_POPULATION"


def test_chat_symptom_flow_end_to_end(client):
    r = chat(client, "عندي عرض تجريبي")
    assert r["intent"] == "SYMPTOM_GUIDE" and r["next_question"]["id"] == "rf_one"
    state = r["state"]
    for qid, ans in [("rf_one", "no"), ("gate_other", "no"), ("fact_a", "yes")]:
        assert state["answers"].get(qid) is None
        state["answers"][qid] = ans
        r = chat(client, "نعم" if ans == "yes" else "لا", state)
        state = r["state"] or state
    assert r["answer"] and "ingredient_y" in r["answer"] and "ingredient_x" in r["answer"]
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