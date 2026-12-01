"""Security tests covering middleware, headers, CORS, limits, logging, and error envelopes."""

import logging

from fastapi.testclient import TestClient

from app.config import Settings
from app.database import get_db
from app.engines.matcher import Matcher
from app.main import create_app
from app.security import (
    DEFAULT_MAX_BODY_BYTES,
    DOCS_CSP,
    REQUEST_ID_RE,
    RX_MAX_BODY_BYTES,
    STRICT_CSP,
    SlidingWindowRateLimiter,
    resolve_client_ip,
)


def _make_test_client(db, **settings_kwargs) -> TestClient:
    defaults = {
        "env": "development",
        "cors_origins": "http://localhost:5173",
        "rate_limit_per_minute": 120,
        "rate_limit_expensive_per_minute": 10,
    }
    defaults.update(settings_kwargs)
    settings = Settings(_env_file=None, **defaults)
    app = create_app(settings)
    app.dependency_overrides[get_db] = lambda: db
    app.state.matcher = Matcher.from_session(db)
    app.state.db_ready = True
    return TestClient(app, raise_server_exceptions=False)


def _assert_security_headers(response, *, is_production: bool = False, expect_docs_csp: bool = False):
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("referrer-policy") == "no-referrer"
    expected_csp = DOCS_CSP if expect_docs_csp else STRICT_CSP
    assert response.headers.get("content-security-policy") == expected_csp
    assert response.headers.get("cross-origin-resource-policy") == "same-site"
    assert response.headers.get("permissions-policy") == "camera=(), microphone=(), geolocation=()"
    assert response.headers.get("cache-control") == "no-store"
    req_id = response.headers.get("x-request-id")
    assert req_id is not None and REQUEST_ID_RE.fullmatch(req_id)
    if is_production:
        assert response.headers.get("strict-transport-security") == "max-age=31536000; includeSubDomains"
    else:
        assert "strict-transport-security" not in response.headers


def test_request_id_validation_and_generation(db):
    client = _make_test_client(db)

    valid_id = "req_1234-ABCD5678"
    r_ok = client.get("/api/v1/health", headers={"X-Request-ID": valid_id})
    assert r_ok.status_code == 200
    assert r_ok.headers["x-request-id"] == valid_id

    for bad_id in ("", "short", "a" * 65, "bad_id with space", "bad;header"):
        r_bad = client.get("/api/v1/health", headers={"X-Request-ID": bad_id})
        returned = r_bad.headers["x-request-id"]
        assert returned != bad_id
        assert REQUEST_ID_RE.fullmatch(returned)

    # Direct ASGI test for CRLF injection attempt in X-Request-ID header
    import asyncio

    from app.security import RequestIdMiddleware

    captured_headers: list[tuple[bytes, bytes]] = []

    async def dummy_app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def run_asgi():
        mw = RequestIdMiddleware(dummy_app)
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/health",
            "headers": [(b"x-request-id", b"abc12345\r\nX-Evil: injected")],
        }

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            if message["type"] == "http.response.start":
                captured_headers.extend(message["headers"])

        await mw(scope, receive, send)

    asyncio.run(run_asgi())
    req_id_vals = [v.decode("ascii") for k, v in captured_headers if k.lower() == b"x-request-id"]
    assert len(req_id_vals) == 1
    assert "\r" not in req_id_vals[0] and "\n" not in req_id_vals[0]
    assert REQUEST_ID_RE.fullmatch(req_id_vals[0])


def test_unknown_route_404_and_wrong_method_405_use_envelope(db):
    client = _make_test_client(db)

    r404 = client.get("/api/v1/does-not-exist")
    assert r404.status_code == 404
    body404 = r404.json()
    assert body404["success"] is False
    assert body404["error"]["code"] == "NOT_FOUND"
    assert "Not Found" not in r404.text
    _assert_security_headers(r404)

    r405 = client.delete("/api/v1/health")
    assert r405.status_code == 405
    body405 = r405.json()
    assert body405["success"] is False
    assert body405["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert "Method Not Allowed" not in r405.text
    _assert_security_headers(r405)


def test_body_size_limits_and_cors_on_413(db):
    origin = "http://localhost:5173"
    client = _make_test_client(db, cors_origins=origin)

    # >16 KiB on non-rx route -> 413 with CORS + security headers
    big_default = b"x" * (DEFAULT_MAX_BODY_BYTES + 1)
    r_def = client.post(
        "/api/v1/chat",
        content=big_default,
        headers={"Origin": origin, "Content-Type": "application/json"},
    )
    assert r_def.status_code == 413
    assert r_def.json()["success"] is False
    assert r_def.json()["error"]["code"] == "FILE_TOO_LARGE"
    assert r_def.headers.get("access-control-allow-origin") == origin
    _assert_security_headers(r_def)

    # 9 MiB upload to /rx/extract -> 413 with CORS + security headers
    big_rx = b"0" * (RX_MAX_BODY_BYTES + 1024 * 1024)
    r_rx_big = client.post(
        "/api/v1/rx/extract",
        content=big_rx,
        headers={"Origin": origin, "Content-Type": "application/octet-stream"},
    )
    assert r_rx_big.status_code == 413
    assert r_rx_big.json()["error"]["code"] == "FILE_TOO_LARGE"
    assert r_rx_big.headers.get("access-control-allow-origin") == origin
    _assert_security_headers(r_rx_big)

    # Small invalid upload to /rx/extract -> 415 UNSUPPORTED_MEDIA_TYPE, never 500
    r_rx_small = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.png", b"1234", "image/png")},
    )
    assert r_rx_small.status_code == 415
    assert r_rx_small.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_chunked_body_over_limit_rejected_with_413(db):
    client = _make_test_client(db)

    def gen():
        for _ in range(20):
            yield b"a" * 1024

    r = client.post("/api/v1/chat", content=gen())
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_security_headers_on_all_statuses_and_production_docs_disabled(db, monkeypatch):
    import app.api.routes as routes

    # Dev: 200, /docs relaxed CSP, 404, 413, 429, 500
    client = _make_test_client(db, rate_limit_per_minute=20)
    _assert_security_headers(client.get("/api/v1/health"))
    _assert_security_headers(client.get("/docs"), expect_docs_csp=True)
    _assert_security_headers(client.get("/unknown-path"))
    _assert_security_headers(client.post("/api/v1/chat", content=b"x" * (DEFAULT_MAX_BODY_BYTES + 10)))

    monkeypatch.setattr(routes, "find_alternatives", lambda *a, **k: 1 / 0)
    r500 = client.get("/api/v1/drugs/1/alternatives", headers={"Origin": "http://localhost:5173"})
    assert r500.status_code == 500
    assert r500.json()["error"]["code"] == "INTERNAL_ERROR"
    assert r500.headers.get("access-control-allow-origin") == "http://localhost:5173"
    _assert_security_headers(r500)
    for forbidden in ("Traceback", ".py", "sqlalchemy", "SELECT", "D:\\", "/home/", "ZeroDivision"):
        assert forbidden not in r500.text

    # Production: HSTS present, /docs and /openapi.json -> 404
    prod_client = _make_test_client(
        db, env="production", cors_origins="https://dawai.example.com"
    )
    r_prod = prod_client.get("/api/v1/health")
    assert r_prod.status_code == 200
    _assert_security_headers(r_prod, is_production=True)
    assert prod_client.get("/docs").status_code == 404
    assert prod_client.get("/openapi.json").status_code == 404


def test_cors_allowlist_and_preflight(db):
    allowed = "http://localhost:5173"
    disallowed = "https://evil.example.com"
    client = _make_test_client(db, cors_origins=allowed)

    r_ok = client.get("/api/v1/health", headers={"Origin": allowed})
    assert r_ok.headers.get("access-control-allow-origin") == allowed
    assert "X-Request-ID" in (r_ok.headers.get("access-control-expose-headers") or "")
    assert r_ok.headers.get("access-control-allow-credentials") != "true"

    r_bad = client.get("/api/v1/health", headers={"Origin": disallowed})
    assert "access-control-allow-origin" not in r_bad.headers
    assert r_bad.headers.get("access-control-allow-credentials") != "true"

    r_opt = client.options(
        "/api/v1/drugs/search",
        headers={
            "Origin": allowed,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Content-Type, X-Request-ID",
        },
    )
    assert r_opt.status_code == 200
    assert r_opt.headers.get("access-control-allow-origin") == allowed
    _assert_security_headers(r_opt)


def test_rate_limit_429_with_retry_after_and_cors(db):
    from app.chat.triage.kb import TriageKB

    origin = "http://localhost:5173"
    client = _make_test_client(
        db,
        cors_origins=origin,
        rate_limit_per_minute=2,
        rate_limit_expensive_per_minute=1,
    )
    client.app.state.triage_kb = TriageKB()

    assert client.get("/api/v1/drugs/1", headers={"Origin": origin}).status_code == 200
    assert client.get("/api/v1/drugs/1", headers={"Origin": origin}).status_code == 200
    r429 = client.get("/api/v1/drugs/1", headers={"Origin": origin})
    assert r429.status_code == 429
    assert r429.json()["success"] is False
    assert r429.json()["error"]["code"] == "RATE_LIMITED"
    assert int(r429.headers["retry-after"]) >= 1
    assert r429.headers.get("access-control-allow-origin") == origin
    _assert_security_headers(r429)

    # Expensive tier is independent and stricter (1/min)
    payload = {"message": "كام حباية"}
    r_chat = client.post("/api/v1/chat", json=payload, headers={"Origin": origin})
    assert r_chat.status_code == 200
    assert r_chat.json()["success"] is True
    assert r_chat.json()["data"]["refused"] is True
    assert r_chat.json()["data"]["refusal_reason"] == "DOSE"
    r_exp = client.post("/api/v1/chat", json=payload, headers={"Origin": origin})
    assert r_exp.status_code == 429
    assert r_exp.json()["error"]["code"] == "RATE_LIMITED"
    assert int(r_exp.headers["retry-after"]) >= 1
    assert r_exp.headers.get("access-control-allow-origin") == origin
    _assert_security_headers(r_exp)

    # Validation uses a fresh limiter so the requests reach the chat boundary.
    validation_client = _make_test_client(db, cors_origins=origin)
    validation_client.app.state.triage_kb = TriageKB()
    missing = validation_client.post("/api/v1/chat", headers={"Origin": origin})
    malformed = validation_client.post(
        "/api/v1/chat", content="{",
        headers={"Origin": origin, "Content-Type": "application/json"},
    )
    for response in (missing, malformed):
        assert response.status_code == 422
        assert response.json()["success"] is False
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
        assert response.headers.get("access-control-allow-origin") == origin
        _assert_security_headers(response)


def test_rate_limiter_lru_memory_cap():
    limiter = SlidingWindowRateLimiter(max_keys=10_000)
    for i in range(20_000):
        allowed, _ = limiter.check(f"default:10.0.{i // 256}.{i % 256}", limit=120, now=100.0)
        assert allowed is True
    assert len(limiter) <= 10_000


def test_spoofed_xff_ignored_from_untrusted_peer(db):
    client = _make_test_client(db, rate_limit_per_minute=1, trusted_proxy_ips="")
    assert client.get("/api/v1/drugs/1", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    # Spoofing a different XFF does not change the rate-limit key for an untrusted peer
    r2 = client.get("/api/v1/drugs/1", headers={"X-Forwarded-For": "2.2.2.2"})
    assert r2.status_code == 429

    # Trusted proxy peer picks right-most untrusted hop
    scope_trusted = {
        "client": ("10.0.0.1", 12345),
        "headers": [(b"x-forwarded-for", b"198.51.100.9, 203.0.113.5, 10.0.0.2")],
    }
    assert resolve_client_ip(scope_trusted, frozenset({"10.0.0.1", "10.0.0.2"})) == "203.0.113.5"

    scope_untrusted = {
        "client": ("198.51.100.77", 12345),
        "headers": [(b"x-forwarded-for", b"203.0.113.5")],
    }
    assert resolve_client_ip(scope_untrusted, frozenset({"10.0.0.1"})) == "198.51.100.77"


def test_access_logs_do_not_contain_search_query(db, caplog):
    client = _make_test_client(db)
    with caplog.at_level(logging.INFO):
        r = client.get("/api/v1/drugs/search", params={"q": "secretquery123"})
    assert r.status_code == 200
    # Exclude only the test-client's own httpx logger; every server/app logger must stay query-free.
    server_messages = [
        rec.getMessage() for rec in caplog.records if not rec.name.startswith("httpx")
    ]
    combined = "\n".join(server_messages)
    assert "secretquery123" not in combined
    assert "/drugs/search" in combined


def test_health_contains_no_paths_urls_sha_or_exceptions(db):
    client = _make_test_client(db)
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    data = r.json()["data"]
    assert set(data.keys()) == {
        "status",
        "database",
        "drug_count",
        "data_version",
        "data_source",
        "data_updated_at",
    }
    for forbidden in ("sqlite", "dawai.db", "http://", "https://", "Traceback", "0" * 64):
        assert forbidden not in r.text


def test_search_sql_and_fts_payloads_never_500_and_db_unchanged(db):
    from sqlalchemy import func, select

    from app.models import Drug

    client = _make_test_client(db)
    before = db.scalar(select(func.count()).select_from(Drug))
    payloads = [
        "' OR 1=1 --",
        '"; DROP TABLE x; --',
        "%",
        "_",
        "*",
        "NEAR(",
        '"',
        "%%",
        "paracetamol' UNION SELECT 1--",
    ]
    for payload in payloads:
        r = client.get("/api/v1/drugs/search", params={"q": payload})
        assert r.status_code in (200, 422), f"unexpected status for {payload!r}: {r.status_code}"
        body = r.json()
        assert "success" in body
        _assert_security_headers(r)
    after = db.scalar(select(func.count()).select_from(Drug))
    assert after == before


def test_search_q_length_and_unicode_sanitization_via_http(db):
    client = _make_test_client(db)

    r_long = client.get("/api/v1/drugs/search", params={"q": "a" * 101})
    assert r_long.status_code == 422
    assert r_long.json()["error"]["code"] == "VALIDATION_ERROR"
    assert r_long.json()["error"]["details"][0]["field"] == "q"

    for empty_like in ("   ", "\u200b\u200c\u200d", "\u202e\u2066\ufeff"):
        r_short = client.get("/api/v1/drugs/search", params={"q": empty_like})
        assert r_short.status_code == 422
        assert r_short.json()["error"]["code"] == "QUERY_TOO_SHORT"


def test_search_limit_validation_via_http(db):
    client = _make_test_client(db)
    for bad_limit in ("0", "26", "-1", "abc"):
        r = client.get("/api/v1/drugs/search", params={"q": "branda", "limit": bad_limit})
        assert r.status_code == 422
        body = r.json()
        assert body["success"] is False
        assert body["error"]["code"] == "VALIDATION_ERROR"


def test_drug_id_invalid_and_out_of_bounds_never_500(db):
    client = _make_test_client(db)
    for bad_num in ("0", "-1", "9007199254740993", "99999999999999999999999999"):
        for path in (f"/api/v1/drugs/{bad_num}", f"/api/v1/drugs/{bad_num}/alternatives"):
            r = client.get(path)
            assert r.status_code == 404
            assert r.json()["error"]["code"] == "DRUG_NOT_FOUND"
    for non_int in ("abc", "1;DROP"):
        for path in (f"/api/v1/drugs/{non_int}", f"/api/v1/drugs/{non_int}/alternatives"):
            r = client.get(path)
            assert r.status_code == 422
            assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_rx_extract_missing_file_returns_422_envelope(db):
    client = _make_test_client(db)
    r = client.post("/api/v1/rx/extract")
    assert r.status_code == 422
    body = r.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "meta" not in body


def test_image_url_gating_on_drug_detail_endpoint(db):
    from app.config import DEFAULT_ALLOWED_IMAGE_HOST
    from app.models import Drug

    r2_url = f"https://{DEFAULT_ALLOWED_IMAGE_HOST}/drugs/branda.webp"
    r2_alt_url = f"https://{DEFAULT_ALLOWED_IMAGE_HOST}/drugs/brandb.webp"
    drug = db.get(Drug, 1)
    drug.image_url = r2_url
    alt_drug = db.get(Drug, 2)
    alt_drug.image_url = r2_alt_url
    db.commit()

    # DAWAI_EXPOSE_IMAGE_URLS=false -> null on search, detail, and alternatives (drug + cards)
    hidden_client = _make_test_client(db, expose_image_urls=False)
    hidden_search = hidden_client.get("/api/v1/drugs/search", params={"q": "branda"}).json()["data"]
    assert hidden_search["items"][0]["image_url"] is None
    assert hidden_client.get("/api/v1/drugs/1").json()["data"]["image_url"] is None
    hidden_alt = hidden_client.get("/api/v1/drugs/1/alternatives").json()["data"]
    assert hidden_alt["drug"]["image_url"] is None
    assert all(item["image_url"] is None for item in hidden_alt["equivalents"])

    # Default (DAWAI_EXPOSE_IMAGE_URLS=true) + matching HTTPS R2 host -> returned on search, detail, and alternatives
    shown_client = _make_test_client(
        db, expose_image_urls=True, allowed_image_hosts=DEFAULT_ALLOWED_IMAGE_HOST
    )
    shown_search = shown_client.get("/api/v1/drugs/search", params={"q": "branda"}).json()["data"]
    assert shown_search["items"][0]["image_url"] == r2_url
    assert shown_client.get("/api/v1/drugs/1").json()["data"]["image_url"] == r2_url
    shown_alt = shown_client.get("/api/v1/drugs/1/alternatives").json()["data"]
    assert shown_alt["drug"]["image_url"] == r2_url
    alt_urls = {item["id"]: item["image_url"] for item in shown_alt["equivalents"]}
    assert alt_urls[2] == r2_alt_url

    # Enabled + non-HTTPS, credentials, >500 chars, or unlisted host -> null
    bad_urls = [
        f"http://{DEFAULT_ALLOWED_IMAGE_HOST}/drugs/branda.webp",
        f"https://user:cred@{DEFAULT_ALLOWED_IMAGE_HOST}/drugs/branda.webp",
        f"https://{DEFAULT_ALLOWED_IMAGE_HOST}/" + "a" * 500,
        "https://unlisted.example.com/drugs/branda.webp",
    ]
    for bad_url in bad_urls:
        drug.image_url = bad_url
        db.commit()
        assert shown_client.get("/api/v1/drugs/1").json()["data"]["image_url"] is None
        bad_search = shown_client.get("/api/v1/drugs/search", params={"q": "branda"}).json()["data"]
        assert bad_search["items"][0]["image_url"] is None


def test_search_returns_503_when_db_not_ready(db):
    client = _make_test_client(db)
    client.app.state.db_ready = False
    r = client.get("/api/v1/drugs/search", params={"q": "branda"})
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_production_cors_star_or_http_startup_raises():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="production", cors_origins="*")

    s_http = Settings(_env_file=None, env="production", cors_origins="http://dawai.example.com")
    with pytest.raises(RuntimeError, match="https://"):
        create_app(s_http)


def test_runtime_db_session_blocks_insert_and_update(tmp_path):
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import sessionmaker

    from app.database import Base, make_runtime_engine, make_write_engine
    from tests.conftest import make_drug, seed

    db_file = tmp_path / "sec_ro.db"
    url = f"sqlite:///{db_file.as_posix()}"
    w_eng = make_write_engine(url)
    try:
        Base.metadata.create_all(w_eng)
        with sessionmaker(bind=w_eng)() as w_sess:
            seed(w_sess)
    finally:
        w_eng.dispose()

    ro_eng = make_runtime_engine(url)
    try:
        with sessionmaker(bind=ro_eng, autoflush=False, autocommit=False)() as sess:
            with pytest.raises(OperationalError):
                sess.add(make_drug(9001, "Blocked Insert"))
                sess.commit()
            sess.rollback()

            with pytest.raises(OperationalError):
                sess.execute(text("UPDATE drugs_normalized SET price_egp = 1.0 WHERE id = 1"))
                sess.commit()
            sess.rollback()
    finally:
        ro_eng.dispose()


def test_health_endpoint_is_rate_limited(db):
    client = _make_test_client(db)
    for _ in range(60):
        assert client.get("/api/v1/health").status_code == 200
    r61 = client.get("/api/v1/health")
    assert r61.status_code == 429
    assert r61.json()["error"]["code"] == "RATE_LIMITED"
    assert int(r61.headers["retry-after"]) >= 1
