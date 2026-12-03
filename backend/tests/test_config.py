import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import BACKEND_DIR, DEFAULT_ALLOWED_IMAGE_HOST, REPO_ROOT, Settings
from app.main import create_app


def _make_settings(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_production_rag_path_uses_tmp_by_default(monkeypatch):
    monkeypatch.delenv("DAWAI_RAG_DB_PATH", raising=False)
    assert _make_settings(env="production").rag_db_path == str(Path(tempfile.gettempdir()) / "rag.db")
    assert _make_settings(env="production", rag_db_path="/custom/rag.db").rag_db_path == "/custom/rag.db"
    assert _make_settings(env="test").rag_db_path == str(BACKEND_DIR / "rag.db")


def test_default_settings_safe_and_absolute():
    s = _make_settings()
    assert s.env == "development"
    assert s.is_production is False
    assert s.api_prefix == "/api/v1"
    assert s.expose_image_urls is True
    assert s.allowed_image_host_set == frozenset({DEFAULT_ALLOWED_IMAGE_HOST})
    assert s.rate_limit_per_minute == 120
    assert s.rate_limit_expensive_per_minute == 10
    assert s.trusted_proxy_list == []
    assert s.log_level == "INFO"
    expected_path = (REPO_ROOT / "data" / "dawai.db").resolve().as_posix()
    assert s.database_url == f"sqlite:///{expected_path}"
    assert Path(s.database_url.removeprefix("sqlite:///")).is_absolute()


def test_env_prefix_overrides(monkeypatch):
    monkeypatch.setenv("DAWAI_ENV", "test")
    monkeypatch.setenv("DAWAI_EXPOSE_IMAGE_URLS", "false")
    monkeypatch.setenv("DAWAI_RATE_LIMIT_PER_MINUTE", "60")
    monkeypatch.setenv("DAWAI_LOG_LEVEL", "warning")
    s = _make_settings()
    assert s.env == "test"
    assert s.expose_image_urls is False
    assert s.rate_limit_per_minute == 60
    assert s.log_level == "WARNING"


def test_unknown_env_raises():
    with pytest.raises(ValidationError):
        _make_settings(env="staging")


def test_wildcard_cors_rejected():
    with pytest.raises(ValidationError):
        _make_settings(cors_origins="*")
    with pytest.raises(ValidationError):
        _make_settings(env="production", cors_origins="*")


def test_production_http_cors_raises():
    s = _make_settings(env="production", cors_origins="http://dawai.example.com")
    with pytest.raises(RuntimeError, match="https://"):
        s.validate_for_production()
    with pytest.raises(RuntimeError, match="https://"):
        create_app(s)


def test_production_empty_cors_raises():
    s = _make_settings(env="production", cors_origins=" , ")
    with pytest.raises(RuntimeError, match="DAWAI_CORS_ORIGINS"):
        s.validate_for_production()


def test_production_valid_https_cors_and_docs_disabled():
    s = _make_settings(env="production", cors_origins="https://dawai.example.com")
    s.validate_for_production(docs_enabled=False, db_reachable=True, schema_version=1, expected_schema_version=1)
    app = create_app(s)
    assert app.docs_url is None
    assert app.redoc_url is None
    assert app.openapi_url is None
    assert app.debug is False


def test_production_fail_fast_checks():
    s = _make_settings(env="production", cors_origins="https://dawai.example.com")
    with pytest.raises(RuntimeError, match="documentation"):
        s.validate_for_production(docs_enabled=True)
    with pytest.raises(RuntimeError, match="read-only"):
        s.validate_for_production(db_reachable=False)
    with pytest.raises(RuntimeError, match="schema_version"):
        s.validate_for_production(schema_version=2, expected_schema_version=1)


def test_allowed_image_hosts_rejects_wildcard_and_schemes():
    with pytest.raises(ValidationError):
        _make_settings(allowed_image_hosts="*")
    with pytest.raises(ValidationError):
        _make_settings(allowed_image_hosts="*.r2.dev")
    with pytest.raises(ValidationError):
        _make_settings(allowed_image_hosts="https://pub-843223ddc562452ba36cfb7886363622.r2.dev")


def test_trusted_proxy_ips_validation():
    s = _make_settings(trusted_proxy_ips="127.0.0.1, ::1")
    assert s.trusted_proxy_set == frozenset({"127.0.0.1", "::1"})
    with pytest.raises(ValidationError):
        _make_settings(trusted_proxy_ips="not-an-ip")


def test_rate_limit_bounds():
    with pytest.raises(ValidationError):
        _make_settings(rate_limit_per_minute=0)
    with pytest.raises(ValidationError):
        _make_settings(rate_limit_per_minute=1001)
    with pytest.raises(ValidationError):
        _make_settings(rate_limit_expensive_per_minute=101)


def test_repr_never_exposes_database_url():
    s = _make_settings(database_url="postgresql://user:superhidden@db.internal/dawai")
    assert "superhidden" not in repr(s)
    assert "db.internal" not in str(s)
