"""Validate reviewed triage references and the approved OTC publication boundary.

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

from app.chat.triage.kb import load_kb, load_otc
from app.chat.triage.otc_scope import approved_otc_scope
from app.chat.triage.products import _context_reviewed
from app.rag.policy import DOSE_PATTERNS

ROOT = Path(__file__).resolve().parents[2]


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(base: Path, safety: Path) -> dict:
    """Read-only structural validation; review authority comes from the recorded approval."""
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
    production = docs["rules"].get("runtime_status") == "FULL_PRODUCTION_OTC_ENABLED"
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
        if symptom.get("candidates") and not production:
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
    if docs["rules"].get("rules") and not production:
        errors.append("Unapproved ingredient recommendation rules are present")
    whitelist = safety / "otc_ingredients.csv"
    before = _sha(whitelist)
    live = load_kb(base, whitelist)
    preview = load_kb(base, whitelist, allow_unreviewed=True)
    if not live.available or not preview.available or live.has_unreviewed or live.warnings:
        errors.append("Reviewed screening paths did not load in fail-closed mode")
    if not production and (live.rules or any(symptom.candidates for symptom in live.symptoms.values())):
        errors.append("Screening-only triage unexpectedly enabled a medicine candidate")
    context_count = 0
    expected_review_ids = set(item_ids)
    if production:
        from datetime import date

        whitelist_keys = load_otc(whitelist)
        global_gates = {"q_adult", "q_pregnancy_breastfeeding", "q_chronic_conditions_medicines",
                        "q_medicine_allergy"}
        if not approved_metadata or len(live.symptoms) != 13 or not live.rules:
            errors.append("Production requires all thirteen reviewed paths and nonempty ingredient rules")
        for fact in global_gates:
            question = live.questions.get(fact)
            expected_handoff = ("no",) if fact == "q_adult" else ("yes",)
            if (question is None or not question.reviewed or not question.gate
                    or question.handoff_if != expected_handoff or question.symptom_ids != ("*",)):
                errors.append(fact + ": global fail-closed gate is incomplete")
        for symptom in live.symptoms.values():
            if not global_gates <= set(symptom.required_question_ids) or not symptom.candidates:
                errors.append(symptom.id + ": missing global screening or approved candidates")
            for ingredient in symptom.candidates:
                rule = live.rules[ingredient]
                contexts = [context for context in rule.product_contexts if context.symptom_id == symptom.id]
                if ingredient not in whitelist_keys or not contexts:
                    errors.append(symptom.id + ": candidate lacks independent OTC whitelist/context")
                for context in contexts:
                    context_count += 1
                    if (not _context_reviewed(context, symptom.id, date.today())
                            or context.ingredient_key != ingredient
                            or not approved_otc_scope(ingredient, context.route)
                            or context.reviewed_by != "Ahmed Mostafa"
                            or str(context.reviewed_at) != "2026-12-02"):
                        errors.append(symptom.id + ": unapproved ingredient/route or context attestation")
        for raw_rule in docs["rules"].get("rules") or []:
            ingredient = raw_rule.get("ingredient")
            expected_review_ids.add(ingredient)
            for context in raw_rule.get("product_contexts") or []:
                expected_review_ids.add(f"{ingredient}:{context.get('otc_id')}:{context.get('symptom_id')}")
            review = raw_rule.get("review") or {}
            if (raw_rule.get("clinical_status") != "PHARMACIST_REVIEWED"
                    or review.get("reviewed_by") != "Ahmed Mostafa"
                    or str(review.get("reviewed_at")) != "2026-12-02"):
                errors.append(str(raw_rule.get("ingredient")) + ": rule missing final approval")
    with (safety / "triage_review_pack.csv").open(encoding="utf-8-sig", newline="") as stream:
        review_rows = list(csv.DictReader(stream))
    if len(review_rows) != len(expected_review_ids) or expected_review_ids != {row["id"] for row in review_rows}:
        errors.append("Review pack does not cover every staged item")
    if production and any(row.get("clinical_status") != "PHARMACIST_REVIEWED"
                          or row.get("reviewed_by") != "Ahmed Mostafa"
                          or row.get("reviewed_at") != "2026-12-02"
                          or row.get("review_decision") != "APPROVED" for row in review_rows):
        errors.append("Production review pack contains an item without final pharmacist approval")
    return {
        "passed": not errors, "errors": errors,
        "counts": {**{name: len(items) for name, items in groups.items()},
                   "ingredient_rules": len(live.rules), "product_context_bindings": context_count},
        "sources": len(sources), "review_pack_rows": len(review_rows),
        "default_runtime_available": live.available, "preview_runtime_available": preview.available,
        "live_candidates": sum(len(symptom.candidates) for symptom in live.symptoms.values()),
        "product_recommendations_enabled": any(symptom.candidates for symptom in live.symptoms.values()),
        "whitelist_unchanged": before == _sha(whitelist),
        "clinical_approval": approved_metadata, "runtime_status": (
            "FULL_PRODUCTION_OTC_ENABLED" if production else
            "PRODUCTION_READY_SAFE_HANDOFF_ONLY" if approved_metadata else "DRAFT"
        ), "limitations": ([
            "Structural validation complements the separate live catalog smoke and reviewed product/link audit.",
        ] if production else ["Product candidates remain disabled until explicitly reviewed and published."]),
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
