"""Create unreviewed knowledge-card drafts from a supplied Python data literal.

The input is parsed as an allowlisted AST data format, never executed. Every supplied
claim, including withheld claims, is retained in the pharmacist's review CSV. This
script performs editorial policy filtering; it does not establish clinical accuracy.
Run with the repository-root virtual environment from ``backend``::

    python -m scripts.generate_knowledge_cards --source path/to/supplied-text.txt
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from app.rag.cards import parse_card
from app.rag.policy import lint_text

REPO_ROOT = Path(__file__).resolve().parents[2]
SECTIONS = (
    ("uses", "What it is used for"),
    ("side_effects", "Common side effects"),
    ("ask_first", "Who should ask a pharmacist first"),
    ("general_instructions", "General instructions"),
)
GROUP_COUNTS = {"CARDS_A": 23, "CARDS_B": 35}
KEY_PATTERN = re.compile(r"[a-z][a-z0-9_]*\Z")
DIGITS = re.compile(r"[0-9\u0660-\u0669\u06f0-\u06f9]")
UNITS = re.compile(r"(?<!\w)(?:mg|mcg|ml|iu|مجم|ملجم|مل|جرام)(?!\w)", re.I)
DIACRITICS = re.compile(r"[\u064b-\u065f\u0670]")
CONTENT_HOLDS = (
    ("pregnancy_or_breastfeeding", r"(?:حامل|(?<!\w)(?:الحمل|للحمل|حمل|والرضاعة|الرضاعة|رضاعة)(?!\w)|بترضع)"),
    ("children_or_adolescent_scope", r"(?:اطفال|الاطفال|طفل|مراهق|الرضع)"),
    (
        "dose_or_excess_amount",
        r"(?:جرع|بالكمية|الكمية|باقل كمية|لا تزود|الزيادة بتسبب|الزيادة بتتخزن|الاستخدام الكتير)",
    ),
    (
        "treatment_duration_or_age_threshold",
        r"(?:ثلاث ايام|خلال يومين|يوم او يومين|فوق خمسة وخمسين|اكتر من ثلاث|ايام قليلة|"
        r"بعد المدة|للمدة المكتوبة|كمل المدة|ماتستخدمهاش اكتر|بيخلي الامعاء تتعود)",
    ),
    (
        "interaction_or_concomitant_medicine",
        r"(?:تداخل|مميعات دم|لو بتاخد|لو بتاخدي|ماتاخدوش مع|ماتخلطوش|ادوية معينة|"
        r"من مصادر تانية|بيتجمع من كل المصادر|مكمل فيتامينات بعيد|ماتدخنش)",
    ),
    (
        "administration_schedule_or_regular_dosing",
        r"(?:قبل النوم|بانتظام|قبل السفر|في اقرب وقت|بعد الاستخدام بوقت قصير|"
        r"الاسبرين اليومي|بيتخطى لو|في نفس اليوم)",
    ),
)


def _literal(node: ast.AST, variables: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name) and node.id in variables:
        return variables[node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        return [_literal(item, variables) for item in node.elts]
    if isinstance(node, ast.Dict):
        pairs = [(_literal(k, variables), _literal(v, variables))
                 for k, v in zip(node.keys, node.values, strict=True)]
        if any(not isinstance(key, str) for key, _ in pairs):
            raise ValueError("Dictionary keys must be strings.")
        if len({key for key, _ in pairs}) != len(pairs):
            raise ValueError("Duplicate dictionary keys are forbidden.")
        return dict(pairs)
    raise ValueError(f"Unsupported source-data syntax: {type(node).__name__}.")


def read_supplied_cards(source: Path) -> dict[str, tuple[str, list[list[str]]]]:
    variables: dict[str, Any] = {}
    for node in ast.parse(source.read_text(encoding="utf-8-sig")).body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)):
            raise ValueError("Only simple string/list/tuple/dict assignments are accepted.")
        name = node.targets[0].id
        if name in variables:
            raise ValueError(f"Repeated assignment: {name}.")
        variables[name] = _literal(node.value, variables)

    cards: dict[str, tuple[str, list[list[str]]]] = {}
    for group, expected in GROUP_COUNTS.items():
        items = variables.get(group)
        if not isinstance(items, dict) or len(items) != expected:
            raise ValueError(f"{group} must contain exactly {expected} supplied cards.")
        for key, row in items.items():
            if not KEY_PATTERN.fullmatch(key) or key in cards:
                raise ValueError(f"Invalid or repeated ingredient key: {key}.")
            if not (isinstance(row, list) and len(row) == 5
                    and isinstance(row[0], str) and isinstance(row[1], str)
                    and all(isinstance(value, list) for value in row[2:])
                    and all(isinstance(text, str) and text.strip()
                            for value in row[2:] for text in value)):
                raise ValueError(f"Malformed supplied card: {key}.")
            cards[key] = (row[0], [[row[1]], *row[2:]])
    return cards


def hold_reasons(text: str) -> list[str]:
    reasons: list[str] = []
    if DIGITS.search(text):
        reasons.append("numeric_character")
    if UNITS.search(text):
        reasons.append("measurement_unit")
    normalized = DIACRITICS.sub("", text).translate(str.maketrans("أإآى", "اااي"))
    reasons.extend(reason for reason, pattern in CONTENT_HOLDS if re.search(pattern, normalized))
    if not reasons and lint_text(text):
        reasons.append("existing_rag_dose_policy")
    return reasons


def generate(source: Path, cards_dir: Path, review_pack: Path, manifest_path: Path) -> dict:
    cards = read_supplied_cards(source)
    source_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    cards_dir.mkdir(parents=True, exist_ok=True)
    review_pack.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    filenames: list[str] = []
    chunk_count = 0
    # Validate all supplied data before writing any card or review artifact.
    rendered: list[tuple[Path, str]] = []
    for key, (name_ar, paragraphs) in cards.items():
        meta = {
            "active_ingredient_key": key,
            "display_name_ar": name_ar,
            "language": "ar",
            "status": "DRAFT",
            "sources": [{
                "name": "User-supplied ingredient draft; not clinically verified",
                "url": "",
                "retrieved_at": "",
            }],
            "reviewed_by": "",
            "reviewed_at": "",
        }
        parts = ["---", yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).rstrip(), "---"]
        for (section, heading), texts in zip(SECTIONS, paragraphs, strict=True):
            parts.extend(["", f"## {heading}"])
            for index, text in enumerate(texts, start=1):
                reasons = hold_reasons(text)
                retained = not reasons
                if retained:
                    parts.append(f"- {text}")
                rows.append({
                    "item_id": f"{key}:{section}:{index}",
                    "active_ingredient_key": key,
                    "display_name_ar": name_ar,
                    "section": section,
                    "original_text": text,
                    "proposed_text": text if retained else "",
                    "decision": "RETAINED_IN_DRAFT" if retained else "WITHHELD_FROM_CARD",
                    "policy_reasons": ";".join(reasons),
                    "source_name": "User-supplied ingredient draft; not clinically verified",
                    "source_sha256": source_sha256,
                    "verification_status": "DRAFT",
                    "needs_review": "True",
                    "reviewed_by": "",
                    "reviewed_at": "",
                    "reviewer_decision": "",
                    "reviewer_corrected_text": "",
                    "reviewer_source_url": "",
                    "reviewer_notes": "",
                })
        body = "\n".join(parts[3:])
        if hold_reasons(body):
            raise ValueError(f"Generated body failed editorial policy for {key}.")
        path = cards_dir / f"{key}.md"
        filenames.append(path.name)
        rendered.append((path, "\n".join(parts).rstrip() + "\n"))

    for path, content in rendered:
        if path.exists() and path.read_text(encoding="utf-8-sig") != content:
            raise FileExistsError(f"Refusing to overwrite a different card: {path}.")

    review_buffer = io.StringIO(newline="")
    review_writer = csv.DictWriter(review_buffer, fieldnames=list(rows[0]))
    review_writer.writeheader()
    review_writer.writerows(rows)
    review_text = review_buffer.getvalue()
    if review_pack.exists():
        with review_pack.open(encoding="utf-8-sig", newline="") as handle:
            existing_review = handle.read()
        if existing_review != review_text:
            raise FileExistsError(f"Refusing to overwrite an edited pharmacist review pack: {review_pack}.")

    for path, content in rendered:
        path.write_text(content, encoding="utf-8", newline="\n")
        chunks, errors, skipped = parse_card(path, allow_unreviewed=True)
        if errors or skipped:
            raise ValueError(f"Draft structural/content validation failed for {path}: {errors}")
        chunk_count += len(chunks)
        default_chunks, default_errors, default_skipped = parse_card(path)
        if default_chunks or default_errors or not default_skipped:
            raise ValueError(f"Unreviewed card was not safely excluded: {path}.")

    with review_pack.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(review_text)
    result = {
        "status": "DRAFT",
        "source_sha256": source_sha256,
        "group_counts": GROUP_COUNTS,
        "card_count": len(cards),
        "files": sorted(filenames),
        "review_items": len(rows),
        "retained_items": sum(row["decision"] == "RETAINED_IN_DRAFT" for row in rows),
        "withheld_items": sum(row["decision"] == "WITHHELD_FROM_CARD" for row in rows),
        "withheld_reason_counts": dict(Counter(
            reason for row in rows for reason in row["policy_reasons"].split(";") if reason
        )),
        "development_preview_chunks": chunk_count,
        "runtime_chunks": 0,
        "clinically_verified": False,
        "review_pack": str(review_pack.resolve().relative_to(REPO_ROOT)),
        "clinical_note": "All source statements require qualified review; policy filtering is not medical validation.",
    }
    manifest_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--cards-dir", type=Path, default=REPO_ROOT / "data/knowledge_cards")
    parser.add_argument("--review-pack", type=Path,
                        default=REPO_ROOT / "data/safety/knowledge_cards_review_pack.csv")
    parser.add_argument("--manifest", type=Path,
                        default=REPO_ROOT / "data/safety/knowledge_cards_generation.json")
    args = parser.parse_args(argv)
    result = generate(args.source, args.cards_dir, args.review_pack, args.manifest)
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
