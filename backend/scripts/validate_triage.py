"""Validate draft triage references and prove that no live recommendation is enabled.

This is a structural/release check, not a pharmacist or diagnostic approval.
"""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from app.chat.triage.kb import load_kb
from app.rag.policy import DOSE_PATTERNS

ROOT = Path(__file__).resolve().parents[2]


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(base: Path, safety: Path) -> dict:
    """Validate the staged adult-only screening data without activating it."""
    errors: list[str] = []
    docs = {name: yaml.safe_load((base / f"{name}.yaml").read_text(encoding="utf-8"))
            for name in ("question_bank", "red_flags", "rules")}
    questions = docs["question_bank"]["questions"]
    flags = docs["red_flags"]["red_flags"]
    symptoms = docs["rules"]["symptoms"]
    screening = docs["rules"]["screening_rules"]
    evidence = json.loads((base / "nhs_source_evidence.json").read_text(encoding="utf-8"))
    sources = {s["id"]: s for s in evidence["sources"]}
    qids, sids = {q["id"] for q in questions}, {s["id"] for s in symptoms}
    groups = {"questions": questions, "red_flags": flags, "symptoms": symptoms, "screening_rules": screening}
    approved_metadata = docs["question_bank"].get("clinical_status") == "PHARMACIST_REVIEWED"
    item_ids: set[str] = set()
    for kind, entries in groups.items():
        for item in entries:
            label = f"{kind}:{item['id']}"
            if item["id"] in item_ids:
                errors.append(label + ": duplicate id")
            item_ids.add(item["id"])
            review = item.get("review") or {}
            if approved_metadata:
                if item.get("clinical_status") != "PHARMACIST_REVIEWED":
                    errors.append(label + ": approved document contains an unreviewed item")
                if not all(str(review.get(k) or "").strip() for k in ("reviewed_by", "reviewed_at")):
                    errors.append(label + ": approved item is missing reviewer metadata")
            elif item.get("clinical_status") != "DRAFT" or any(review.get(k) for k in ("reviewed_by", "reviewed_at")):
                errors.append(label + ": unexpected review publication")
            if not item.get("sources"):
                errors.append(label + ": missing source")
            for source in item.get("sources") or []:
                url = urlsplit(source.get("url", ""))
                original = sources.get(source.get("source_id"))
                if (url.scheme != "https" or url.hostname not in {"www.nhs.uk", "nhs.uk"}
                        or not original or source["url"] != original["url"]
                        or not source.get("section") or not source.get("accessed_at")):
                    errors.append(label + ": invalid or untraceable NHS reference")
            if set(item.get("symptom_ids") or []) - sids - {"*"}:
                errors.append(label + ": unknown symptom reference")
            patient_text = " ".join(str(item.get(k) or "") for k in ("text_ar", "name_ar", "reason_ar"))
            if any(p.search(patient_text) for p in DOSE_PATTERNS):
                errors.append(label + ": dose-like patient text")
            if re.search(r"(?<!\d)(?:999|111)(?!\d)", patient_text):
                errors.append(label + ": UK telephone number in patient text")
    for symptom in symptoms:
        if set(symptom.get("required_question_ids") or []) - qids:
            errors.append(symptom["id"] + ": unknown required question")
        if symptom.get("candidates"):
            errors.append(symptom["id"] + ": live ingredient candidates are not approved")
    for rule in screening:
        if rule.get("fact") not in qids or rule.get("action") != "HANDOFF":
            errors.append(rule["id"] + ": invalid screening action or question")
        if rule.get("priority") not in {"URGENT", "PROMPT", "ROUTINE", "POLICY"}:
            errors.append(rule["id"] + ": unknown referral priority")
        if rule.get("priority") == "POLICY" and not next(
            (q.get("gate") for q in questions if q["id"] == rule.get("fact")), False,
        ):
            errors.append(rule["id"] + ": policy priority used for a clinical referral")
    adult = next((q for q in questions if q["id"] == "q_adult"), {})
    if not adult.get("gate") or adult.get("handoff_if") != ["no"] or adult.get("unknown_action") != "HANDOFF":
        errors.append("Adult yes/no/unknown gate is not fail-closed")
    if docs["rules"].get("rules"):
        errors.append("Unapproved ingredient recommendation rules are present")
    whitelist = safety / "otc_ingredients.csv"
    before = _sha(whitelist)
    live = load_kb(base, whitelist)
    preview = load_kb(base, whitelist, allow_unreviewed=True)
    if not live.available or live.rules or not preview.available:
        errors.append("Reviewed screening paths did not load in fail-closed mode")
    if any(symptom.candidates for symptom in live.symptoms.values()):
        errors.append("Screening-only triage unexpectedly enabled a medicine candidate")
    with (safety / "triage_review_pack.csv").open(encoding="utf-8-sig", newline="") as stream:
        review_rows = list(csv.DictReader(stream))
    if len(review_rows) != sum(len(g) for g in groups.values()):
        errors.append("Review pack does not cover every staged item")
    return {
        "passed": not errors, "errors": errors,
        "counts": {name: len(items) for name, items in groups.items()},
        "sources": len(sources), "review_pack_rows": len(review_rows),
        "default_runtime_available": live.available, "preview_runtime_available": preview.available,
        "live_candidates": sum(len(symptom.candidates) for symptom in live.symptoms.values()),
        "product_recommendations_enabled": any(symptom.candidates for symptom in live.symptoms.values()),
        "whitelist_unchanged": before == _sha(whitelist),
        "clinical_approval": approved_metadata, "runtime_status": (
            "PRODUCTION_READY_SAFE_HANDOFF_ONLY" if approved_metadata else "DRAFT"
        ), "limitations": [
            "Product-level OTC bindings and candidate rules remain empty; symptom recommendations stay disabled.",
            "The saved-context API contract still requires a separate backend/frontend change.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--triage", type=Path, default=ROOT / "data" / "triage")
    parser.add_argument("--safety", type=Path, default=ROOT / "data" / "safety")
    args = parser.parse_args()
    result = validate(args.triage, args.safety)
    (args.safety / "triage_validation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
