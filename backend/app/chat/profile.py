"""Apply explicitly confirmed, structured profile facts to this request's gates.

The profile is never copied to returned ChatState and never fills red flags.
Unknown stored facts leave the question unanswered. More conservative explicit
answers and profile conflicts win over a stored reassuring answer.
"""

from ..schemas import HealthProfile
from .triage.kb import TriageKB


def effective_gate_answers(
    kb: TriageKB, explicit: dict[str, str], profile: HealthProfile | None,
) -> dict[str, str]:
    answers = dict(explicit)
    if profile is None:
        return answers

    chronic = (profile.chronic_conditions, profile.regular_medicines)
    combined = "yes" if "yes" in chronic else ("no" if chronic == ("no", "no") else "unknown")
    mappings = [
        (kb.adult_question_id, profile.adult_confirmed, "no"),
        ("q_medicine_allergy", profile.allergies, "yes"),
        ("q_chronic_conditions_medicines", combined, "yes"),
    ]
    red_flag_ids = {flag.id for flag in kb.red_flags}
    for question_id, value, unsafe in mappings:
        question = kb.questions.get(question_id) if question_id else None
        # No inference from question wording, candidate rules, or unreviewed data.
        if (question is None or not question.reviewed or not question.gate
                or question.symptom_ids != ("*",) or unsafe not in question.handoff_if
                or question_id in red_flag_ids or value == "unknown"):
            continue
        current = answers.get(question_id)
        if current in ("unknown", unsafe):
            continue
        if current is None or value == unsafe:
            answers[question_id] = value
    return answers
