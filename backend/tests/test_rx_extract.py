"""Tests for POST /api/v1/rx/extract and backend/app/engines/vision.py."""

from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.database import get_db
from app.engines import vision
from app.engines.matcher import Matcher
from app.main import create_app


def _make_image_bytes(
    fmt: str,
    *,
    size: tuple[int, int] = (32, 32),
    mode: str = "RGB",
    with_exif: bool = False,
) -> bytes:
    buf = io.BytesIO()
    color = (120, 180, 210, 128) if mode == "RGBA" else (120, 180, 210)
    img = Image.new(mode, size, color)
    save_kwargs: dict = {}
    if with_exif and fmt == "JPEG":
        exif = img.getexif()
        exif[0x010E] = "Sensitive Patient Camera EXIF"
        exif[0x010F] = "SecretPhoneModel"
        save_kwargs["exif"] = exif.tobytes()
    img.save(buf, format=fmt, **save_kwargs)
    return buf.getvalue()


def _make_animated_webp_bytes() -> bytes:
    buf = io.BytesIO()
    f1 = Image.new("RGB", (16, 16), (255, 0, 0))
    f2 = Image.new("RGB", (16, 16), (0, 255, 0))
    f1.save(buf, format="WEBP", save_all=True, append_images=[f2], duration=100, loop=0)
    return buf.getvalue()


def _make_client(db, **settings_overrides) -> TestClient:
    defaults = {
        "env": "development",
        "vision_api_url": "https://vision-worker.example.test",
        "vision_api_token": "secret-worker-token-xyz",
        "vision_timeout_seconds": 15.0,
    }
    defaults.update(settings_overrides)
    settings = Settings(_env_file=None, **defaults)
    app = create_app(settings)
    app.dependency_overrides[get_db] = lambda: db
    app.state.matcher = Matcher.from_session(db)
    app.state.db_ready = True
    return TestClient(app, raise_server_exceptions=False)


class _StubAsyncClient:
    """Drop-in replacement for httpx.AsyncClient capturing outbound worker requests."""

    def __init__(self, handler, captured: list[dict], **_kwargs):
        self._handler = handler
        self._captured = captured

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, *, files=None, headers=None, **_kwargs):
        files_dict = files or {}
        file_field = "file" if "file" in files_dict else "image"
        image_tuple = files_dict.get(file_field)
        uploaded_bytes = image_tuple[1] if image_tuple else b""
        self._captured.append(
            {
                "url": url,
                "headers": dict(headers or {}),
                "file_field": file_field if image_tuple else None,
                "filename": image_tuple[0] if image_tuple else None,
                "content_type": image_tuple[2] if image_tuple else None,
                "bytes": uploaded_bytes,
            }
        )
        return self._handler(len(self._captured))


def _patch_httpx(monkeypatch, handler) -> list[dict]:
    captured: list[dict] = []

    def factory(*args, **kwargs):
        return _StubAsyncClient(handler, captured, **kwargs)

    monkeypatch.setattr(vision.httpx, "AsyncClient", factory)
    return captured


def _json_response(status_code: int, payload: object) -> httpx.Response:
    req = httpx.Request("POST", "https://vision-worker.example.test/extract")
    return httpx.Response(status_code=status_code, json=payload, request=req)


def _text_response(status_code: int, text: str) -> httpx.Response:
    req = httpx.Request("POST", "https://vision-worker.example.test/extract")
    return httpx.Response(status_code=status_code, text=text, request=req)


# ---------------------------------------------------------------------------
# (a) Valid JPEG, PNG, and WebP uploads: MATCHED, AMBIGUOUS, NOT_FOUND, lab_tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fmt", "filename", "mime", "mode", "with_exif"),
    [
        ("JPEG", "rx.jpg", "image/jpeg", "RGB", True),
        ("PNG", "rx.png", "image/png", "RGBA", False),
        ("WEBP", "rx.webp", "image/webp", "RGB", False),
    ],
)
def test_rx_extract_valid_jpeg_png_webp_and_resolution(
    db, monkeypatch, fmt, filename, mime, mode, with_exif
):
    worker_payload = {
        "ok": True,
        "items": [
            {
                "raw_text": "Rx BrandA 500mg tabs",
                "name_guess": "Rx BrandA 500mg tabs",
                "strength_guess": "500 mg",
                "form_guess": "tablet",
                "instructions": "قرص مرتين يومياً",
                "confidence": 0.94,
                "type": "drug",
            },
            {
                "raw_text": "Brand tabs",
                "name_guess": "Brand tabs",
                "strength_guess": None,
                "form_guess": "tablet",
                "confidence": 0.78,
                "type": "drug",
            },
            {
                "raw_text": "NonExistentZyx 250mg cap",
                "name_guess": "NonExistentZyx 250mg cap",
                "strength_guess": "250 mg",
                "form_guess": "capsule",
                "confidence": 0.42,
                "type": "drug",
            },
            {
                "raw_text": "قرص واحد كل 8 ساعات بعد الأكل",
                "name_guess": "قرص واحد كل 8 ساعات بعد الأكل",
                "confidence": 0.9,
                "type": "drug",
            },
            {
                "raw_text": "CBC + HbA1c",
                "name_guess": "CBC + HbA1c",
                "confidence": 0.91,
                "type": "lab_test",
            },
            {
                "raw_text": "TSH & Free T4",
                "name_guess": "TSH & Free T4",
                "confidence": 0.85,
                "type": "other",
            },
        ],
    }

    captured = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, worker_payload))
    client = _make_client(db)
    raw_img = _make_image_bytes(fmt, mode=mode, with_exif=with_exif)

    resp = client.post("/api/v1/rx/extract", files={"image": (filename, raw_img, mime)})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert "meta" not in body

    data = body["data"]
    # Arabic-only instruction line skipped; lab_test + other moved into lab_tests
    assert len(data["items"]) == 3
    assert data["lab_tests"] == ["CBC + HbA1c", "TSH & Free T4"]

    by_raw = {item["raw_text"]: item for item in data["items"]}

    matched = by_raw["Rx BrandA 500mg tabs"]
    assert matched["status"] == "MATCHED"
    assert matched["extracted"]["name"] == "BrandA"
    assert matched["extracted"]["strength"] == "500 mg"
    assert matched["extracted"]["form"] == "tablet"
    assert matched["extracted"]["instructions"] == "قرص مرتين يومياً"
    assert len(matched["candidates"]) == 1
    assert matched["candidates"][0]["id"] == 1
    assert matched["candidates"][0]["name_en"] == "BrandA 500"

    ambiguous = by_raw["Brand tabs"]
    assert ambiguous["status"] == "AMBIGUOUS"
    assert ambiguous["extracted"]["name"] == "Brand"
    assert len(ambiguous["candidates"]) >= 2

    not_found = by_raw["NonExistentZyx 250mg cap"]
    assert not_found["status"] == "NOT_FOUND"
    assert not_found["candidates"] == []

    # Warnings present for NOT_FOUND and low confidence (<0.5)
    assert vision.WARN_NOT_FOUND_AR in data["warnings"]
    assert vision.WARN_LOW_CONFIDENCE_AR in data["warnings"]
    assert vision.WARN_HIGH_FAILURE_RATE_AR not in data["warnings"]

    # Outbound worker request checks: URL, token header, clean RGB EXIF-stripped bytes
    assert len(captured) == 1
    assert captured[0]["url"] == "https://vision-worker.example.test/extract"
    assert captured[0]["headers"].get("X-Vision-Token") == "secret-worker-token-xyz"
    assert b"Sensitive Patient Camera EXIF" not in captured[0]["bytes"]
    assert b"SecretPhoneModel" not in captured[0]["bytes"]
    with Image.open(io.BytesIO(captured[0]["bytes"])) as cleaned_img:
        assert cleaned_img.mode == "RGB"
        assert len(cleaned_img.getexif()) == 0


def test_rx_extract_unreadable_and_high_failure_rate_warnings(db, monkeypatch):
    worker_payload = {
        "ok": True,
        "items": [
            {
                "raw_text": "BrandA 500mg tab",
                "name_guess": "BrandA 500mg tab",
                "strength_guess": "500 mg",
                "confidence": 0.95,
                "type": "drug",
            },
            {
                "raw_text": "[UNREADABLE]",
                "name_guess": "",
                "confidence": 0.1,
                "status": "UNREADABLE",
                "type": "drug",
            },
        ],
    }
    _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, worker_payload))
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data["items"]) == 2
    assert data["items"][1]["status"] == "NOT_FOUND"
    assert vision.WARN_UNREADABLE_AR in data["warnings"]
    assert vision.WARN_NOT_FOUND_AR in data["warnings"]
    assert vision.WARN_LOW_CONFIDENCE_AR in data["warnings"]
    # 1 of 2 items failed to match => 50% >= 50% threshold
    assert vision.WARN_HIGH_FAILURE_RATE_AR in data["warnings"]


# ---------------------------------------------------------------------------
# (b) Plain text disguised as .jpg -> 415 UNSUPPORTED_MEDIA_TYPE (+ animated / pixel bomb)
# ---------------------------------------------------------------------------


def test_rx_extract_disguised_plain_text_returns_415(db, monkeypatch):
    called = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, {"ok": True, "items": []}))
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("prescription.jpg", b"This is plain text, not a JPEG!", "image/jpeg")},
    )
    assert resp.status_code == 415
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"
    assert "meta" not in body
    assert called == []


def test_rx_extract_rejects_animated_webp_with_415(db, monkeypatch):
    called = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, {"ok": True, "items": []}))
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("anim.webp", _make_animated_webp_bytes(), "image/webp")},
    )
    assert resp.status_code == 415
    assert resp.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"
    assert called == []


def test_rx_extract_rejects_pixel_bomb_with_413(db, monkeypatch):
    # Temporarily lower MAX_IMAGE_PIXELS so we don't allocate a huge test image in RAM
    monkeypatch.setattr(vision, "MAX_IMAGE_PIXELS", 100)
    called = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, {"ok": True, "items": []}))
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("big.png", _make_image_bytes("PNG", size=(20, 20)), "image/png")},
    )
    assert resp.status_code == 413
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "FILE_TOO_LARGE"
    assert "meta" not in body
    assert called == []


# ---------------------------------------------------------------------------
# (c) Worker LOW_IMAGE_QUALITY -> 422 LOW_IMAGE_QUALITY (no retry)
# ---------------------------------------------------------------------------


def test_rx_extract_low_image_quality_returns_422_without_retry(db, monkeypatch):
    arabic_msg = "الصورة مهزوزة ومظلمة، يرجى تصوير الروشتة بإضاءة أوضح."
    captured = _patch_httpx(
        monkeypatch,
        lambda _attempt: _json_response(
            200,
            {"ok": False, "error_code": "LOW_IMAGE_QUALITY", "message_ar": arabic_msg},
        ),
    )
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("blurry.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "LOW_IMAGE_QUALITY"
    assert body["error"]["message"] == arabic_msg
    assert "meta" not in body
    assert len(captured) == 1


# ---------------------------------------------------------------------------
# (d) Worker down / unset VISION_API_URL / timeout / malformed JSON -> 503 VISION_UNAVAILABLE
# ---------------------------------------------------------------------------


def test_rx_extract_unset_vision_api_url_returns_503(db, monkeypatch):
    called = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, {"ok": True, "items": []}))
    client = _make_client(db, vision_api_url=None)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.png", _make_image_bytes("PNG"), "image/png")},
    )
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VISION_UNAVAILABLE"
    assert "meta" not in body
    assert called == []


def test_rx_extract_worker_down_retries_once_then_503(db, monkeypatch):
    def fail_connect(_attempt):
        raise httpx.ConnectError("Connection refused")

    captured = _patch_httpx(monkeypatch, fail_connect)
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VISION_UNAVAILABLE"
    assert "Connection refused" not in resp.text
    assert "meta" not in body
    assert len(captured) == 2


def test_rx_extract_worker_timeout_retries_once_then_503(db, monkeypatch):
    def fail_timeout(_attempt):
        raise httpx.ReadTimeout("Timed out")

    captured = _patch_httpx(monkeypatch, fail_timeout)
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "VISION_UNAVAILABLE"
    assert len(captured) == 2


@pytest.mark.parametrize(
    "bad_responder",
    [
        lambda _a: _text_response(200, "not valid json"),
        lambda _a: _json_response(200, {"ok": True, "unexpected": "missing_items"}),
        lambda _a: _json_response(200, {"ok": True, "items": [{"confidence": "not-a-number"}]}),
        lambda _a: _json_response(200, ["not-an-object"]),
    ],
)
def test_rx_extract_malformed_worker_json_retries_once_then_503(db, monkeypatch, bad_responder):
    captured = _patch_httpx(monkeypatch, bad_responder)
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VISION_UNAVAILABLE"
    assert "meta" not in body
    assert len(captured) == 2


def test_rx_extract_recovers_on_single_retry(db, monkeypatch):
    def flaky(attempt):
        if attempt == 1:
            return _text_response(502, "Bad Gateway")
        return _json_response(
            200,
            {
                "ok": True,
                "items": [
                    {
                        "raw_text": "BrandA 500mg tab",
                        "name_guess": "BrandA 500mg tab",
                        "strength_guess": "500 mg",
                        "confidence": 0.96,
                        "type": "drug",
                    }
                ],
            },
        )

    captured = _patch_httpx(monkeypatch, flaky)
    client = _make_client(db)
    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 200
    assert len(captured) == 2
    assert resp.json()["data"]["items"][0]["status"] == "MATCHED"
    assert resp.json()["data"]["warnings"] == []


# ---------------------------------------------------------------------------
# (e) Privacy guarantee: zero temp files created & zero prescription text logged
# ---------------------------------------------------------------------------


def test_rx_extract_privacy_no_temp_files_and_no_logged_prescription_text(
    db, monkeypatch, caplog
):
    secret_drug = "SuperSecretPatientDrug987"
    secret_instr = "تعليمات خاصة بالمريض 987654"
    secret_lab = "SecretLabTestPanel555"
    secret_token = "ultra-secret-vision-token-999"

    worker_payload = {
        "ok": True,
        "items": [
            {
                "raw_text": f"Rx {secret_drug} 500mg tabs",
                "name_guess": f"{secret_drug} 500mg",
                "instructions": secret_instr,
                "confidence": 0.9,
                "type": "drug",
            },
            {
                "raw_text": secret_lab,
                "name_guess": secret_lab,
                "confidence": 0.9,
                "type": "lab_test",
            },
        ],
    }
    _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, worker_payload))

    def _forbid_disk_temp(*args, **kwargs):
        raise AssertionError("Temporary file creation on disk is forbidden for prescription images.")

    monkeypatch.setattr(tempfile, "TemporaryFile", _forbid_disk_temp)
    monkeypatch.setattr(tempfile, "NamedTemporaryFile", _forbid_disk_temp)
    monkeypatch.setattr(tempfile, "mkstemp", _forbid_disk_temp)

    raw_jpeg = _make_image_bytes("JPEG", with_exif=True)
    tmp_dir = Path(tempfile.gettempdir())
    before_entries = set(tmp_dir.iterdir())

    client = _make_client(db, vision_api_token=secret_token)
    with caplog.at_level(logging.DEBUG):
        resp = client.post(
            "/api/v1/rx/extract",
            files={"image": ("patient_john_doe_rx.jpg", raw_jpeg, "image/jpeg")},
        )

    assert resp.status_code == 200
    after_entries = set(tmp_dir.iterdir())
    assert after_entries == before_entries

    server_logs = "\n".join(
        rec.getMessage() for rec in caplog.records if not rec.name.startswith("httpx")
    )
    for forbidden in (
        secret_drug,
        secret_instr,
        secret_lab,
        secret_token,
        "patient_john_doe_rx.jpg",
        "Sensitive Patient Camera EXIF",
        "vision-worker.example.test",
    ):
        assert forbidden not in server_logs


# ---------------------------------------------------------------------------
# Config & normalization unit checks
# ---------------------------------------------------------------------------


def test_vision_config_env_aliases_and_safe_repr(monkeypatch):
    s_default = Settings(_env_file=None)
    assert s_default.VISION_API_URL is None
    assert s_default.VISION_API_TOKEN is None
    assert s_default.VISION_TIMEOUT_SECONDS == 45.0

    monkeypatch.setenv("VISION_API_URL", "https://kaggle-worker.example.com/")
    monkeypatch.setenv("VISION_API_TOKEN", "top-secret-tok")
    monkeypatch.setenv("VISION_TIMEOUT_SECONDS", "60.5")
    s_env = Settings(_env_file=None)
    assert s_env.VISION_API_URL == "https://kaggle-worker.example.com"
    assert s_env.VISION_API_TOKEN == "top-secret-tok"
    assert s_env.VISION_TIMEOUT_SECONDS == 60.5
    assert "top-secret-tok" not in repr(s_env)
    assert "kaggle-worker.example.com" not in str(s_env)


def test_normalize_extracted_drug_name_strips_noise():
    assert vision.normalize_extracted_drug_name("Rx Augmentin 1000mg tabs") == "Augmentin"
    assert vision.normalize_extracted_drug_name("1) Panadol Extra 500 mg cap") == "Panadol Extra"
    assert vision.normalize_extracted_drug_name("Voltaren 1% gel") == "Voltaren"
    assert vision.normalize_extracted_drug_name("Amoxil 250mg/5ml syrup") == "Amoxil"
    assert vision.normalize_extracted_drug_name("Concor 5 mg f.c.tabs") == "Concor"
    assert vision.is_arabic_only_instruction("قرص كل 8 ساعات بعد الأكل") is True
    assert vision.is_arabic_only_instruction("مرتين يومياً قبل النوم") is True
    assert vision.is_arabic_only_instruction("بنادول") is False
    assert vision.is_arabic_only_instruction("Panadol 500 mg") is False


def test_analyze_rx_worker_format_supported(db, monkeypatch):
    payload = {
        "success": True,
        "retake_warning": False,
        "safety_warnings": [],
        "drugs": [
            {
                "raw_text": "BrandA 500 mg tab",
                "status": "CONFIDENT",
                "confidence": 85.5,
                "instructions": "1 tab tid",
            }
        ],
    }
    captured = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, payload))
    client = _make_client(
        db,
        vision_api_url="https://rx-tunnel.example.test/analyze-rx",
        vision_api_token=None,
    )

    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )
    assert resp.status_code == 200
    assert captured[0]["url"] == "https://rx-tunnel.example.test/analyze-rx"
    assert captured[0]["file_field"] == "file"
    item = resp.json()["data"]["items"][0]
    assert item["status"] == "MATCHED"
    assert item["confidence"] == pytest.approx(0.855)
    assert item["extracted"]["name"] == "BrandA"
    assert item["extracted"]["strength"] == "500 mg"
    assert item["extracted"]["form"] == "TABLET"
    assert item["extracted"]["instructions"] == "1 tab tid"
    assert [candidate["id"] for candidate in item["candidates"]] == [1]


def test_analyze_rx_worker_confidence_does_not_resolve_ambiguous_name(db, monkeypatch):
    # The catalog contains BrandA/BrandB/etc.; "Brand A" is not an exact catalog name.
    payload = {
        "success": True,
        "drugs": [{"raw_text": "Brand A 500 mg tab", "status": "CONFIDENT", "confidence": 100}],
    }
    _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, payload))
    client = _make_client(db, vision_api_url="https://rx-tunnel.example.test/analyze-rx")

    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )

    assert resp.status_code == 200
    item = resp.json()["data"]["items"][0]
    assert item["confidence"] == 1.0
    assert item["extracted"]["name"] == "Brand A"
    assert item["status"] == "AMBIGUOUS"
    candidate_ids = [candidate["id"] for candidate in item["candidates"]]
    assert 1 in candidate_ids
    assert len(candidate_ids) > 1


def test_analyze_rx_worker_accepts_structured_safety_warnings(db, monkeypatch):
    payload = {
        "success": True,
        "retake_warning": False,
        "safety_warnings": [
            {
                "type": "DUPLICATE_ACTIVE_INGREDIENT",
                "active_ingredient": "levocetirizine",
                "drugs": ["BrandA 500mg tab"],
                "message": "تحذير طبي: تكرار المادة الفعالة.",
            }
        ],
        "drugs": [
            {
                "raw_text": "BrandA 500mg tab",
                "status": "CONFIDENT",
                "confidence": 88.0,
            }
        ],
    }
    captured = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, payload))
    client = _make_client(db, vision_api_url="https://rx-tunnel.example.test/analyze-rx")

    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )

    assert resp.status_code == 200
    assert len(captured) == 1
    data = resp.json()["data"]
    assert "تحذير طبي: تكرار المادة الفعالة." in data["warnings"]
    assert data["items"][0]["status"] in {"MATCHED", "AMBIGUOUS"}


def test_analyze_rx_worker_accepts_fast_medications_string_list(db, monkeypatch):
    payload = {
        "success": True,
        "medications": ["BrandA 500 mg"],
        "raw_lines": ["BrandA 500 mg"],
        "count": 1,
        "processing_seconds": 1.9,
    }
    captured = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, payload))
    client = _make_client(db, vision_api_url="https://rx-tunnel.example.test/analyze-rx")

    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )

    assert resp.status_code == 200
    assert len(captured) == 1
    item = resp.json()["data"]["items"][0]
    assert item["status"] == "MATCHED"
    assert item["extracted"]["name"] == "BrandA"
    assert item["extracted"]["strength"] == "500 mg"
    assert [candidate["id"] for candidate in item["candidates"]] == [1]


def test_analyze_rx_worker_no_medications_detected_returns_422_without_retry(db, monkeypatch):
    payload = {
        "success": False,
        "error_code": "NO_MEDICATIONS_DETECTED",
        "message": "لم يتم التعرف على أسماء أدوية واضحة — برجاء إعادة التصوير بإضاءة ووضوح أعلى.",
        "medications": [],
        "raw_lines": [],
        "count": 0,
    }
    captured = _patch_httpx(monkeypatch, lambda _attempt: _json_response(200, payload))
    client = _make_client(db, vision_api_url="https://rx-tunnel.example.test/analyze-rx")

    resp = client.post(
        "/api/v1/rx/extract",
        files={"image": ("rx.jpg", _make_image_bytes("JPEG"), "image/jpeg")},
    )

    assert resp.status_code == 422
    assert len(captured) == 1
    body = resp.json()
    assert body["error"]["code"] == "LOW_IMAGE_QUALITY"
    assert "برجاء إعادة التصوير" in body["error"]["message"]
