from dataclasses import replace

import pytest
from pydantic import ValidationError

from app.chat.profile import effective_gate_answers
from app.chat.service import handle_chat
from app.chat.triage.kb import Question, RedFlag
from app.config import Settings
from app.engines.matcher import Matcher
from app.schemas import ChatRequest, ChatState, HealthProfile


@pytest.fixture()
def profile_kb(kb):
    questions = {
        **kb.questions,
        "q_adult": Question("q_adult", "Adult?", gate=True, handoff_if=("no",)),
        "q_medicine_allergy": Question(
            "q_medicine_allergy", "Allergy?", gate=True, handoff_if=("yes",)),
        "q_chronic_conditions_medicines": Question(
            "q_chronic_conditions_medicines", "Chronic/medicines?", gate=True, handoff_if=("yes",)),
    }
    return replace(kb, questions=questions, adult_question_id="q_adult")


def test_profile_unknown_does_not_fill_or_mutate_answers(profile_kb):
    explicit = {"rf_one": "no"}
    assert effective_gate_answers(profile_kb, explicit, HealthProfile()) == explicit
    assert explicit == {"rf_one": "no"}


def test_confirmed_profile_fills_only_reviewed_global_gates(profile_kb):
    profile = HealthProfile(adult_confirmed="yes", allergies="no",
                            chronic_conditions="no", regular_medicines="no")
    assert effective_gate_answers(profile_kb, {}, profile) == {
        "q_adult": "yes", "q_medicine_allergy": "no", "q_chronic_conditions_medicines": "no",
    }
    assert effective_gate_answers(profile_kb, {}, None) == {}


@pytest.mark.parametrize("current", ["no", "unknown"])
def test_profile_cannot_make_explicit_adult_answer_safer(profile_kb, current):
    assert effective_gate_answers(profile_kb, {"q_adult": current},
                                  HealthProfile(adult_confirmed="yes"))["q_adult"] == current


def test_underage_profile_wins_conflicting_adult_answer(profile_kb):
    assert effective_gate_answers(profile_kb, {"q_adult": "yes"},
                                  HealthProfile(adult_confirmed="no"))["q_adult"] == "no"


@pytest.mark.parametrize("field", ["allergies", "chronic_conditions", "regular_medicines"])
def test_risky_profile_wins_reassuring_explicit_answer(profile_kb, field):
    gate = "q_medicine_allergy" if field == "allergies" else "q_chronic_conditions_medicines"
    assert effective_gate_answers(profile_kb, {gate: "no"},
                                  HealthProfile(**{field: "yes"}))[gate] == "yes"


@pytest.mark.parametrize("current", ["yes", "unknown"])
def test_profile_cannot_overwrite_risky_or_unknown_allergy_answer(profile_kb, current):
    assert effective_gate_answers(profile_kb, {"q_medicine_allergy": current},
                                  HealthProfile(allergies="no"))["q_medicine_allergy"] == current


@pytest.mark.parametrize("chronic,medicines", [
    ("unknown", "no"), ("no", "unknown"), ("unknown", "unknown"),
])
def test_combined_gate_requires_both_negative_answers(profile_kb, chronic, medicines):
    result = effective_gate_answers(
        profile_kb, {}, HealthProfile(chronic_conditions=chronic, regular_medicines=medicines))
    assert "q_chronic_conditions_medicines" not in result


@pytest.mark.parametrize("change", [
    {"reviewed": False}, {"gate": False}, {"symptom_ids": ("test_symptom",)}, {"handoff_if": ()},
])
def test_profile_cannot_fill_incompatible_question(profile_kb, change):
    profile_kb.questions["q_adult"] = replace(profile_kb.questions["q_adult"], **change)
    assert "q_adult" not in effective_gate_answers(
        profile_kb, {}, HealthProfile(adult_confirmed="yes"))


def test_profile_never_supplies_red_flags(profile_kb):
    profile_kb.red_flags.append(RedFlag("q_adult", "Red flag", ("*",)))
    assert "q_adult" not in effective_gate_answers(
        profile_kb, {}, HealthProfile(adult_confirmed="yes"))


@pytest.mark.parametrize("payload", [
    {"adult_confirmed": True}, {"allergies": "safe"}, {"medicine_names": ["secret"]},
])
def test_health_profile_rejects_non_enum_and_unstructured_fields(payload):
    with pytest.raises(ValidationError):
        HealthProfile(**payload)


def test_profile_is_ephemeral_and_red_flags_remain_first(db, profile_kb):
    matcher = Matcher.from_session(db)
    settings = Settings(_env_file=None, env="test")
    profile = HealthProfile(adult_confirmed="yes", allergies="no",
                            chronic_conditions="no", regular_medicines="no")
    response = handle_chat(
        db, matcher, profile_kb, settings,
        ChatRequest(message="عرض تجريبي", health_profile=profile),
    )
    assert response.next_question.id == "rf_one"
    assert response.state.answers == {}
    explicit = ChatState(symptom_id="test_symptom", answers={"rf_one": "no"})
    response = handle_chat(
        db, matcher, profile_kb, settings,
        ChatRequest(message="لا", state=explicit, health_profile=profile),
    )
    assert response.state is not None
    assert "q_adult" not in response.state.answers
    response = handle_chat(
        db, matcher, profile_kb, settings,
        ChatRequest(message="لا", state=explicit),
    )
    assert response.next_question.id == "q_adult"
    emergency = handle_chat(
        db, matcher, profile_kb, settings,
        ChatRequest(message="نعم", state=ChatState(
            symptom_id="test_symptom", answers={"rf_one": "yes"}), health_profile=profile),
    )
    assert emergency.refused and emergency.intent == "EMERGENCY"


@pytest.mark.parametrize("adult", ["no", "unknown"])
def test_profile_does_not_create_products_when_age_unconfirmed(db, profile_kb, adult):
    response = handle_chat(
        db, Matcher.from_session(db), profile_kb, Settings(_env_file=None, env="test"),
        ChatRequest(message="لا", state=ChatState(
            symptom_id="test_symptom", answers={"rf_one": "no"}),
            health_profile=HealthProfile(adult_confirmed=adult)),
    )
    assert response.drug_ids == []
    if adult == "no":
        assert response.refused
    else:
        assert response.next_question.id == "q_adult"
