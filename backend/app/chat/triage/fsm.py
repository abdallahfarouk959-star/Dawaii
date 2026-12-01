"""Triage state machine as a PURE function of (kb, symptom, answers).

No I/O, no model. It can run on the server (current) or be ported to the client so the
health profile never leaves the device (docs/DECISIONS.md, ADR-3).

Fail-closed: an "unknown" answer never makes anything safer. Unknown red flag -> hand-off;
unknown required fact -> that candidate is excluded."""

from dataclasses import dataclass, field
from typing import Literal

from .kb import Question, TriageKB
from .products import ReviewedProductContext

VALID_ANSWERS = {"yes", "no", "unknown"}


@dataclass
class Step:
    kind: Literal["QUESTION", "EMERGENCY", "HANDOFF", "RESULT", "UNAVAILABLE"]
    question: Question | None = None
    reason: str | None = None
    eligible: list[str] = field(default_factory=list)
    excluded: list[tuple[str, str]] = field(default_factory=list)  # (ingredient, reason_ar)
    adult_confirmed: bool = False
    product_contexts: tuple[ReviewedProductContext, ...] = ()
    priority: str | None = None
    handoff_message: str | None = None


def next_step(kb: TriageKB, symptom_id: str, answers: dict[str, str]) -> Step:
    sym = kb.symptoms.get(symptom_id)
    if sym is None:
        return Step("UNAVAILABLE")
    if not sym.reviewed:
        return Step("HANDOFF", reason="TRIAGE_NOT_REVIEWED")
    if any(value not in VALID_ANSWERS for value in answers.values()):
        return Step("HANDOFF", reason="INVALID_ANSWER")

    flags = [rf for rf in kb.red_flags if "*" in rf.symptom_ids or symptom_id in rf.symptom_ids]
    if any(not rf.reviewed for rf in flags):
        return Step("HANDOFF", reason="RED_FLAGS_NOT_REVIEWED")
    for rf in flags:
        if answers.get(rf.id) == "yes":
            return Step("EMERGENCY", reason=rf.id)
    for rf in flags:
        ans = answers.get(rf.id)
        if ans is None:
            return Step("QUESTION", question=Question(rf.id, rf.text_ar))
        if ans == "unknown":
            return Step("HANDOFF", reason=f"RED_FLAG_UNKNOWN:{rf.id}")

    if any(kb.rules[i].product_contexts for i in sym.candidates) and kb.adult_question_id is None:
        return Step("HANDOFF", reason="ADULT_GATE_MISSING")

    gates = [q for q in kb.questions.values() if (q.gate or q.id == kb.adult_question_id)
             and (q.id == kb.adult_question_id or "*" in q.symptom_ids or symptom_id in q.symptom_ids)]
    gates.sort(key=lambda q: q.id != kb.adult_question_id)
    for q in gates:
        if not q.reviewed:
            return Step("HANDOFF", reason=f"GATE_NOT_REVIEWED:{q.id}")
        ans = answers.get(q.id)
        if ans is None:
            return Step("QUESTION", question=q)
        if q.id == kb.adult_question_id and ans != "yes":
            return Step("HANDOFF", reason="ADULT_AGE_NOT_CONFIRMED")
        if ans == "unknown" or ans in q.handoff_if:
            return Step("HANDOFF", reason=f"GATE:{q.id}")

    priority_order = {"IMMEDIATE": 0, "URGENT": 1, "PROMPT": 2, "ROUTINE": 3, "POLICY": 4}
    screening = [r for r in kb.screening_rules if "*" in r.symptom_ids or symptom_id in r.symptom_ids]
    screening.sort(key=lambda rule: priority_order.get(rule.priority, 99))
    for screen in screening:
        if not screen.reviewed:
            return Step("HANDOFF", reason=f"SCREENING_NOT_REVIEWED:{screen.id}")
        answer = answers.get(screen.fact)
        if answer == "unknown" or answer in screen.handoff_if:
            return Step("HANDOFF", reason=f"SCREENING_{screen.priority}:{screen.id}",
                        priority=screen.priority, handoff_message=screen.reason_ar)

    needed: list[str] = list(dict.fromkeys([*sym.required_question_ids, *(r.fact for r in screening)]))
    for ing in sym.candidates:
        for fact in kb.rules[ing].requires:
            if fact not in needed:
                needed.append(fact)
    for fact in needed:
        if fact not in kb.questions or not kb.questions[fact].reviewed:
            return Step("HANDOFF", reason=f"QUESTION_NOT_REVIEWED:{fact}")
        if fact not in answers:
            return Step("QUESTION", question=kb.questions[fact])
        if fact in sym.required_question_ids:
            question = kb.questions[fact]
            if answers[fact] == "unknown" or answers[fact] in question.handoff_if:
                return Step("HANDOFF", reason=f"REQUIRED_FACT:{fact}")

    eligible: list[str] = []
    excluded: list[tuple[str, str]] = []
    for ing in sym.candidates:
        rule = kb.rules[ing]
        if not rule.reviewed:
            excluded.append((ing, "RULE_NOT_REVIEWED"))
            continue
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
    adult = (kb.adult_question_id is not None and answers.get(kb.adult_question_id) == "yes"
             and kb.questions[kb.adult_question_id].reviewed)
    contexts = tuple(context for ingredient in eligible for context in kb.rules[ingredient].product_contexts
                     if context.symptom_id == symptom_id)
    # A legacy RESULT is a clinical ingredient calculation only. Product output
    # still requires confirmed adulthood and exact reviewed context at the caller.
    return Step("RESULT", eligible=eligible, excluded=excluded,
                adult_confirmed=adult, product_contexts=contexts)
