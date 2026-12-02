"""Grouping is presentation only: original facts and conservative FSM remain authoritative."""

import pytest

from app.chat.triage.kb import load_kb
from app.config import Settings


@pytest.fixture()
def shipped_client(client):
    settings = Settings(_env_file=None)
    client.app.state.triage_kb = load_kb(settings.triage_dir, settings.otc_whitelist_path)
    return client


def ask(client, answers=None, profile=None):
    payload = {"message": "عندي صداع" if answers is None else "تأكيد الإجابات"}
    if answers is not None:
        payload["state"] = {"symptom_id": "headache", "answers": answers}
    if profile is not None:
        payload["health_profile"] = profile
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def initial_flags(client):
    first = ask(client)
    return first, [question["id"] for question in first["question_group"]]


def test_group_has_all_original_pending_flags_and_preserves_legacy_question(shipped_client):
    response, ids = initial_flags(shipped_client)
    kb = shipped_client.app.state.triage_kb
    expected = [flag for flag in kb.red_flags if "*" in flag.symptom_ids or "headache" in flag.symptom_ids]
    assert len(ids) > 1
    assert ids == [flag.id for flag in expected]
    assert response["next_question"]["id"] == ids[0]
    assert response["state"]["answers"] == {}
    for question, flag in zip(response["question_group"], expected, strict=True):
        assert question["text_ar"] == flag.text_ar
        assert [option["value"] for option in question["options"]] == ["yes", "no", "unknown"]


def test_partial_and_single_flag_answers_do_not_assume_unanswered_flags_are_negative(shipped_client):
    _first, ids = initial_flags(shipped_client)
    partial = ask(shipped_client, {ids[0]: "no"})
    assert [question["id"] for question in partial["question_group"]] == ids[1:]
    assert partial["next_question"]["id"] == ids[1]
    last = ask(shipped_client, {key: "no" for key in ids[:-1]})
    assert last["question_group"] == []
    assert last["next_question"]["id"] == ids[-1]
    assert ids[-1] not in last["state"]["answers"]


@pytest.mark.parametrize("position", [0, -1])
def test_any_selected_positive_flag_still_escalates_before_other_questions(shipped_client, position):
    _first, ids = initial_flags(shipped_client)
    response = ask(shipped_client, {key: "yes" if key == ids[position] else "no" for key in ids})
    assert response["intent"] == "EMERGENCY"
    assert response["refusal_reason"] == "RED_FLAG"
    assert response["drug_ids"] == [] and response["question_group"] == []


def test_uncertain_group_hands_off_without_products(shipped_client):
    _first, ids = initial_flags(shipped_client)
    response = ask(shipped_client, dict.fromkeys(ids, "unknown"))
    assert response["refusal_reason"].startswith("RED_FLAG_UNKNOWN:")
    assert response["drug_ids"] == [] and response["question_group"] == []


def test_negative_group_advances_to_adult_gate_without_skipping_it(shipped_client):
    _first, ids = initial_flags(shipped_client)
    answers = dict.fromkeys(ids, "no")
    response = ask(shipped_client, answers)
    assert response["state"]["answers"] == answers
    assert response["next_question"]["id"] == shipped_client.app.state.triage_kb.adult_question_id
    assert response["question_group"] == [] and response["drug_ids"] == []


def test_safe_profile_does_not_remove_grouped_red_flags(shipped_client):
    first, ids = initial_flags(shipped_client)
    response = ask(shipped_client, profile={
        "adult_confirmed": "yes", "allergies": "no", "chronic_conditions": "no", "regular_medicines": "no",
    })
    assert response["question_group"] == first["question_group"]
    assert response["next_question"]["id"] == ids[0]
    assert response["state"]["answers"] == {}
