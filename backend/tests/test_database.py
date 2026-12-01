import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app import database
from app.config import get_settings
from app.database import (
    Base,
    get_db,
    get_engine,
    make_runtime_engine,
    make_write_engine,
    reset_db_caches,
    to_readonly_sqlite_url,
)
from app.main import create_app
from app.models import SCHEMA_VERSION, DatasetMeta, Drug
from tests.conftest import make_drug, seed


def _build_temp_db(db_path: Path, *, schema_version: int = SCHEMA_VERSION) -> str:
    url = f"sqlite:///{db_path.resolve().as_posix()}"
    engine = make_write_engine(url)
    try:
        Base.metadata.create_all(engine)
        session = sessionmaker(bind=engine, expire_on_commit=False)()
        try:
            seed(session)
            if schema_version != SCHEMA_VERSION:
                meta = session.get(DatasetMeta, 1)
                meta.schema_version = schema_version
                session.commit()
        finally:
            session.close()
    finally:
        engine.dispose()
    return url


def test_lazy_engine_has_no_side_effects():
    reset_db_caches()
    assert get_engine.cache_info().currsize == 0


def test_runtime_engine_is_read_only(tmp_path):
    db_file = tmp_path / "catalog.db"
    url = _build_temp_db(db_file)
    ro_engine = make_runtime_engine(url)
    try:
        with ro_engine.connect() as conn:
            assert conn.execute(text("PRAGMA query_only")).scalar() == 1
            count = conn.execute(text("SELECT COUNT(*) FROM drugs_normalized")).scalar()
            assert count == 12

        SessionRO = sessionmaker(bind=ro_engine, autoflush=False, autocommit=False)
        with SessionRO() as session:
            assert session.get(Drug, 1).name_en == "BrandA 500"

            with pytest.raises(OperationalError):
                session.add(make_drug(999, "Unauthorized Insert"))
                session.commit()
            session.rollback()

            with pytest.raises(OperationalError):
                session.execute(text("UPDATE drugs_normalized SET price_egp = 1.0 WHERE id = 1"))
                session.commit()
            session.rollback()

            with pytest.raises(OperationalError):
                session.execute(text("DELETE FROM drugs_normalized WHERE id = 1"))
                session.commit()
            session.rollback()

        with ro_engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM drugs_normalized")).scalar() == 12
            assert conn.execute(text("SELECT price_egp FROM drugs_normalized WHERE id = 1")).scalar() == 32.0
    finally:
        ro_engine.dispose()


def test_runtime_engine_missing_file_fails_without_creating(tmp_path):
    missing = tmp_path / "does_not_exist.db"
    url = f"sqlite:///{missing.resolve().as_posix()}"
    ro_engine = make_runtime_engine(url)
    try:
        with pytest.raises(OperationalError):
            with ro_engine.connect():
                pass
        assert not missing.exists()
    finally:
        ro_engine.dispose()


def test_to_readonly_sqlite_url_handles_spaces_and_rewrites_rw(tmp_path):
    spaced = tmp_path / "sub dir" / "my db.db"
    ro = to_readonly_sqlite_url(f"sqlite:///{spaced.as_posix()}")
    assert ro.startswith("sqlite:///file:")
    assert ro.endswith("?mode=ro&uri=true")
    assert "%20" in ro

    rewritten = to_readonly_sqlite_url(f"sqlite:///file:{spaced.as_posix()}?mode=rw&uri=true")
    assert rewritten == ro


def test_postgresql_runtime_engine_passes_read_only_options(monkeypatch):
    captured: dict = {}

    def fake_create_engine(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return object()

    monkeypatch.setattr(database, "create_engine", fake_create_engine)
    make_runtime_engine("postgresql+psycopg://reader@db.example/dawai")
    assert captured["kwargs"]["pool_pre_ping"] is True
    assert captured["kwargs"]["connect_args"] == {"options": "-c default_transaction_read_only=on"}


def test_unsupported_scheme_rejected():
    with pytest.raises(ValueError):
        make_runtime_engine("mysql://user@host/db")
    with pytest.raises(ValueError):
        make_write_engine("mysql://user@host/db")


def test_get_db_yields_and_always_closes(tmp_path, monkeypatch):
    db_file = tmp_path / "get_db.db"
    url = _build_temp_db(db_file)
    monkeypatch.setenv("DAWAI_DATABASE_URL", url)
    get_settings.cache_clear()
    reset_db_caches()

    closed = False
    try:
        gen = get_db()
        session = next(gen)
        orig_close = session.close

        def tracked_close():
            nonlocal closed
            closed = True
            orig_close()

        session.close = tracked_close
        assert session.get(Drug, 1).name_en == "BrandA 500"
        with pytest.raises(RuntimeError):
            gen.throw(RuntimeError("boom"))
        assert closed is True
    finally:
        reset_db_caches()
        get_settings.cache_clear()


def test_startup_missing_db_starts_degraded_in_development(tmp_path, monkeypatch, caplog):
    missing = tmp_path / "missing_runtime.db"
    monkeypatch.setenv("DAWAI_ENV", "development")
    monkeypatch.setenv("DAWAI_DATABASE_URL", f"sqlite:///{missing.resolve().as_posix()}")
    get_settings.cache_clear()
    reset_db_caches()

    try:
        app = create_app()
        with caplog.at_level(logging.ERROR, logger="Dawaii"):
            with TestClient(app) as client:
                assert not missing.exists()
                assert app.state.db_ready is False
                assert app.state.matcher is None
                assert any("degraded" in rec.message for rec in caplog.records)

                health = client.get("/api/v1/health")
                assert health.status_code == 200
                body = health.json()
                assert body["success"] is True
                assert body["data"]["status"] == "degraded"
                assert body["data"]["database"] is False
                assert body["data"]["drug_count"] == 0
                assert str(missing) not in health.text

                search = client.get("/api/v1/drugs/search", params={"q": "branda"})
                assert search.status_code == 503
                assert search.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    finally:
        reset_db_caches()
        get_settings.cache_clear()


def test_startup_missing_db_refuses_in_production(tmp_path, monkeypatch):
    missing = tmp_path / "missing_prod.db"
    monkeypatch.setenv("DAWAI_ENV", "production")
    monkeypatch.setenv("DAWAI_CORS_ORIGINS", "https://dawai.example.com")
    monkeypatch.setenv("DAWAI_DATABASE_URL", f"sqlite:///{missing.resolve().as_posix()}")
    get_settings.cache_clear()
    reset_db_caches()

    try:
        app = create_app()
        with pytest.raises(RuntimeError, match="read-only"):
            with TestClient(app):
                pass
        assert not missing.exists()
    finally:
        reset_db_caches()
        get_settings.cache_clear()


def test_startup_valid_db_reports_ok_and_serves_search(tmp_path, monkeypatch):
    db_file = tmp_path / "valid_runtime.db"
    url = _build_temp_db(db_file)
    monkeypatch.setenv("DAWAI_ENV", "development")
    monkeypatch.setenv("DAWAI_DATABASE_URL", url)
    get_settings.cache_clear()
    reset_db_caches()

    try:
        app = create_app()
        with TestClient(app) as client:
            assert app.state.db_ready is True
            health = client.get("/api/v1/health").json()
            assert health["success"] is True
            assert health["data"]["status"] == "ok"
            assert health["data"]["database"] is True
            assert health["data"]["drug_count"] == 12

            search = client.get("/api/v1/drugs/search", params={"q": "branda"})
            assert search.status_code == 200
            assert search.json()["data"]["items"][0]["id"] == 1
    finally:
        reset_db_caches()
        get_settings.cache_clear()


def test_startup_schema_version_mismatch_degrades_in_dev(tmp_path, monkeypatch, caplog):
    db_file = tmp_path / "wrong_schema.db"
    url = _build_temp_db(db_file, schema_version=SCHEMA_VERSION + 1)
    monkeypatch.setenv("DAWAI_ENV", "development")
    monkeypatch.setenv("DAWAI_DATABASE_URL", url)
    get_settings.cache_clear()
    reset_db_caches()

    try:
        app = create_app()
        with caplog.at_level(logging.ERROR, logger="Dawaii"):
            with TestClient(app) as client:
                assert app.state.db_ready is False
                assert app.state.matcher is None
                assert any("schema_version" in rec.message for rec in caplog.records)

                health = client.get("/api/v1/health").json()
                assert health["data"]["status"] == "degraded"
                assert health["data"]["database"] is False

                search = client.get("/api/v1/drugs/search", params={"q": "branda"})
                assert search.status_code == 503
                assert search.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    finally:
        reset_db_caches()
        get_settings.cache_clear()


def test_startup_schema_version_mismatch_refuses_in_production(tmp_path, monkeypatch):
    db_file = tmp_path / "wrong_schema_prod.db"
    url = _build_temp_db(db_file, schema_version=SCHEMA_VERSION + 1)
    monkeypatch.setenv("DAWAI_ENV", "production")
    monkeypatch.setenv("DAWAI_CORS_ORIGINS", "https://dawai.example.com")
    monkeypatch.setenv("DAWAI_DATABASE_URL", url)
    get_settings.cache_clear()
    reset_db_caches()

    try:
        app = create_app()
        with pytest.raises(RuntimeError, match="schema_version"):
            with TestClient(app):
                pass
    finally:
        reset_db_caches()
        get_settings.cache_clear()
