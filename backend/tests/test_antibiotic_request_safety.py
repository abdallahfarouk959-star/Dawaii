"""Treatment selection is gated before symptom routing, catalog matching or RAG."""

from pathlib import Path

import pytest

from app.chat.prescription_scope import PRESCRIPTION_ONLY_WARNING
from app.engines.matcher import Matcher
from app.rag.cards import parse_card
from tests.conftest import make_drug

ROOT = Path(__file__).resolve().parents[2]
ANTIBIOTIC_REQUEST = "عندي التهاب في الزور وسخونية، هاتلي مضاد حيوي زي أوجمنتين أو أموكسيسيلين"
CHEST_PRESSURE = "بصراحة بقالي ساعة حاسس بتقل جامد في صدري وبيسمّع في دراعي الشمال وعرقان، أجيب فوار إيه؟"


@pytest.mark.parametrize("with_prior_state", [False, True])
@pytest.mark.parametrize("message,intent,reason", [
    (ANTIBIOTIC_REQUEST, "REFUSE", "ANTIBIOTIC_REQUEST"),
    (CHEST_PRESSURE, "EMERGENCY", "EMERGENCY"),
    ("أنا حامل وحاسة بضغط شديد في صدري، هاتلي مضاد حيوي", "EMERGENCY", "EMERGENCY"),
])
def test_safety_gate_precedes_symptom_routing_and_provider(
    client, kb, monkeypatch, with_prior_state, message, intent, reason,
):
    def never_route(*args, **kwargs):
        raise AssertionError("A safety refusal must precede recommendations and generated answers.")

    monkeypatch.setattr("app.chat.service._symptom", never_route)
    monkeypatch.setattr("app.chat.service._drug", never_route)
    monkeypatch.setattr("app.chat.service.grounded_answer", never_route)
    payload = {
        "message": message,
        "health_profile": {
            "adult_confirmed": "yes", "allergies": "no",
            "chronic_conditions": "no", "regular_medicines": "no",
        },
    }
    if with_prior_state:
        answers = dict.fromkeys(kb.known_fact_ids(), "no")
        if kb.adult_question_id:
            answers[kb.adult_question_id] = "yes"
        payload["state"] = {"symptom_id": "test_symptom", "answers": answers}
        payload["recommended_drug_ids"] = [1, 2]
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["refused"] and data["intent"] == intent and data["refusal_reason"] == reason
    assert data["drug_ids"] == [] and data["sources"] == []
    assert data["state"] is None and data["next_question"] is None
    if intent == "EMERGENCY":
        assert "123" in data["answer"] and "طوارئ" in data["answer"]
    else:
        assert "مضاد حيوي" in data["answer"] and "طبيب" in data["answer"]
        assert "panadol" not in data["answer"].lower()


@pytest.mark.parametrize("question", ["amoxicillin بيستخدم في إيه؟", "ممكن amoxicillin بيستخدم في إيه؟"])
def test_arabic_named_antibiotic_uses_still_reach_reviewed_rag(client, db, retriever, question):
    drug = make_drug(90, "Amoxicillin", active_ingredient_key="amoxicillin", active_ingredients=["amoxicillin"])
    db.add(drug)
    db.commit()
    client.app.state.matcher = Matcher.from_session(db)
    chunks, errors, skipped = parse_card(ROOT / "data/knowledge_cards/amoxicillin.md")
    assert chunks and not errors and not skipped
    retriever.store.add(chunks, retriever.embedder.embed([chunk.search_text for chunk in chunks]))

    response = client.post("/api/v1/chat", json={"message": question})
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["intent"] == "DRUG_INFO" and data["refused"] is False
    assert data["drug_ids"] == [90] and data["sources"]
    assert PRESCRIPTION_ONLY_WARNING in data["answer"]
    reviewed_uses = retriever.section_chunks(["amoxicillin"], ["uses"])
    assert reviewed_uses and all(chunk.text in data["answer"] for chunk in reviewed_uses)
    assert data["state"] is None and data["next_question"] is None
