"""Exact reviewed production activation regressions, using synthetic catalogs."""

import copy
import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest
from sqlalchemy.orm import Session

from app.chat.triage.otc_identity import identity_digest
from app.chat.triage.otc_scope import approved_otc_scope
from app.database import Base, make_write_engine
from scripts import test_otc_product_gate as product_gate_tests
from scripts.activate_reviewed_otc import apply_corrections, publish_staged_database
from tests.conftest import make_drug


@pytest.fixture()
def reviewed_product():
    yield from product_gate_tests.approved.__wrapped__()


@pytest.fixture()
def correction(tmp_path):
    database = tmp_path / "synthetic.db"
    engine = make_write_engine("sqlite:///" + database.as_posix())
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(make_drug(
            991, "Synthetic reviewed tablet", product_id="synthetic-activation",
            active_ingredient_key="paracetamol", active_ingredients=["paracetamol"],
            release_assumed=True, release_risk=False, possible_duplicate=False, needs_review=False,
            dispensing_status="OTC",
        ))
        db.commit()
    engine.dispose()
    with closing(sqlite3.connect(database)) as db:
        db.row_factory = sqlite3.Row
        before = dict(db.execute("SELECT * FROM drugs_normalized").fetchone())
    review = {"clinical_status": "PHARMACIST_REVIEWED", "reviewed_by": "Ahmed Mostafa",
              "reviewed_at": "2026-12-02"}
    item = {
        **review, "drug_id": 991, "product_id": "synthetic-activation", "source": "synthetic test only",
        "catalog_identity_before": identity_digest(before),
        "catalog_identity_after": identity_digest({**before, "release_assumed": 0}),
        "changes": {"release_assumed": {"before": 1, "after": 0}},
    }
    return database, {**review, "runtime_status": "FULL_PRODUCTION_OTC_ENABLED", "catalog_corrections": [item]}


def test_exact_reviewed_correction_is_repeatable(correction):
    path, manifest = correction
    with closing(sqlite3.connect(path)) as db:
        with db:
            assert apply_corrections(db, manifest) == {"applied": 1, "already_applied": 0}
            assert apply_corrections(db, manifest) == {"applied": 0, "already_applied": 1}


@pytest.mark.parametrize("field,value", [
    ("active_ingredient_key", "amoxicillin"), ("release_type", "EXTENDED"),
    ("route", "INJECTION"), ("dispensing_status", "RX"), ("needs_review", 1),
    ("possible_duplicate", 1), ("release_risk", 1), ("unavailable", 1),
])
def test_catalog_drift_or_quality_change_aborts(correction, field, value):
    path, manifest = correction
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute('UPDATE drugs_normalized SET "' + field + '"=? WHERE id=991', (value,))
        with pytest.raises(ValueError):
            apply_corrections(db, manifest)
        assert db.execute("SELECT release_assumed FROM drugs_normalized").fetchone()[0] == 1


@pytest.mark.parametrize("mutation", ["draft", "fingerprint", "missing_review", "quality_override"])
def test_missing_or_altered_attestation_is_rejected(correction, mutation):
    path, original = correction
    manifest = copy.deepcopy(original)
    item = manifest["catalog_corrections"][0]
    if mutation == "draft":
        item["clinical_status"] = "DRAFT"
    elif mutation == "fingerprint":
        item["catalog_identity_after"] = "0" * 64
    elif mutation == "missing_review":
        item["reviewed_by"] = ""
    else:
        item["changes"]["needs_review"] = {"before": 1, "after": 0}
    with closing(sqlite3.connect(path)) as db:
        with pytest.raises(ValueError):
            apply_corrections(db, manifest)
        assert db.execute("SELECT release_assumed FROM drugs_normalized").fetchone()[0] == 1


@pytest.mark.parametrize("ingredient,route", [
    ("amoxicillin", "ORAL"), ("azithromycin", "ORAL"), ("cefixime", "ORAL"),
    ("metformin", "ORAL"), ("prednisolone", "ORAL"), ("diclofenacsodium", "ORAL"),
    ("diclofenacsodium", "INJECTION"), ("xylometazoline", "ORAL"),
])
def test_reviewed_exact_link_cannot_authorize_rx_or_wrong_route(reviewed_product, ingredient, route):
    from app.chat.triage.products import approved_products

    reviewed_product.drug.active_ingredient_key = ingredient
    reviewed_product.drug.active_ingredients = [ingredient]
    reviewed_product.drug.route = route
    reviewed_product.parent.ingredient_names = ingredient
    context = replace(reviewed_product.context, ingredient_key=ingredient, route=route)
    reviewed_product.link.catalog_identity_sha256 = identity_digest(reviewed_product.drug)
    assert approved_products(
        reviewed_product.db, [ingredient], adult_confirmed=True, symptom_id="synthetic_symptom",
        context=(context,),
    ) == []


def test_topical_diclofenac_never_grants_systemic_scope():
    assert approved_otc_scope("diclofenacsodium", "TOPICAL")
    assert not approved_otc_scope("diclofenacsodium", "ORAL")


def test_fingerprint_and_release_checks_remain_required(reviewed_product):
    reviewed_product.link.catalog_identity_sha256 = "0" * 64
    assert product_gate_tests._recommend(reviewed_product) == []
    reviewed_product.link.catalog_identity_sha256 = identity_digest(reviewed_product.drug)
    binding = replace(reviewed_product.context, release_type="EXTENDED")
    assert product_gate_tests._recommend(reviewed_product, context=(binding,)) == []
    assert product_gate_tests._recommend(reviewed_product, context=()) == []


def test_windows_fallback_commits_complete_sqlite_copy(tmp_path, monkeypatch):
    stage, live = tmp_path / "stage.db", tmp_path / "live.db"
    for path, value in [(stage, "reviewed"), (live, "original")]:
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE evidence(value TEXT)")
            db.execute("INSERT INTO evidence VALUES (?)", (value,))
            db.commit()

    def locked_replace(*_args):
        raise PermissionError("Synthetic Windows open reader")

    monkeypatch.setattr("scripts.activate_reviewed_otc.os.replace", locked_replace)
    assert publish_staged_database(stage, live) == "atomic_sqlite_backup_transaction"
    with closing(sqlite3.connect(live)) as db:
        assert db.execute("SELECT value FROM evidence").fetchone()[0] == "reviewed"
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert not stage.exists()
