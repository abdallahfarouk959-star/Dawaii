"""Audit real OTC readiness read-only; never create clinical review or approval.

Run from the repository root with its virtual environment:
  .venv/Scripts/python.exe -B backend/scripts/audit_otc_readiness.py
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import inspect, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.chat.triage.kb import load_kb  # noqa: E402
from app.chat.triage.otc_identity import identity_digest, ingredient_identity, strength_identity  # noqa: E402
from app.chat.triage.products import (  # noqa: E402
    _adult_metadata,
    _catalog_matches,
    _context_reviewed,
    _reviewed,
    approved_products,
)
from app.database import make_runtime_engine  # noqa: E402
from app.models import Drug, OtcLink, OtcProduct  # noqa: E402

DEFAULT_JSON = ROOT / "data/safety/otc_activation_readiness_20261202.json"
DEFAULT_CSV = ROOT / "data/safety/otc_activation_review_20261202.csv"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(database: Path, triage: Path, whitelist: Path) -> dict:
    """Use the current runtime gates without inventing a candidate binding."""
    database = database.resolve(strict=True)
    before = sha256(database)
    kb = load_kb(triage, whitelist)
    contexts = defaultdict(list)
    for rule in kb.rules.values():
        for context in rule.product_contexts:
            contexts[context.otc_id].append(context)
    engine = make_runtime_engine("sqlite:///" + database.as_posix())
    rows = []
    today = date.today()
    counts = {"source_products": 0, "source_links": 0, "adult_metadata_passed": 0,
              "catalog_identity_probe_passed": 0, "runtime_eligible_products": 0}
    try:
        with Session(engine) as db:
            tables = set(inspect(db.connection()).get_table_names())
            if not {"otc_products", "otc_links"} <= tables:
                raise ValueError("OTC tables are absent; no recommendation can be activated")
            counts["source_products"] = db.query(OtcProduct).count()
            counts["source_links"] = db.query(OtcLink).count()
            linked = db.execute(
                select(OtcProduct, OtcLink, Drug)
                .join(OtcLink, OtcLink.otc_id == OtcProduct.otc_id)
                .join(Drug, Drug.id == OtcLink.product_id)
            ).all()
            for product, link, drug in linked:
                reasons = []
                if not _reviewed(product, today):
                    reasons.append("SOURCE_PRODUCT_NOT_REVIEWED_OR_PENDING")
                if not _reviewed(link, today):
                    reasons.append("LINK_NOT_REVIEWED_OR_PENDING")
                if link.match_class != "STRONG":
                    reasons.append("LINK_NOT_STRONG")
                # A probe copies catalog identity only. It is not a reviewed
                # clinical context and supplies no invented clinical duration.
                probe = SimpleNamespace(
                    ingredient_key=drug.active_ingredient_key, dosage_form=drug.dosage_form,
                    route=drug.route, release_type=drug.release_type,
                    max_duration_days=product.max_duration_days,
                )
                adult = _adult_metadata(product, probe)
                catalog = _catalog_matches(product, link, drug, probe)
                counts["adult_metadata_passed"] += adult
                counts["catalog_identity_probe_passed"] += adult and catalog
                if not adult:
                    reasons.append("ADULT_SOURCE_METADATA_INCOMPLETE_OR_RESTRICTED")
                for flag in ("needs_review", "possible_duplicate", "unavailable", "release_assumed", "release_risk"):
                    if getattr(drug, flag):
                        reasons.append("CATALOG_" + flag.upper())
                if not drug.in_core or drug.product_type != "MEDICINE":
                    reasons.append("CATALOG_NOT_CORE_MEDICINE")
                if drug.equivalence_status != "OK":
                    reasons.append("CATALOG_EQUIVALENCE_" + str(drug.equivalence_status))
                if drug.release_type not in {"IMMEDIATE", "EXTENDED"}:
                    reasons.append("CATALOG_RELEASE_UNRESOLVED")
                if drug.dispensing_status not in {None, "", "UNKNOWN", "OTC"}:
                    reasons.append("CATALOG_DISPENSING_CONFLICT")
                if ingredient_identity(product.ingredient_names or "") != ingredient_identity(
                    drug.active_ingredient_key or ""
                ):
                    reasons.append("INGREDIENT_IDENTITY_MISMATCH")
                if (strength_identity(product.strength_raw or "") is None
                        or strength_identity(product.strength_raw or "") != strength_identity(
                            drug.strength_display or "")):
                    reasons.append("STRENGTH_IDENTITY_MISMATCH")
                if product.form_group != drug.dosage_form:
                    reasons.append("FORM_IDENTITY_MISMATCH")
                if link.catalog_identity_sha256 != identity_digest(drug):
                    reasons.append("CATALOG_FINGERPRINT_CHANGED")
                if not catalog:
                    reasons.append("CURRENT_CATALOG_GATE_FAILED")
                bindings = contexts.get(product.otc_id, [])
                valid = [context for context in bindings
                         if _context_reviewed(context, context.symptom_id, today)]
                if not bindings:
                    reasons.append("MISSING_REVIEWED_SYMPTOM_PRODUCT_CONTEXT")
                elif not valid:
                    reasons.append("CLINICAL_CONTEXT_INCOMPLETE_OR_NOT_REVIEWED")
                eligible = False
                for context in valid:
                    allowed = approved_products(
                        db, [drug.active_ingredient_key], adult_confirmed=True,
                        symptom_id=context.symptom_id, context=tuple(valid), limit=max(len(linked), 1),
                    )
                    eligible |= drug.id in {item.id for item in allowed}
                if valid and not eligible:
                    reasons.append("RUNTIME_PRODUCT_GATE_FAILED")
                counts["runtime_eligible_products"] += eligible
                rows.append({
                    "otc_id": product.otc_id, "product_id": drug.id, "product_name": drug.name_en,
                    "ingredient_key": drug.active_ingredient_key, "dosage_form": drug.dosage_form,
                    "route": drug.route, "release_type": drug.release_type,
                    "adult_metadata_passed": adult, "catalog_identity_probe_passed": catalog,
                    "reviewed_contexts_present": len(valid), "runtime_eligible": eligible,
                    "blocking_reasons": list(dict.fromkeys(reasons)),
                })
    finally:
        engine.dispose()
    after = sha256(database)
    if before != after:
        raise RuntimeError("Database changed during this read-only audit")
    return {
        "purpose": "Technical readiness audit only; creates no clinical review or approval",
        "database": str(database), "database_sha256_before": before,
        "database_sha256_after": after, "database_unchanged": True,
        "runtime_read_only": True, "counts": counts,
        "kb": {"symptoms": len(kb.symptoms), "candidate_rules": len(kb.rules),
               "product_contexts": sum(map(len, contexts.values())), "warnings": kb.warnings},
        "blocking_reason_counts": dict(Counter(reason for row in rows for reason in row["blocking_reasons"])),
        "missing_contexts": [{"symptom_id": symptom.id, "name_ar": symptom.name_ar,
                              "candidate_count": len(symptom.candidates),
                              "required_work": ["Reviewed symptom-to-product eligibility and exclusions",
                                                "Verified product form, route and release identity",
                                                "Source-grounded duration and actual clinical attestation"]}
                             for symptom in kb.symptoms.values() if not symptom.candidates],
        "rows": rows,
        "decision": ("Existing runtime gates remain authoritative. OTC source listing or a strong link "
                     "does not establish patient suitability. No review metadata or catalog values were changed."),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "data/dawai.db")
    parser.add_argument("--triage", type=Path, default=ROOT / "data/triage")
    parser.add_argument("--whitelist", type=Path, default=ROOT / "data/safety/otc_ingredients.csv")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    args = parser.parse_args()
    targets = [args.json.resolve(), args.csv.resolve()]
    if len(set(targets)) != 2 or args.database.resolve() in targets:
        parser.error("Audit reports must be distinct from each other and from the database")
    if any(path.suffix not in {".json", ".csv"} or ROOT not in path.parents for path in targets):
        parser.error("Audit reports must remain inside this repository with JSON/CSV extensions")
    report = audit(args.database, args.triage, args.whitelist)
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stream = io.StringIO(newline="")
    fields = ["otc_id", "product_id", "product_name", "ingredient_key", "dosage_form", "route", "release_type",
              "adult_metadata_passed", "catalog_identity_probe_passed", "reviewed_contexts_present",
              "runtime_eligible", "blocking_reasons"]
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows({**row, "blocking_reasons": " | ".join(row["blocking_reasons"])} for row in report["rows"])
    args.csv.write_text(stream.getvalue(), encoding="utf-8-sig", newline="")
    print(json.dumps({"counts": report["counts"], "database_unchanged": True,
                      "json": str(args.json), "csv": str(args.csv)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
