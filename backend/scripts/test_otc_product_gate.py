"""Synthetic regressions for approved OTC publication and adult product authorization.

No production catalog, pharmacist sign-off, or existing test fixture is modified.
"""

import csv
import hashlib
import sqlite3
from contextlib import closing
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.chat.triage.fsm import next_step
from app.chat.triage.kb import load_kb
from app.chat.triage.otc_identity import identity_digest
from app.chat.triage.products import ReviewedProductContext, approved_products
from app.database import Base, get_db
from app.engines.matcher import Matcher
from app.main import create_app
from app.models import Drug, OtcLink, OtcProduct, SafetyFlag
from scripts.otc_import_validation import LINK_COLUMNS, PRODUCT_COLUMNS
from scripts.otc_publication import publish_otc
from tests.conftest import make_drug

STAMP = date(2026, 1, 1)


def _engine(url="sqlite://"):
    engine = create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def _drug():
    return make_drug(
        901, "Synthetic product 500 tablet", product_id="synthetic-product",
        active_ingredient_key="syntheticingredient", active_ingredients=["syntheticingredient"],
        equivalence_key="syntheticingredient|500mg|TABLET|IMMEDIATE|ORAL",
        release_assumed=False, release_risk=False, possible_duplicate=False, needs_review=False,
        dispensing_status="OTC",
    )


def _parent():
    return OtcProduct(
        otc_id="synthetic-otc", trade_name="Synthetic product", ingredient_names="syntheticingredient",
        form_group="TABLET", release_hint="IMMEDIATE_OR_UNSPECIFIED", strength_raw="500 mg",
        adult_ok=True, pediatric_only=False, min_age_years=18, as_in_leaflet=False,
        needs_review=False, source="synthetic test evidence", verification_status="PHARMACIST_REVIEWED",
        reviewed_by="synthetic reviewer", reviewed_at=STAMP,
    )


def _context():
    return ReviewedProductContext(
        otc_id="synthetic-otc", ingredient_key="syntheticingredient", dosage_form="TABLET", route="ORAL",
        release_type="IMMEDIATE", max_duration_days=2, reviewed_by="synthetic reviewer", reviewed_at=STAMP,
        source="synthetic context evidence", clinical_status="PHARMACIST_REVIEWED", symptom_id="synthetic_symptom",
    )


@pytest.fixture()
def approved():
    engine = _engine()
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        drug, parent = _drug(), _parent()
        db.add_all([drug, parent])
        db.commit()
        link = OtcLink(
            otc_id=parent.otc_id, product_id=drug.id, match_class="STRONG", source="synthetic link evidence",
            verification_status="PHARMACIST_REVIEWED", needs_review=False,
            reviewed_by="synthetic reviewer", reviewed_at=STAMP,
            catalog_identity_sha256=identity_digest(drug), validated_catalog_sha256="a" * 64,
        )
        db.add(link)
        db.commit()
        yield SimpleNamespace(db=db, engine=engine, drug=drug, parent=parent, link=link, context=_context())
    engine.dispose()


def _recommend(approved, **overrides):
    arguments = {
        "adult_confirmed": True, "symptom_id": "synthetic_symptom", "context": (approved.context,),
    }
    arguments.update(overrides)
    return approved_products(approved.db, ["syntheticingredient"], **arguments)


def test_reviewed_exact_product_and_symptom_binding_positive_control(approved):
    assert [drug.id for drug in _recommend(approved)] == [901]
    assert not approved.db.new and not approved.db.dirty and not approved.db.deleted


@pytest.mark.parametrize("answer", [False, None, "yes", "unknown", 18, 1])
def test_age_requires_explicit_boolean_confirmation(approved, answer):
    assert _recommend(approved, adult_confirmed=answer) == []


@pytest.mark.parametrize("changes", [
    {"clinical_status": "DRAFT"}, {"reviewed_by": " "}, {"reviewed_at": date.today() + timedelta(days=1)},
    {"reviewed_at": "not-a-date"}, {"source": ""}, {"symptom_id": "another_symptom"},
    {"ingredient_key": "ingredient"}, {"otc_id": "another-product"}, {"dosage_form": "SYRUP"},
    {"route": "TOPICAL"}, {"release_type": "EXTENDED"}, {"max_duration_days": 0},
    {"max_duration_days": True},
])
def test_incomplete_draft_or_mismatched_context_never_authorizes_product(approved, changes):
    binding = replace(approved.context, **changes)
    assert _recommend(approved, context=(binding,)) == []


def test_missing_scope_context_and_conflicting_bindings_fail_closed(approved):
    assert _recommend(approved, context=()) == []
    assert _recommend(approved, context=None) == []
    assert _recommend(approved, symptom_id="") == []
    assert approved_products(approved.db, [], adult_confirmed=True, symptom_id="synthetic_symptom") == []
    conflicting = replace(approved.context, max_duration_days=3)
    assert _recommend(approved, context=(approved.context, conflicting)) == []


@pytest.mark.parametrize("target,field,value", [
    ("parent", "reviewed_by", " "), ("parent", "verification_status", "PRELIMINARY"),
    ("parent", "reviewed_at", date.today() + timedelta(days=1)), ("parent", "source", ""),
    ("parent", "needs_review", True), ("parent", "review_reasons", "unresolved"),
    ("parent", "adult_ok", None), ("parent", "pediatric_only", True),
    ("parent", "min_age_years", None), ("parent", "min_age_years", 21),
    ("parent", "max_age_years", 65), ("parent", "weight_min_kg", 40),
    ("parent", "sex_restriction", "restricted"), ("parent", "as_in_leaflet", True),
    ("parent", "max_duration_days", 1), ("parent", "ingredient_names", "syntheticingredient+another"),
    ("parent", "strength_raw", "250 mg"), ("parent", "form_group", "CAPSULE"),
    ("link", "reviewed_by", " "), ("link", "source", ""), ("link", "needs_review", True),
    ("link", "catalog_identity_sha256", "0" * 64), ("link", "validated_catalog_sha256", "bad"),
    ("drug", "needs_review", True), ("drug", "possible_duplicate", True),
    ("drug", "unavailable", True), ("drug", "release_assumed", True), ("drug", "release_risk", True),
    ("drug", "dispensing_status", "RX"), ("drug", "route", "TOPICAL"),
    ("drug", "strength_display", "250 mg"), ("drug", "active_ingredient_key", "otheringredient"),
])
def test_parent_link_and_current_catalog_guards(approved, target, field, value):
    # Pending ORM changes must never be flushed by a read-only authorization path.
    setattr(getattr(approved, target), field, value)
    dirty_before = set(approved.db.dirty)
    assert _recommend(approved) == []
    assert set(approved.db.dirty) == dirty_before


def test_price_update_does_not_change_clinical_identity(approved):
    approved.drug.price_egp = 99
    assert [drug.id for drug in _recommend(approved)] == [901]


def test_missing_otc_tables_do_not_fall_back_to_ingredient_lookup():
    engine = _engine()
    Drug.__table__.create(engine)
    with Session(engine) as db:
        db.add(_drug())
        db.commit()
        assert approved_products(
            db, ["syntheticingredient"], adult_confirmed=True,
            symptom_id="synthetic_symptom", context=(_context(),),
        ) == []
    engine.dispose()


@pytest.mark.parametrize("target,field,value", [
    ("parent", "min_age_years", -1), ("parent", "max_age_years", 17),
    ("parent", "weight_min_kg", 0), ("parent", "max_duration_days", 0),
    ("parent", "reviewed_by", " "), ("parent", "verification_status", "INVALID"),
    ("link", "reviewed_by", " "), ("link", "match_class", "WEAK"),
    ("link", "verification_status", "PRELIMINARY"), ("link", "product_id", 999999),
])
def test_sql_constraints_reject_invalid_review_and_identity(approved, target, field, value):
    setattr(getattr(approved, target), field, value)
    with pytest.raises(IntegrityError):
        approved.db.flush()
    approved.db.rollback()


def _write_csv(path: Path, fields: set[str], rows: list[dict]):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=sorted(fields))
        writer.writeheader()
        writer.writerows(rows)


def _publication_fixture(tmp_path):
    database = tmp_path / "catalog.db"
    engine = _engine(f"sqlite:///{database.as_posix()}")
    Base.metadata.create_all(engine)
    OtcLink.__table__.drop(engine)
    OtcProduct.__table__.drop(engine)
    with Session(engine) as db:
        db.add(_drug())
        db.add(SafetyFlag(
            flag_type="NTI", match_ingredient_key="syntheticingredient", severity="CAUTION",
            message_ar="Synthetic test only", message_en="Synthetic test only", source="synthetic fixture",
            verification_status="PHARMACIST_REVIEWED", reviewed_at=STAMP,
        ))
        db.commit()
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE unrelated_extra (key TEXT PRIMARY KEY, payload BLOB)")
        connection.exec_driver_sql("INSERT INTO unrelated_extra VALUES ('preserve', x'0001ff')")
        connection.exec_driver_sql("CREATE VIEW extra_view AS SELECT key FROM unrelated_extra")
    engine.dispose()
    product = dict.fromkeys(PRODUCT_COLUMNS, "")
    product.update({
        "otc_id": "synthetic-otc", "trade_name": "Synthetic product", "ingredient_names": "syntheticingredient",
        "form_group": "TABLET", "release_hint": "IMMEDIATE_OR_UNSPECIFIED", "strength_raw": "500 mg",
        "adult_ok": "true", "pediatric_only": "false", "min_age_years": "18", "as_in_leaflet": "false",
        "needs_review": "false", "source": "synthetic source", "verification_status": "PHARMACIST_REVIEWED",
        "reviewed_by": "synthetic reviewer", "reviewed_at": STAMP.isoformat(),
    })
    link = dict.fromkeys(LINK_COLUMNS, "")
    link.update({
        "otc_id": "synthetic-otc", "product_id": "synthetic-product", "otc_trade_name": "Synthetic product",
        "db_name": "Synthetic product 500 tablet", "db_ingredient_key": "syntheticingredient",
        "db_strength": "500 mg", "db_form": "TABLET", "otc_form_group": "TABLET", "match_class": "STRONG",
        "strength_relation": "EQUAL", "form_relation": "OK", "in_core": "true", "needs_review": "false",
        "source": "synthetic link source", "verification_status": "PHARMACIST_REVIEWED",
        "reviewed_by": "synthetic reviewer", "reviewed_at": STAMP.isoformat(),
    })
    products, links = tmp_path / "products.csv", tmp_path / "links.csv"
    _write_csv(products, PRODUCT_COLUMNS, [product])
    _write_csv(links, LINK_COLUMNS, [link])
    return SimpleNamespace(database=database, products=products, links=links, product=product, link=link)


def _state(path: Path, *, otc=False):
    with closing(sqlite3.connect(path)) as db:
        schema = db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
        schema = [row for row in schema if otc or row[2] not in {"otc_products", "otc_links"}]
        data = {}
        for kind, name, _, _ in schema:
            if kind == "table":
                quoted = '"' + name.replace('"', '""') + '"'
                data[name] = db.execute("SELECT * FROM " + quoted).fetchall()
        return schema, data


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_atomic_apply_preserves_catalog_safety_and_extra_schema_and_is_idempotent(tmp_path):
    fixture = _publication_fixture(tmp_path)
    original = _state(fixture.database)
    first = publish_otc(fixture.products, fixture.links, fixture.database)
    assert first["published"] and first["loaded_products"] == first["loaded_links"] == 1
    assert first["integrity_check"] == ["ok"] and first["foreign_key_check"] == []
    assert Path(first["backup"]).is_file()
    assert _state(fixture.database) == original == _state(Path(first["backup"]))
    all_rows = _state(fixture.database, otc=True)
    second = publish_otc(fixture.products, fixture.links, fixture.database)
    assert second["loaded_products"] == second["loaded_links"] == 1
    assert _state(fixture.database, otc=True) == all_rows


def test_apply_revokes_only_otc_rows_that_lost_review(tmp_path):
    fixture = _publication_fixture(tmp_path)
    publish_otc(fixture.products, fixture.links, fixture.database)
    original = _state(fixture.database)
    fixture.product["verification_status"] = "PRELIMINARY"
    fixture.product["reviewed_by"] = fixture.product["reviewed_at"] = ""
    _write_csv(fixture.products, PRODUCT_COLUMNS, [fixture.product])
    result = publish_otc(fixture.products, fixture.links, fixture.database)
    assert result["loaded_products"] == result["loaded_links"] == 0
    assert result["removed_stale_otc_products"] == result["removed_stale_otc_links"] == 1
    assert _state(fixture.database) == original


def test_invalid_source_and_active_journal_leave_live_file_unchanged(tmp_path):
    fixture = _publication_fixture(tmp_path)
    original = _sha(fixture.database)
    journal = Path(str(fixture.database) + "-wal")
    journal.write_bytes(b"active journal sentinel")
    with pytest.raises(RuntimeError, match="journal"):
        publish_otc(fixture.products, fixture.links, fixture.database)
    journal.unlink()
    assert _sha(fixture.database) == original
    fixture.products.write_text("invalid_header\ninvalid_value\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        publish_otc(fixture.products, fixture.links, fixture.database)
    assert _sha(fixture.database) == original


def test_incompatible_existing_otc_schema_is_not_rebuilt(tmp_path):
    fixture = _publication_fixture(tmp_path)
    publish_otc(fixture.products, fixture.links, fixture.database)
    with closing(sqlite3.connect(fixture.database)) as db:
        db.execute("ALTER TABLE otc_products ADD COLUMN incompatible_extra TEXT")
        db.commit()
    original = _sha(fixture.database)
    with pytest.raises(RuntimeError, match="explicit migration"):
        publish_otc(fixture.products, fixture.links, fixture.database)
    assert _sha(fixture.database) == original


def _reviewed(**values):
    return {
        "clinical_status": "PHARMACIST_REVIEWED",
        "review": {"reviewed_by": "synthetic reviewer", "reviewed_at": STAMP.isoformat()},
        **values,
    }


def _knowledge_documents():
    binding = asdict(_context())
    binding.pop("ingredient_key")
    binding.pop("reviewed_by")
    binding.pop("reviewed_at")
    binding = _reviewed(**binding)
    return {
        "question_bank": {
            "clinical_status": "REVIEWED", "adult_question_id": "q_adult",
            "questions": [
                _reviewed(id="q_adult", text_ar="Synthetic adult confirmation?", gate=True, handoff_if=["no"]),
                _reviewed(id="q_referral", text_ar="Synthetic referral indication?", handoff_if=["yes"]),
                _reviewed(id="q_exclusion", text_ar="Synthetic exclusion?"),
            ],
        },
        "red_flags": {
            "clinical_status": "REVIEWED",
            "red_flags": [_reviewed(id="rf_test", text_ar="Synthetic immediate danger?",
                                    symptom_ids=["synthetic_symptom"])],
        },
        "rules": {
            "clinical_status": "REVIEWED",
            "rules": [_reviewed(
                ingredient="syntheticingredient", requires=["q_exclusion"],
                exclude_if=[{"fact": "q_exclusion", "value": "yes"}],
                reason_ar="Synthetic exclusion reason", product_contexts=[binding],
            )],
            "screening_rules": [_reviewed(
                id="screen_test", fact="q_referral", symptom_ids=["synthetic_symptom"],
                handoff_if=["yes"], action="HANDOFF", priority="URGENT", reason_ar="Synthetic urgent referral",
            )],
            "symptoms": [_reviewed(
                id="synthetic_symptom", name_ar="Synthetic symptom", synonyms_ar=["synthetic symptom"],
                candidates=["syntheticingredient"], required_question_ids=["q_adult", "q_referral", "q_exclusion"],
            )],
        },
    }


def _knowledge(tmp_path, documents=None, *, preview=False):
    documents = documents or _knowledge_documents()
    for name, document in documents.items():
        (tmp_path / f"{name}.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
    whitelist = tmp_path / "otc.csv"
    whitelist.write_text("active_ingredient_key\n", encoding="utf-8")
    return load_kb(tmp_path, whitelist, allow_unreviewed=preview)


def _answers(**overrides):
    return {"rf_test": "no", "q_adult": "yes", "q_referral": "no", "q_exclusion": "no", **overrides}


def test_reviewed_product_context_loads_without_ingredient_whitelist(tmp_path):
    kb = _knowledge(tmp_path)
    assert kb.adult_question_id == "q_adult" and kb.available
    assert next_step(kb, "synthetic_symptom", {}).question.id == "rf_test"
    assert next_step(kb, "synthetic_symptom", {"rf_test": "no"}).question.id == "q_adult"
    step = next_step(kb, "synthetic_symptom", _answers())
    assert step.kind == "RESULT" and step.adult_confirmed
    assert step.eligible == ["syntheticingredient"] and len(step.product_contexts) == 1


def test_reviewed_screening_only_symptom_never_returns_medicine_candidates(tmp_path):
    docs = _knowledge_documents()
    docs["rules"]["rules"] = []
    docs["rules"]["symptoms"][0]["candidates"] = []
    kb = _knowledge(tmp_path, docs)
    assert kb.available and not kb.rules
    assert next_step(kb, "synthetic_symptom", {}).question.id == "rf_test"
    step = next_step(kb, "synthetic_symptom", _answers())
    assert step.kind == "HANDOFF" and step.reason == "NO_ELIGIBLE_OPTION"
    assert not step.eligible and not step.product_contexts


@pytest.mark.parametrize("answer", ["no", "unknown"])
def test_fsm_rejects_nonadult_or_unknown_age_and_prioritizes_emergency(tmp_path, answer):
    kb = _knowledge(tmp_path)
    step = next_step(kb, "synthetic_symptom", _answers(q_adult=answer))
    assert step.kind == "HANDOFF" and step.reason == "ADULT_AGE_NOT_CONFIRMED"
    assert next_step(kb, "synthetic_symptom", _answers(q_adult=answer, rf_test="yes")).kind == "EMERGENCY"


@pytest.mark.parametrize("answer", ["yes", "unknown"])
def test_urgent_or_unknown_screening_refers_without_becoming_emergency(tmp_path, answer):
    kb = _knowledge(tmp_path)
    step = next_step(kb, "synthetic_symptom", _answers(q_referral=answer))
    assert step.kind == "HANDOFF" and step.priority == "URGENT"
    assert step.handoff_message == "Synthetic urgent referral"


@pytest.mark.parametrize("document", ["question_bank", "red_flags", "rules"])
def test_draft_parent_document_overrides_named_review_and_blocks_product_result(tmp_path, document):
    docs = _knowledge_documents()
    docs[document]["clinical_status"] = "DRAFT"
    assert not _knowledge(tmp_path, docs).available
    preview = _knowledge(tmp_path, docs, preview=True)
    step = next_step(preview, "synthetic_symptom", _answers())
    assert step.kind != "RESULT" and not step.product_contexts


def test_draft_binding_or_missing_adult_gate_cannot_authorize_product(tmp_path):
    docs = _knowledge_documents()
    docs["rules"]["rules"][0]["product_contexts"][0]["clinical_status"] = "DRAFT"
    assert not _knowledge(tmp_path, docs).available
    docs = _knowledge_documents()
    docs["question_bank"]["questions"] = docs["question_bank"]["questions"][1:]
    docs["rules"]["symptoms"][0]["required_question_ids"].remove("q_adult")
    kb = _knowledge(tmp_path, docs)
    step = next_step(kb, "synthetic_symptom", _answers())
    assert step.kind == "HANDOFF" and step.reason == "ADULT_GATE_MISSING"


def _http_client(approved, kb):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: approved.db
    app.state.matcher = Matcher.from_session(approved.db)
    app.state.triage_kb = kb
    app.state.retriever = None
    return TestClient(app, raise_server_exceptions=False)


def test_reviewed_adult_product_binding_is_reachable_through_chat_http(approved, tmp_path):
    kb = _knowledge(tmp_path)
    client = _http_client(approved, kb)
    try:
        response = client.post("/api/v1/chat", json={
            "message": "synthetic symptom", "state": {"symptom_id": "synthetic_symptom", "answers": _answers()},
        })
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert not data["refused"] and data["drug_ids"] == [901]
        assert approved.drug.name_en in data["answer"]
    finally:
        client.close()


@pytest.mark.parametrize("answer", ["no", "unknown"])
def test_chat_http_never_returns_product_for_nonadult_or_unknown_age(approved, tmp_path, answer):
    client = _http_client(approved, _knowledge(tmp_path))
    try:
        response = client.post("/api/v1/chat", json={
            "message": "synthetic symptom",
            "state": {"symptom_id": "synthetic_symptom", "answers": _answers(q_adult=answer)},
        })
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["refused"] and not data["drug_ids"]
        assert data["refusal_reason"] == "ADULT_AGE_NOT_CONFIRMED"
    finally:
        client.close()


def test_adult_gate_applies_even_when_its_declared_symptom_scope_differs(tmp_path):
    docs = _knowledge_documents()
    docs["question_bank"]["questions"][0]["symptom_ids"] = ["another_symptom"]
    docs["rules"]["symptoms"][0]["required_question_ids"].remove("q_adult")
    kb = _knowledge(tmp_path, docs)
    answers = _answers()
    answers.pop("q_adult")
    step = next_step(kb, "synthetic_symptom", answers)
    assert step.kind == "QUESTION" and step.question.id == "q_adult"
    for answer in ("no", "unknown"):
        step = next_step(kb, "synthetic_symptom", {**answers, "q_adult": answer})
        assert step.kind == "HANDOFF" and step.reason == "ADULT_AGE_NOT_CONFIRMED"


def test_explicit_missing_red_flag_or_screening_reference_blocks_symptom_loading(tmp_path):
    for reference_field in ("red_flag_ids", "screening_rule_ids"):
        docs = _knowledge_documents()
        docs["rules"]["symptoms"][0][reference_field] = ["missing-required-reference"]
        assert not _knowledge(tmp_path, docs).available


def test_malformed_question_and_string_handoff_do_not_crash_or_enable_path(tmp_path):
    docs = _knowledge_documents()
    docs["question_bank"]["questions"][0] = ["unexpected", "nonmapping", "question"]
    assert not _knowledge(tmp_path, docs).available
    docs = _knowledge_documents()
    docs["question_bank"]["questions"][0]["handoff_if"] = "no"
    assert not _knowledge(tmp_path, docs).available


def test_nontext_reviewer_values_cannot_create_pharmacist_approval(tmp_path):
    for reviewer in (True, [], ["synthetic reviewer"]):
        docs = _knowledge_documents()
        docs["question_bank"]["questions"][0]["review"]["reviewed_by"] = reviewer
        assert not _knowledge(tmp_path, docs).available


def test_urgent_positive_screening_takes_priority_independent_of_yaml_order(tmp_path):
    for urgent_first in (False, True):
        docs = _knowledge_documents()
        docs["question_bank"]["questions"].append(_reviewed(
            id="q_routine", text_ar="Synthetic routine referral?", handoff_if=["yes"],
        ))
        urgent = docs["rules"]["screening_rules"][0]
        routine = _reviewed(
            id="screen_routine", fact="q_routine", symptom_ids=["synthetic_symptom"],
            handoff_if=["yes"], action="HANDOFF", priority="ROUTINE", reason_ar="Synthetic routine referral",
        )
        docs["rules"]["screening_rules"] = [urgent, routine] if urgent_first else [routine, urgent]
        docs["rules"]["symptoms"][0]["required_question_ids"].append("q_routine")
        kb = _knowledge(tmp_path, docs)
        step = next_step(kb, "synthetic_symptom", _answers(q_referral="yes", q_routine="yes"))
        assert step.kind == "HANDOFF" and step.priority == "URGENT"
        assert step.handoff_message == "Synthetic urgent referral"
