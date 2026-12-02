from pathlib import Path

import pytest

from app.chat.intents import Intent, classify
from app.chat.service import handle_chat
from app.chat.triage.kb import load_kb
from app.config import Settings
from app.engines.matcher import Matcher
from app.schemas import ChatRequest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("message", [
    "انا عايز مسكن مصدع", "أنا مصدّع", "أنا مصدعة", "دماغي بتوجعني", "راسي وجعاني",
])
def test_colloquial_headache_uses_reviewed_symptom_without_catalog_search(db, monkeypatch, message):
    kb = load_kb(ROOT / "data/triage", ROOT / "data/safety/otc_ingredients.csv")
    matcher = Matcher.from_session(db)

    def never_search(*_args, **_kwargs):
        raise AssertionError("A personal symptom complaint must not become a drug search")

    monkeypatch.setattr(matcher, "search", never_search)
    response = handle_chat(
        db, matcher, kb, Settings(_env_file=None, llm_enabled=False, llm_api_key=None),
        ChatRequest(message=message),
    )
    assert response.intent == "SYMPTOM_GUIDE"
    assert response.state.symptom_id == "headache"
    assert response.next_question.id == "rf_airway_swelling"
    assert response.drug_ids == []


@pytest.mark.parametrize("message", ["انا عايز مسكن", "عاوز مسكن", "محتاج مسكن"])
def test_generic_painkiller_request_is_not_catalog_search(message):
    assert classify(message) == Intent.SYMPTOM_GUIDE


def test_colloquial_headache_requires_whole_words():
    kb = load_kb(ROOT / "data/triage", ROOT / "data/safety/otc_ingredients.csv")
    assert kb.find_symptom("سعر مصدعان") is None
    assert classify("سعر panadol advance") == Intent.DRUG_INFO
