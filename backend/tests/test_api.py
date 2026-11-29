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


def test_chat_reserved_501(client):
    r = client.post("/api/v1/chat")
    assert r.status_code == 501 and r.json() == {
        "success": False,
        "error": {
            "code": "NOT_IMPLEMENTED",
            "message": "The chat assistant is not available yet.",
            "details": [],
        },
    }
