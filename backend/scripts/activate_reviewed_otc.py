"""Reproduce the reviewed production OTC activation on an offline catalog.

From backend, use the root environment::
  ..\\.venv\\Scripts\\python.exe -B -m scripts.activate_reviewed_otc --apply

The default stages and validates without replacing the input database. Exact
reviewed parser corrections are fingerprint guarded; runtime safety gates are
unchanged. An atomic apply preserves a recoverable original catalog backup.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import tempfile
import time
import uuid
from collections.abc import Mapping
from contextlib import closing
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from app.chat.triage.fsm import next_step
from app.chat.triage.kb import load_kb
from app.chat.triage.otc_identity import identity_digest
from app.chat.triage.otc_scope import approved_otc_scope
from app.chat.triage.products import approved_products
from app.database import make_runtime_engine
from scripts.importers.dawai_csv import import_format_a
from scripts.normalize_db import _materialize_clean_display_fields
from scripts.otc_import_validation import file_sha256
from scripts.otc_publication import _guard_journals, publish_otc

ROOT = Path(__file__).resolve().parents[2]
SAFETY = ROOT / "data/safety"
MANIFEST = SAFETY / "otc_production_activation_20261202.json"
CORRECTION_FIELDS = frozenset({
    "release_type", "release_assumed", "dosage_form", "strength_display", "strength_key", "equivalence_key",
})


def _reviewed(entry: dict) -> bool:
    try:
        stamp = date.fromisoformat(entry.get("reviewed_at", ""))
    except (ValueError, TypeError):
        return False
    return (entry.get("clinical_status") == "PHARMACIST_REVIEWED"
            and entry.get("reviewed_by") == "Ahmed Mostafa"
            and entry.get("reviewed_at") == "2026-12-02" and stamp <= date.today())


def _materialized_review_identities(item: dict, source_rows: Mapping[int, dict]) -> tuple[str, str]:
    """Bridge only proven source absences to the builder's exact display representation.

    The source must retain both pharmacist-reviewed fingerprints. Only the two
    presentation fields may differ after materialization; every other identity
    field stays exact. Runtime fingerprints remain strict and are generated from
    the actual materialized rows by publish_otc, without changing the review.
    """
    raw = source_rows.get(item["drug_id"])
    changes = item["changes"]
    if (raw is None or raw["product_id"] != item["product_id"]
            or identity_digest(raw) != item["catalog_identity_before"]
            or any(raw[key] != value["before"] for key, value in changes.items())):
        raise ValueError("Catalog source does not match the exact pharmacist-reviewed before identity")
    after = {**raw, **{key: value["after"] for key, value in changes.items()}}
    if identity_digest(after) != item["catalog_identity_after"]:
        raise ValueError("Catalog source does not match the exact pharmacist-reviewed after identity")
    materialized = _materialize_clean_display_fields([raw])[0]
    restored = {**materialized, **{key: raw[key] for key in ("form_variant", "strength_denominator")}}
    if identity_digest(restored) != item["catalog_identity_before"]:
        raise ValueError("Catalog display migration changed additional reviewed identity fields")
    # Apply only the approved clinical corrections. In particular, a reviewed
    # dosage-form correction must not rewrite an already filled display cell.
    materialized_after = {**materialized, **{key: value["after"] for key, value in changes.items()}}
    return identity_digest(materialized), identity_digest(materialized_after)


def apply_corrections(
    connection: sqlite3.Connection, manifest: dict, *, source_rows: Mapping[int, dict] | None = None,
) -> dict:
    """Require exact reviewed identities or a proven, source-backed display migration."""
    if not _reviewed(manifest) or manifest.get("runtime_status") != "FULL_PRODUCTION_OTC_ENABLED":
        raise ValueError("Production manifest lacks the supplied final clinical approval")
    corrections = manifest.get("catalog_corrections")
    if not isinstance(corrections, list) or not corrections:
        raise ValueError("Reviewed catalog corrections are missing")
    seen = set()
    applied = unchanged = 0
    connection.row_factory = sqlite3.Row
    for item in corrections:
        identifier = item.get("drug_id")
        if identifier in seen or not _reviewed(item) or not item.get("source"):
            raise ValueError("Duplicate or unreviewed correction")
        seen.add(identifier)
        changes = item.get("changes", {})
        if not changes or set(changes) - CORRECTION_FIELDS:
            raise ValueError("Correction attempts to alter unapproved catalog fields")
        row = connection.execute("SELECT * FROM drugs_normalized WHERE id=?", (identifier,)).fetchone()
        if row is None or row["product_id"] != item.get("product_id"):
            raise ValueError("Reviewed catalog product is missing or changed")
        current = dict(row)
        if (current["needs_review"] or current["release_risk"] or current["possible_duplicate"]
                or current["unavailable"] or current["equivalence_status"] != "OK"
                or not current["in_core"] or current["product_type"] != "MEDICINE"
                or current["dispensing_status"] not in {"UNKNOWN", "OTC", None, ""}
                or not approved_otc_scope(current["active_ingredient_key"], current["route"])):
            raise ValueError("Reviewed correction cannot override catalog quality, prescription or route exclusions")
        fingerprint = identity_digest(current)
        before_identity = item.get("catalog_identity_before")
        after_identity = item.get("catalog_identity_after")
        if fingerprint not in {before_identity, after_identity} and source_rows is not None:
            before_identity, after_identity = _materialized_review_identities(item, source_rows)
        after_matches = all(current[key] == value["after"] for key, value in changes.items())
        if fingerprint == after_identity and after_matches:
            unchanged += 1
            continue
        if (fingerprint != before_identity
                or any(current[key] != value["before"] for key, value in changes.items())):
            raise ValueError("Catalog identity changed since pharmacist review; a new review is required")
        proposed = {**current, **{key: value["after"] for key, value in changes.items()}}
        if (proposed["release_type"] != "IMMEDIATE" or proposed["release_assumed"] != 0
                or identity_digest(proposed) != after_identity):
            raise ValueError("Correction does not match the exact reviewed immediate-release identity")
        columns = sorted(changes)
        connection.execute(
            "UPDATE drugs_normalized SET " + ",".join('"' + key + '"=?' for key in columns) + " WHERE id=?",
            [*[changes[key]["after"] for key in columns], identifier],
        )
        applied += 1
    return {"applied": applied, "already_applied": unchanged}


def verify_runtime(database: Path) -> list[dict]:
    kb = load_kb(ROOT / "data/triage", SAFETY / "otc_ingredients.csv")
    if kb.warnings or len(kb.symptoms) != 13 or len(kb.rules) != 12:
        raise ValueError("Reviewed production triage failed to load cleanly")
    engine = make_runtime_engine("sqlite:///" + database.as_posix())
    results = []
    try:
        with Session(engine) as session:
            for sid in kb.symptoms:
                answers = dict.fromkeys(kb.known_fact_ids(), "no")
                answers.update(q_adult="yes", q_abdomen_gas="yes", q_eye_allergy_pattern="yes")
                if sid == "productive_cough":
                    answers["q_cough_phlegm"] = "yes"
                step = next_step(kb, sid, answers)
                drugs = approved_products(
                    session, step.eligible, adult_confirmed=step.adult_confirmed,
                    symptom_id=sid, context=step.product_contexts,
                )
                if step.kind != "RESULT" or not drugs:
                    raise ValueError(f"No reviewed live OTC product for safe symptom path: {sid}")
                results.append({"symptom_id": sid, "product_ids": [d.id for d in drugs],
                                "ingredients": sorted({d.active_ingredient_key for d in drugs})})
    finally:
        engine.dispose()
    return results


def publish_staged_database(stage: Path, database: Path) -> str:
    """Publish atomically, using SQLite's write transaction for Windows open readers."""
    try:
        os.replace(stage, database)
        return "atomic_file_replace"
    except PermissionError:
        # A Windows read-only API handle may prevent replacing the file while
        # still permitting SQLite's normal exclusive write transaction. The
        # backup API commits the complete destination transaction atomically;
        # it does not expose a partially copied catalog to concurrent readers.
        deadline = time.monotonic() + 10

        def bounded(_status, _remaining, _total):
            if time.monotonic() > deadline:
                raise TimeoutError("SQLite publication lock timed out; original backup retained")

        with closing(sqlite3.connect(stage.as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(database, timeout=5)) as destination:
                source.backup(destination, pages=1000, progress=bounded, sleep=0.05)
        stage.unlink(missing_ok=True)
        return "atomic_sqlite_backup_transaction"


def activate(database: Path, *, apply: bool = False, manifest_path: Path = MANIFEST) -> dict:
    database = database.resolve(strict=True)
    _guard_journals(database)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    before = file_sha256(database)
    sources = [manifest_path, SAFETY / "otc_products.csv", SAFETY / "otc_db_matches.csv",
               SAFETY / "otc_ingredients.csv", *(ROOT / "data/triage").glob("*.yaml")]
    catalog_dir = ROOT / "data/processed"
    catalog_sources = [catalog_dir / name for name in ("dawai_core.csv", "dawai_excluded.csv")
                       if (catalog_dir / name).is_file()]
    sources.extend(catalog_sources)
    source_hashes = {str(p.relative_to(ROOT)): file_sha256(p) for p in sources}
    source_rows = None
    if (catalog_dir / "dawai_core.csv").is_file():
        source_rows = {row["id"]: row for row in import_format_a(catalog_dir).drugs}
    descriptor, name = tempfile.mkstemp(prefix=".otc-production-", suffix=".db", dir=database.parent)
    os.close(descriptor)
    stage = Path(name)
    staged_backup = None
    published = False
    try:
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as original:
            with closing(sqlite3.connect(stage)) as copy:
                original.backup(copy)
                with copy:
                    corrections = apply_corrections(copy, manifest, source_rows=source_rows)
        publication = publish_otc(SAFETY / "otc_products.csv", SAFETY / "otc_db_matches.csv", stage)
        staged_backup = Path(publication["backup"])
        runtime = verify_runtime(stage)
        with closing(sqlite3.connect(stage.as_uri() + "?mode=ro", uri=True)) as connection:
            integrity = [r[0] for r in connection.execute("PRAGMA integrity_check")]
            foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
            row_count = connection.execute("SELECT count(*) FROM drugs_normalized").fetchone()[0]
        if integrity != ["ok"] or foreign_keys:
            raise ValueError("Staged production database failed integrity checks")
        if source_hashes != {str(p.relative_to(ROOT)): file_sha256(p) for p in sources}:
            raise RuntimeError("Reviewed production inputs changed during activation")
        if catalog_sources != [catalog_dir / name for name in ("dawai_core.csv", "dawai_excluded.csv")
                               if (catalog_dir / name).is_file()]:
            raise RuntimeError("Catalog source files changed during activation")
        _guard_journals(database)
        if before != file_sha256(database):
            raise RuntimeError("Production catalog changed concurrently; publication aborted")
        backup = None
        publication_method = None
        if apply:
            backup = database.with_name(f"{database.stem}.before-production-otc-20261202-{uuid.uuid4().hex[:8]}.db")
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as original:
                with closing(sqlite3.connect(backup)) as destination:
                    original.backup(destination)
            if before != file_sha256(database):
                raise RuntimeError("Production catalog changed during backup; publication aborted")
            publication_method = publish_staged_database(stage, database)
            published = True
        return {
            "passed": True, "mode": "atomic_offline_apply" if apply else "validated_staging_only",
            "runtime_status": "FULL_PRODUCTION_OTC_ENABLED", "clinical_status": "PHARMACIST_REVIEWED",
            "reviewed_by": manifest["reviewed_by"], "reviewed_at": manifest["reviewed_at"],
            "database": str(database), "database_sha256_before": before,
            "publication_method": publication_method,
            "database_sha256_after": file_sha256(database), "backup": str(backup) if backup else None,
            "source_sha256": source_hashes, "catalog_corrections": corrections,
            "catalog_rows": row_count, "loaded_products": publication["loaded_products"],
            "loaded_links": publication["loaded_links"],
            "selected_source_products": manifest["selected_source_products"],
            "selected_product_links": manifest["selected_product_links"], "live_symptom_paths": runtime,
            "integrity_check": integrity, "foreign_key_check": foreign_keys,
            "excluded_examples": manifest["excluded_examples"],
            "runtime_gates_weakened": False,
        }
    finally:
        if staged_backup is not None:
            staged_backup.unlink(missing_ok=True)
        if not published:
            stage.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "data/dawai.db")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--report", type=Path, default=SAFETY / "otc_production_apply_20261202.json")
    args = parser.parse_args()
    report = activate(args.database, apply=args.apply)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "passed", "runtime_status", "catalog_corrections", "loaded_products", "loaded_links",
    )}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
