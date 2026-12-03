from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from scripts import audit_otc_readiness, serve_chat_qa
from tests.conftest import FIXTURES, seed


def test_readiness_audit_reads_fixture_without_changing_database(tmp_path):
    database = tmp_path / "audit.sqlite3"
    engine = create_engine("sqlite:///" + database.as_posix())
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed(db)
    engine.dispose()
    before = database.read_bytes()
    result = audit_otc_readiness.audit(database, FIXTURES, FIXTURES / "otc_ingredients.csv")
    assert result["database_unchanged"]
    assert result["counts"]["source_products"] == 0
    assert result["counts"]["runtime_eligible_products"] == 0
    assert database.read_bytes() == before


def test_qa_fixture_is_marked_isolated_and_has_positive_and_closed_paths(monkeypatch):
    monkeypatch.setenv("DAWAI_ENV", "test")
    before = serve_chat_qa.protected_hashes()
    app = serve_chat_qa.create_qa_app()
    directory = Path(app.state.qa_fixture["database"]).parent
    with TestClient(app) as client:
        assert app.state.settings.env == "test"
        health = client.get("/api/v1/health")
        assert health.json()["data"]["drug_count"] == 12
        assert health.headers["X-Dawai-QA"] == "TEST_ONLY_SYNTHETIC_DATA"
        manifest = client.get("/qa").json()
        assert manifest["synthetic_products_only"] and not manifest["real_databases_used"]
        positive = client.post("/api/v1/chat", json={
            "message": "لا", "state": {"symptom_id": "test_symptom", "answers": manifest["positive_answers"]},
        }).json()["data"]
        assert positive["drug_ids"] == [12] and not positive["refused"]
        assert "TEST_ONLY" in positive["answer"] and "TEST_ONLY" in positive["disclaimer"]["message_ar"]
        wrong_scope = client.post("/api/v1/chat", json={
            "message": "لا", "state": {"symptom_id": "test_wrong_scope", "answers": manifest["positive_answers"]},
        }).json()["data"]
        assert wrong_scope["drug_ids"] == [] and wrong_scope["refused"]
        assert wrong_scope["refusal_reason"] == "NO_APPROVED_PRODUCT_FOR_THIS_CONTEXT"
        unknown = client.post("/api/v1/chat", json={
            "message": "مش عارف", "state": {"symptom_id": "test_symptom", "answers": {"rf_one": "unknown"}},
        }).json()["data"]
        assert unknown["refused"] and unknown["drug_ids"] == []
        kid = client.post("/api/v1/chat", json={"message": "طفل عنده عرض تجريبي"}).json()["data"]
        assert kid["refusal_reason"] == "SPECIAL_POPULATION" and kid["drug_ids"] == []
        adult_not_confirmed = client.post("/api/v1/chat", json={
            "message": "لا", "state": {"symptom_id": "test_symptom", "answers": {"rf_one": "no", "q_adult": "no"}},
        }).json()["data"]
        assert adult_not_confirmed["refusal_reason"] == "ADULT_AGE_NOT_CONFIRMED"
    assert not directory.exists()
    assert serve_chat_qa.protected_hashes() == before


def test_qa_fixture_refuses_production_before_creating_files(monkeypatch):
    monkeypatch.setenv("DAWAI_ENV", "production")
    with pytest.raises(RuntimeError, match="forbidden in production"):
        serve_chat_qa.create_qa_app()
