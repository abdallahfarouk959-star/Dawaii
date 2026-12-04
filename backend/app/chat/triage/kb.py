"""Triage knowledge base loader.

Only REVIEWED entries are loaded (review.reviewed_by + review.reviewed_at). Candidates must
be in the EDA OTC whitelist and have a reviewed rule. Anything invalid is dropped and
reported in kb.warnings. With allow_unreviewed=True (development only) unreviewed entries
load too, and kb.has_unreviewed is set. See docs/SAFETY.md."""

import csv
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from ...engines.text_norm import normalize
from .products import ReviewedProductContext

_COLLOQUIAL_SYMPTOMS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("headache", re.compile(
        r"(?<!\w)(?:مصدع(?:ه)?|(?:دماغي|راسي)\s+(?:بتوجعني|وجعاني)|headache|migraine)(?!\w)"
    )),
    ("reflux", re.compile(
        r"(?<!\w)(?:معدتي\s+(?:بتحرقني|بتوجعني)|حرقان\s+(?:معده|صدر)|حموضه|ارتجاع|heartburn|acid\s+reflux)(?!\w)"
    )),
    ("fever", re.compile(
        r"(?<!\w)(?:سخونه|سخن(?:ه)?|حرارتي\s+(?:عاليه|مرتفعه)|عندي\s+حراره|fever|high\s+temperature)(?!\w)"
    )),
    ("productive_cough", re.compile(
        r"(?<!\w)(?:كحه\s+(?:ببلغم|بلغم)|بلغم|wet\s+cough|chesty\s+cough)(?!\w)"
    )),
    ("dry_cough", re.compile(
        r"(?<!\w)(?:كحه\s+(?:ناشفه|جافه)|بكح|عندي\s+كحه|dry\s+cough)(?!\w)"
    )),
    ("nasal_congestion", re.compile(
        r"(?<!\w)(?:عندي\s+برد|دور\s+برد|برد\s+ورشح|زكام|رشح|مناخيري\s+(?:مقفوله|مسدوده)|"
        r"احتقان\s+انف|stuffy\s+nose|nasal\s+congestion|common\s+cold)(?!\w)"
    )),
    ("allergic_rhinitis", re.compile(
        r"(?<!\w)(?:بعطس|عطس\s+كتير|حساسيه\s+انف|حساسيه\s+جيوب|hay\s+fever|allergic\s+rhinitis)(?!\w)"
    )),
    ("abdominal_pain", re.compile(
        r"(?<!\w)(?:بطني\s+(?:بتوجعني|وجعاني)|تقلصات\s+بطن|الم\s+بطن|stomach\s+ache|abdominal\s+pain)(?!\w)"
    )),
    ("diarrhoea", re.compile(
        r"(?<!\w)(?:اسهال|بطني\s+(?:سايبه|ماشيه)|diarrh(?:oe|e)a)(?!\w)"
    )),
    ("constipation", re.compile(
        r"(?<!\w)(?:امساك|بطني\s+ممسكه|constipation)(?!\w)"
    )),
    ("muscle_pain", re.compile(
        r"(?<!\w)(?:عضلاتي\s+(?:بتوجعني|وجعاني)|ضهري\s+(?:بيوجعني|واجعني)|شد\s+عضلي|muscle\s+pain)(?!\w)"
    )),
    ("joint_pain", re.compile(
        r"(?<!\w)(?:مفاصلي\s+(?:بتوجعني|وجعاني)|ركبتي\s+(?:بتوجعني|وجعاني)|joint\s+pain)(?!\w)"
    )),
)


def _symptom_match_text(text: str) -> str:
    """Fold articles and the optional linking preposition, without adding symptoms."""
    return " ".join(token for token in normalize(text).split() if token != "في")


@dataclass(frozen=True)
class Question:
    id: str
    text_ar: str
    gate: bool = False
    handoff_if: tuple[str, ...] = ()
    symptom_ids: tuple[str, ...] = ("*",)
    reviewed: bool = True


@dataclass(frozen=True)
class RedFlag:
    id: str
    text_ar: str
    symptom_ids: tuple[str, ...]
    reviewed: bool = True


@dataclass(frozen=True)
class Rule:
    ingredient: str
    requires: tuple[str, ...]
    exclude_if: tuple[tuple[str, str], ...]
    reason_ar: str
    product_contexts: tuple[ReviewedProductContext, ...] = ()
    reviewed: bool = True


@dataclass(frozen=True)
class Symptom:
    id: str
    name_ar: str
    synonyms: tuple[str, ...]
    candidates: tuple[str, ...]
    required_question_ids: tuple[str, ...] = ()
    reviewed: bool = True


@dataclass(frozen=True)
class ScreeningRule:
    id: str
    fact: str
    symptom_ids: tuple[str, ...]
    handoff_if: tuple[str, ...]
    reason_ar: str
    priority: str
    reviewed: bool = True


@dataclass
class TriageKB:
    questions: dict[str, Question] = field(default_factory=dict)
    red_flags: list[RedFlag] = field(default_factory=list)
    symptoms: dict[str, Symptom] = field(default_factory=dict)
    rules: dict[str, Rule] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    has_unreviewed: bool = False
    adult_question_id: str | None = None
    screening_rules: list[ScreeningRule] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return bool(self.symptoms)

    def known_fact_ids(self) -> set[str]:
        return set(self.questions) | {rf.id for rf in self.red_flags}

    def find_symptom(self, text: str) -> Symptom | None:
        t = f" {normalize(text, strip_definite_article=False)} "
        for sym in self.symptoms.values():
            for syn in sym.synonyms:
                if f" {syn} " in t or syn in t:
                    return sym
        linked = f" {_symptom_match_text(text)} "
        for sym in self.symptoms.values():
            for syn in sym.synonyms:
                folded = _symptom_match_text(syn)
                if folded and f" {folded} " in linked:
                    return sym
        for sym_id, pattern in _COLLOQUIAL_SYMPTOMS:
            if pattern.search(linked) and sym_id in self.symptoms:
                return self.symptoms[sym_id]
        return None


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_otc(path: str | Path) -> set[str]:
    p = Path(path)
    if not p.exists():
        return set()
    with p.open(encoding="utf-8-sig", newline="") as fh:
        return {row["active_ingredient_key"].strip() for row in csv.DictReader(fh)
                if row.get("active_ingredient_key", "").strip()}


def _reviewed(entry: dict, parent: dict | None = None) -> bool:
    if not isinstance(entry, dict):
        return False
    statuses = {
        str(record.get(key) or "").strip().upper()
        for record in (entry, parent or {}) for key in ("status", "review_status", "clinical_status")
    } - {""}
    if statuses - {"REVIEWED", "PHARMACIST_REVIEWED"}:
        return False
    review = entry.get("review") or {}
    reviewer = review.get("reviewed_by") if isinstance(review, dict) else None
    reviewed_at = review.get("reviewed_at") if isinstance(review, dict) else None
    if (not isinstance(reviewer, str) or not reviewer.strip()
            or not isinstance(reviewed_at, str) or not reviewed_at.strip()):
        return False
    try:
        stamp = date.fromisoformat(reviewed_at)
    except ValueError:
        return False
    return stamp <= date.today()


def _product_contexts(entry: dict, parent: dict, kb: TriageKB) -> tuple[ReviewedProductContext, ...]:
    contexts = []
    for binding in entry.get("product_contexts") or []:
        if not _reviewed(binding, parent):
            kb.warnings.append(f"product context for {entry.get('ingredient')}: dropped (not reviewed)")
            continue
        review = binding.get("review") or {}
        try:
            contexts.append(ReviewedProductContext(
                otc_id=binding["otc_id"], ingredient_key=entry["ingredient"],
                dosage_form=binding["dosage_form"], route=binding["route"],
                release_type=binding["release_type"], max_duration_days=binding["max_duration_days"],
                reviewed_by=str(review.get("reviewed_by") or ""),
                reviewed_at=str(review.get("reviewed_at") or ""), source=binding.get("source", ""),
                symptom_id=binding["symptom_id"],
                clinical_status=str(binding.get("clinical_status") or "DRAFT").upper(),
            ))
        except (KeyError, TypeError, ValueError):
            kb.warnings.append(f"product context for {entry.get('ingredient')}: dropped (invalid binding)")
    return tuple(contexts)


def load_kb(triage_dir: str | Path, otc_path: str | Path, allow_unreviewed: bool = False) -> TriageKB:
    base = Path(triage_dir)
    kb = TriageKB()
    otc = load_otc(otc_path)

    def document(name: str) -> dict:
        try:
            result = _load_yaml(base / name)
            if not isinstance(result, dict):
                raise ValueError("document is not a mapping")
            return result
        except (OSError, ValueError, yaml.YAMLError):
            kb.warnings.append(f"{name}: dropped (invalid document)")
            return {}

    def accept(entry: dict, label: str, parent: dict) -> bool:
        if not isinstance(entry, dict):
            kb.warnings.append(f"{label}: dropped (not a mapping)")
            return False
        if _reviewed(entry, parent):
            return True
        if allow_unreviewed:
            kb.has_unreviewed = True
            return True
        kb.warnings.append(f"{label}: dropped (not reviewed)")
        return False

    questions_doc = document("question_bank.yaml")
    flags_doc = document("red_flags.yaml")
    rules_doc = document("rules.yaml")
    for q in (questions_doc.get("questions") or []):
        q_label = f"question {q.get('id')}" if isinstance(q, dict) else "question <invalid>"
        if accept(q, q_label, questions_doc):
            if (not isinstance(q.get("handoff_if", ()), (list, tuple))
                    or not all(isinstance(value, str) for value in q.get("handoff_if", ()))):
                kb.warnings.append(f"question {q.get('id')}: dropped (invalid handoff_if)")
                continue
            kb.questions[q["id"]] = Question(
                id=q["id"],
                text_ar=q["text_ar"],
                gate=bool(q.get("gate", False)),
                handoff_if=tuple(q.get("handoff_if") or ()),
                symptom_ids=tuple(q.get("symptom_ids") or ("*",)),
                reviewed=_reviewed(q, questions_doc),
            )

    adult_id = questions_doc.get("adult_question_id", "q_adult")
    if adult_id in kb.questions:
        kb.adult_question_id = adult_id

    for rf in (flags_doc.get("red_flags") or []):
        if accept(rf, f"red_flag {rf.get('id')}", flags_doc):
            kb.red_flags.append(
                RedFlag(rf["id"], rf["text_ar"], tuple(rf.get("symptom_ids") or ("*",)),
                        reviewed=_reviewed(rf, flags_doc))
            )

    for screen in rules_doc.get("screening_rules") or []:
        if not accept(screen, f"screening rule {screen.get('id')}", rules_doc):
            continue
        if (screen.get("fact") not in kb.questions or screen.get("action") != "HANDOFF"
                or screen.get("priority") not in {"URGENT", "PROMPT", "ROUTINE", "POLICY"}):
            kb.warnings.append(f"screening rule {screen.get('id')}: dropped (invalid reference or action)")
            continue
        kb.screening_rules.append(ScreeningRule(
            screen["id"], screen["fact"], tuple(screen.get("symptom_ids") or ("*",)),
            tuple(screen.get("handoff_if") or ("yes",)), screen.get("reason_ar", ""),
            screen["priority"], reviewed=_reviewed(screen, rules_doc),
        ))

    for r in (rules_doc.get("rules") or []):
        label = f"rule {r.get('ingredient')}"
        if not accept(r, label, rules_doc):
            continue
        requires = tuple(r.get("requires") or ())
        exclude = tuple((e["fact"], str(e["value"])) for e in (r.get("exclude_if") or []))
        contexts = _product_contexts(r, rules_doc, kb)
        if r["ingredient"] not in otc and not contexts:
            kb.warnings.append(f"{label}: dropped (not in OTC whitelist)")
        elif any(f not in kb.questions for f in requires):
            kb.warnings.append(f"{label}: dropped (requires an unknown question)")
        elif any(f not in requires for f, _ in exclude):
            kb.warnings.append(f"{label}: dropped (exclude_if fact not in requires)")
        else:
            kb.rules[r["ingredient"]] = Rule(
                r["ingredient"], requires, exclude, r.get("reason_ar", ""),
                product_contexts=contexts, reviewed=_reviewed(r, rules_doc),
            )

    for s in (rules_doc.get("symptoms") or []):
        label = f"symptom {s.get('id')}"
        if not accept(s, label, rules_doc):
            continue
        required = tuple(s.get("required_question_ids") or ())
        red_flag_ids = s.get("red_flag_ids")
        if red_flag_ids is not None and (
                not isinstance(red_flag_ids, (list, tuple))
                or any(flag_id not in {flag.id for flag in kb.red_flags} for flag_id in red_flag_ids)
        ):
            kb.warnings.append(f"{label}: dropped (missing red-flag reference)")
            continue
        screening_ids = s.get("screening_rule_ids")
        if screening_ids is not None and (
                not isinstance(screening_ids, (list, tuple))
                or any(rule_id not in {rule.id for rule in kb.screening_rules} for rule_id in screening_ids)
        ):
            kb.warnings.append(f"{label}: dropped (missing screening reference)")
            continue
        missing_flags = any(
            ("*" in (raw.get("symptom_ids") or ["*"]) or s["id"] in (raw.get("symptom_ids") or []))
            and raw.get("id") not in {flag.id for flag in kb.red_flags}
            for raw in flags_doc.get("red_flags") or []
        )
        missing_screening = any(
            ("*" in (raw.get("symptom_ids") or ["*"]) or s["id"] in (raw.get("symptom_ids") or []))
            and raw.get("id") not in {rule.id for rule in kb.screening_rules}
            for raw in rules_doc.get("screening_rules") or []
        )
        if any(q not in kb.questions for q in required) or missing_flags or missing_screening:
            kb.warnings.append(f"{label}: dropped (incomplete reviewed screening path)")
            continue
        raw_candidates = s.get("candidates") or ()
        if not isinstance(raw_candidates, (list, tuple)) or any(
                not isinstance(candidate, str) or candidate not in kb.rules for candidate in raw_candidates
        ):
            kb.warnings.append(f"{label}: dropped (invalid or unreviewed candidate)")
            continue
        candidates = tuple(raw_candidates)
        kb.symptoms[s["id"]] = Symptom(
            id=s["id"],
            name_ar=s.get("name_ar", s["id"]),
            synonyms=tuple(normalize(x, strip_definite_article=False) for x in s.get("synonyms_ar") or ()),
            candidates=candidates,
            required_question_ids=required,
            reviewed=_reviewed(s, rules_doc),
        )
    return kb
