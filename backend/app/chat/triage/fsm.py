"""Triage state machine as a PURE function of (kb, symptom, answers).

No I/O, no model. It can run on the server (current) or be ported to the client so the
health profile never leaves the device (docs/DECISIONS.md, ADR-3).

Fail-closed: an "unknown" answer never makes anything safer. Unknown red flag -> hand-off;
unknown required fact -> that candidate is excluded."""

from dataclasses import dataclass, field
from typing import Literal

from .kb import Question, TriageKB

VALID_ANSWERS = {"yes", "no", "unknown"}


@dataclass
class Step:
    kind: Literal["QUESTION", "EMERGENCY", "HANDOFF", "RESULT", "UNAVAILABLE"]
    question: Question | None = None
    reason: str | None = None
    eligible: list[str] = field(default_factory=list)
    excluded: list[tuple[str, str]] = field(default_factory=list)  # (ingredient, reason_ar)


def next_step(kb: TriageKB, symptom_id: str, answers: dict[str, str]) -> Step:
    sym = kb.symptoms.get(symptom_id)
    if sym is None:
        return Step("UNAVAILABLE")

    flags = [rf for rf in kb.red_flags if "*" in rf.symptom_ids or symptom_id in rf.symptom_ids]
    for rf in flags:
        if answers.get(rf.id) == "yes":
            return Step("EMERGENCY", reason=rf.id)
    for rf in flags:
        ans = answers.get(rf.id)
        if ans is None:
            return Step("QUESTION", question=Question(rf.id, rf.text_ar))
        if ans == "unknown":
            return Step("HANDOFF", reason=f"RED_FLAG_UNKNOWN:{rf.id}")

    for q in (q for q in kb.questions.values() if q.gate):
        ans = answers.get(q.id)
        if ans is None:
            return Step("QUESTION", question=q)
        if ans == "unknown" or ans in q.handoff_if:
            return Step("HANDOFF", reason=f"GATE:{q.id}")

    needed: list[str] = []
    for ing in sym.candidates:
        for fact in kb.rules[ing].requires:
            if fact not in needed:
                needed.append(fact)
    for fact in needed:
        if fact not in answers:
            return Step("QUESTION", question=kb.questions[fact])

    eligible: list[str] = []
    excluded: list[tuple[str, str]] = []
    for ing in sym.candidates:
        rule = kb.rules[ing]
        if any(answers.get(f) == "unknown" for f in rule.requires):
            excluded.append((ing, "UNKNOWN_FACT"))
            continue
        hit = next((f for f, v in rule.exclude_if if answers.get(f) == v), None)
        if hit:
            excluded.append((ing, rule.reason_ar or f"EXCLUDED:{hit}"))
        else:
            eligible.append(ing)
    if not eligible:
        return Step("HANDOFF", reason="NO_ELIGIBLE_OPTION", excluded=excluded)
    return Step("RESULT", eligible=eligible, excluded=excluded)
