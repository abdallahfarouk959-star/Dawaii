"""Triage knowledge base loader.

Only REVIEWED entries are loaded (review.reviewed_by + review.reviewed_at). Candidates must
be in the EDA OTC whitelist and have a reviewed rule. Anything invalid is dropped and
reported in kb.warnings. With allow_unreviewed=True (development only) unreviewed entries
load too, and kb.has_unreviewed is set. See docs/SAFETY.md."""

import csv
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ...engines.text_norm import normalize


@dataclass(frozen=True)
class Question:
    id: str
    text_ar: str
    gate: bool = False
    handoff_if: tuple[str, ...] = ()


@dataclass(frozen=True)
class RedFlag:
    id: str
    text_ar: str
    symptom_ids: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    ingredient: str
    requires: tuple[str, ...]
    exclude_if: tuple[tuple[str, str], ...]
    reason_ar: str


@dataclass(frozen=True)
class Symptom:
    id: str
    name_ar: str
    synonyms: tuple[str, ...]
    candidates: tuple[str, ...]


@dataclass
class TriageKB:
    questions: dict[str, Question] = field(default_factory=dict)
    red_flags: list[RedFlag] = field(default_factory=list)
    symptoms: dict[str, Symptom] = field(default_factory=dict)
    rules: dict[str, Rule] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    has_unreviewed: bool = False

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


def _reviewed(entry: dict) -> bool:
    review = entry.get("review") or {}
    return bool(review.get("reviewed_by")) and bool(review.get("reviewed_at"))


def load_kb(triage_dir: str | Path, otc_path: str | Path, allow_unreviewed: bool = False) -> TriageKB:
    base = Path(triage_dir)
    kb = TriageKB()
    otc = load_otc(otc_path)

    def accept(entry: dict, label: str) -> bool:
        if _reviewed(entry):
            return True
        if allow_unreviewed:
            kb.has_unreviewed = True
            return True
        kb.warnings.append(f"{label}: dropped (not reviewed)")
        return False

    for q in (_load_yaml(base / "question_bank.yaml").get("questions") or []):
        if accept(q, f"question {q.get('id')}"):
            kb.questions[q["id"]] = Question(
                id=q["id"],
                text_ar=q["text_ar"],
                gate=bool(q.get("gate", False)),
                handoff_if=tuple(q.get("handoff_if") or ()),
            )

    for rf in (_load_yaml(base / "red_flags.yaml").get("red_flags") or []):
        if accept(rf, f"red_flag {rf.get('id')}"):
            kb.red_flags.append(
                RedFlag(rf["id"], rf["text_ar"], tuple(rf.get("symptom_ids") or ("*",)))
            )

    rules_doc = _load_yaml(base / "rules.yaml")
    for r in (rules_doc.get("rules") or []):
        label = f"rule {r.get('ingredient')}"
        if not accept(r, label):
            continue
        requires = tuple(r.get("requires") or ())
        exclude = tuple((e["fact"], str(e["value"])) for e in (r.get("exclude_if") or []))
        if r["ingredient"] not in otc:
            kb.warnings.append(f"{label}: dropped (not in OTC whitelist)")
        elif any(f not in kb.questions for f in requires):
            kb.warnings.append(f"{label}: dropped (requires an unknown question)")
        elif any(f not in requires for f, _ in exclude):
            kb.warnings.append(f"{label}: dropped (exclude_if fact not in requires)")
        else:
            kb.rules[r["ingredient"]] = Rule(r["ingredient"], requires, exclude, r.get("reason_ar", ""))

    for s in (rules_doc.get("symptoms") or []):
        label = f"symptom {s.get('id')}"
        if not accept(s, label):
            continue
        candidates = tuple(c for c in (s.get("candidates") or []) if c in kb.rules)
        if not candidates:
            kb.warnings.append(f"{label}: dropped (no valid candidates)")
            continue
        kb.symptoms[s["id"]] = Symptom(
            id=s["id"],
            name_ar=s.get("name_ar", s["id"]),
            synonyms=tuple(normalize(x, strip_definite_article=False) for x in s.get("synonyms_ar") or ()),
            candidates=candidates,
        )
    return kb
