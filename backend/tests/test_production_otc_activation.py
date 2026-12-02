"""Exact reviewed production activation regressions, using synthetic catalogs."""

import copy
import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Session

from app.chat.triage.otc_identity import identity_digest
from app.chat.triage.otc_scope import approved_otc_scope
from app.database import Base, make_write_engine
from scripts import test_otc_product_gate as product_gate_tests
from scripts.activate_reviewed_otc import activate, apply_corrections, publish_staged_database
from scripts.normalize_db import _materialize_clean_display_fields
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


@pytest.fixture()
def materialized_correction(correction):
    path, manifest = correction
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        raw = dict(db.execute("SELECT * FROM drugs_normalized").fetchone())
        materialized = _materialize_clean_display_fields([raw])[0]
        with db:
            db.execute(
                "UPDATE drugs_normalized SET form_variant=?,strength_denominator=? WHERE id=991",
                (materialized["form_variant"], materialized["strength_denominator"]),
            )
    return path, manifest, {991: raw}


def test_exact_source_backed_display_migration_preserves_cells_and_is_repeatable(materialized_correction):
    path, manifest, source_rows = materialized_correction
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        before = dict(db.execute("SELECT * FROM drugs_normalized").fetchone())
        assert identity_digest(before) != manifest["catalog_corrections"][0]["catalog_identity_before"]
        with pytest.raises(ValueError, match="Catalog identity changed"):
            apply_corrections(db, manifest)
        with db:
            assert apply_corrections(db, manifest, source_rows=source_rows) == {"applied": 1, "already_applied": 0}
            assert apply_corrections(db, manifest, source_rows=source_rows) == {"applied": 0, "already_applied": 1}
        after = dict(db.execute("SELECT * FROM drugs_normalized").fetchone())
        assert after == {**before, "release_assumed": 0}
        # Publication must fingerprint this actual row, retaining strict runtime
        # detection of changes to either synthesized or source-provided fields.
        assert identity_digest(after) != manifest["catalog_corrections"][0]["catalog_identity_after"]
        assert identity_digest(after) != identity_digest({**after, "form_variant": None})


@pytest.mark.parametrize("field,value", [
    ("form_variant", "SOFTGEL"), ("form_variant", "كبسولة عادية"),
    ("strength_denominator", "5ml"), ("name_en", "Different presentation"),
    ("strength_display", "1000 mg"), ("strength_key", "1000mg"),
])
def test_display_migration_never_hides_current_identity_drift(materialized_correction, field, value):
    path, manifest, source_rows = materialized_correction
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute('UPDATE drugs_normalized SET "' + field + '"=? WHERE id=991', (value,))
        with pytest.raises(ValueError, match="Catalog identity changed"):
            apply_corrections(db, manifest, source_rows=source_rows)
        assert db.execute("SELECT release_assumed FROM drugs_normalized").fetchone()[0] == 1


@pytest.mark.parametrize("mutation", ["missing", "source_identity", "before_fingerprint", "after_fingerprint"])
def test_display_migration_requires_both_exact_source_review_hashes(materialized_correction, mutation):
    path, manifest, source_rows = materialized_correction
    manifest = copy.deepcopy(manifest)
    source_rows = copy.deepcopy(source_rows)
    if mutation == "missing":
        source_rows.clear()
    elif mutation == "source_identity":
        source_rows[991]["form_variant"] = "SOFTGEL"
    else:
        suffix = "before" if mutation == "before_fingerprint" else "after"
        manifest["catalog_corrections"][0]["catalog_identity_" + suffix] = "0" * 64
    with closing(sqlite3.connect(path)) as db:
        with pytest.raises(ValueError, match="Catalog source does not match"):
            apply_corrections(db, manifest, source_rows=source_rows)
        assert db.execute("SELECT release_assumed FROM drugs_normalized").fetchone()[0] == 1


def test_display_migration_cannot_change_other_missing_identity_fields(materialized_correction):
    path, original, source_rows = materialized_correction
    manifest = copy.deepcopy(original)
    source_rows = copy.deepcopy(source_rows)
    source_rows[991]["dispensing_status"] = None
    item = manifest["catalog_corrections"][0]
    item["catalog_identity_before"] = identity_digest(source_rows[991])
    item["catalog_identity_after"] = identity_digest({**source_rows[991], "release_assumed": 0})
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("UPDATE drugs_normalized SET dispensing_status='UNKNOWN' WHERE id=991")
        with pytest.raises(ValueError, match="additional reviewed identity fields"):
            apply_corrections(db, manifest, source_rows=source_rows)
        assert db.execute("SELECT release_assumed FROM drugs_normalized").fetchone()[0] == 1


def test_display_migration_with_form_correction_retains_original_display(materialized_correction):
    path, original, source_rows = materialized_correction
    manifest = copy.deepcopy(original)
    item = manifest["catalog_corrections"][0]
    item["changes"]["dosage_form"] = {"before": "TABLET", "after": "SACHET"}
    item["catalog_identity_after"] = identity_digest(
        {**source_rows[991], "release_assumed": 0, "dosage_form": "SACHET"},
    )
    with closing(sqlite3.connect(path)) as db:
        display_before = db.execute("SELECT form_variant,strength_denominator FROM drugs_normalized").fetchone()
        with db:
            assert apply_corrections(db, manifest, source_rows=source_rows) == {"applied": 1, "already_applied": 0}
            assert apply_corrections(db, manifest, source_rows=source_rows) == {"applied": 0, "already_applied": 1}
        display_after = db.execute("SELECT form_variant,strength_denominator FROM drugs_normalized").fetchone()
        assert tuple(display_after) == display_before
        assert db.execute("SELECT dosage_form FROM drugs_normalized").fetchone()[0] == "SACHET"


@pytest.mark.parametrize("mutation", ["contents", "new_optional_source"])
def test_activation_aborts_when_catalog_sources_change(correction, tmp_path, monkeypatch, mutation):
    path, manifest = correction
    catalog_dir = tmp_path / "data/processed"
    safety = tmp_path / "data/safety"
    catalog_dir.mkdir(parents=True)
    safety.mkdir()
    (tmp_path / "data/triage").mkdir()
    source = catalog_dir / "dawai_core.csv"
    source.write_text("synthetic original source", encoding="utf-8")
    manifest_path = safety / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    for name in ("otc_products.csv", "otc_db_matches.csv", "otc_ingredients.csv"):
        (safety / name).write_text("synthetic input", encoding="utf-8")
    original = path.read_bytes()

    def changed_source(_products, _links, stage):
        backup = stage.with_suffix(".backup.db")
        backup.write_bytes(b"synthetic publication backup")
        changed = source if mutation == "contents" else catalog_dir / "dawai_excluded.csv"
        changed.write_text("changed during publication", encoding="utf-8")
        return {"backup": str(backup)}

    monkeypatch.setattr("scripts.activate_reviewed_otc.ROOT", tmp_path)
    monkeypatch.setattr("scripts.activate_reviewed_otc.SAFETY", safety)
    monkeypatch.setattr("scripts.activate_reviewed_otc.import_format_a", lambda _: SimpleNamespace(drugs=[]))
    monkeypatch.setattr("scripts.activate_reviewed_otc.publish_otc", changed_source)
    monkeypatch.setattr("scripts.activate_reviewed_otc.verify_runtime", lambda _: [])
    with pytest.raises(RuntimeError, match="(inputs|source files) changed during activation"):
        activate(path, apply=True, manifest_path=manifest_path)
    assert path.read_bytes() == original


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
