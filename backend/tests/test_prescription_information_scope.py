"""Reviewed RX information stays visibly separate from symptom recommendations."""

import json
from pathlib import Path

import pytest

from app.chat.prescription_scope import (
    PRESCRIPTION_ONLY_INGREDIENTS,
    PRESCRIPTION_ONLY_WARNING,
    prescription_information_only,
)
from app.chat.service import handle_chat
from app.config import Settings
from app.engines.matcher import Matcher
from app.rag.cards import parse_card
from app.schemas import ChatRequest
from tests.conftest import make_drug

ROOT = Path(__file__).resolve().parents[2]


def test_fixed_prescription_scope_matches_formally_reviewed_card_metadata():
    approval = json.loads((ROOT / "data/safety/knowledge_expansion_approval_20261202.json").read_text(encoding="utf-8"))
    expected = {
        row["ingredient_key"] for row in approval["cards"]
        if row["dispensing_scope"] == "PRESCRIPTION_ONLY_INFORMATION"
    }
    assert expected == PRESCRIPTION_ONLY_INGREDIENTS
    assert not prescription_information_only(["paracetamol"], "OTC")
    assert prescription_information_only(["unknown_ingredient"], "RX")
    assert prescription_information_only(["paracetamol", "amoxicillin"], "UNKNOWN")


@pytest.mark.parametrize("ingredient", ["atorvastatin", "amoxicillin"])
@pytest.mark.parametrize("question", ["what is {name} for", "{name} side effects", "{name}"])
def test_named_prescription_info_has_notice_and_reviewed_sources(db, kb, retriever, ingredient, question):
    name = ingredient.capitalize() + " Example"
    drug = make_drug(90, name, active_ingredient_key=ingredient, active_ingredients=[ingredient])
    db.add(drug)
    db.commit()
    chunks, errors, skipped = parse_card(ROOT / f"data/knowledge_cards/{ingredient}.md")
    assert chunks and not errors and not skipped
    retriever.store.add(chunks, retriever.embedder.embed([chunk.search_text for chunk in chunks]))
    response = handle_chat(
        db, Matcher.from_session(db), kb, Settings(_env_file=None, llm_enabled=False),
        ChatRequest(message=question.format(name=name)), retriever,
    )
    assert response.intent == "DRUG_INFO" and not response.refused
    assert response.drug_ids == [90]
    assert PRESCRIPTION_ONLY_WARNING in response.answer
    assert response.state is None and response.next_question is None
    if "for" in question or "side effects" in question:
        assert response.sources
        assert all(source.reviewed_by == "Ahmed Mostafa" for source in response.sources)
