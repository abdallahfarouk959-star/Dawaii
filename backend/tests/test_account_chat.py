from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.chat.service import (
    _account_action_eligible,
    _account_query,
    _account_response,
    _account_warning,
    _suggested_actions,
)
from app.models import Drug
from app.schemas import AccountContext, AccountMedicationContext, ChatRequest
from tests.conftest import make_drug


def test_account_context_answers_age_conditions_and_active_medications():
    context = AccountContext(
        authenticated=True,
        user_name="مريم",
        age=34,
        chronic_conditions=["الربو"],
        allergies=["البنسلين"],
        medications=[AccountMedicationContext(drug_name="دواء مستمر", is_active=True)],
    )

    assert _account_query("كم عمري؟")
    assert "34" in _account_response(ChatRequest(message="كم عمري؟", account_context=context)).answer
    assert "الربو" in _account_response(ChatRequest(message="ما الأمراض المزمنة؟", account_context=context)).answer
    assert "البنسلين" in _account_response(ChatRequest(message="ما حساسياتي؟", account_context=context)).answer
    assert "دواء مستمر" in _account_response(ChatRequest(message="ما أدويتي الحالية؟", account_context=context)).answer


def test_suggested_actions_are_limited_to_authenticated_reviewed_non_rx_products():
    eligible = make_drug(
        501,
        "Reviewed OTC",
        needs_review=False,
        possible_duplicate=False,
        release_assumed=False,
        release_risk=False,
    )
    ineligible_metadata = {
        "needs_review": False,
        "possible_duplicate": False,
        "release_assumed": False,
        "release_risk": False,
    }
    prescription = make_drug(502, "Prescription medicine", dispensing_status="RX", **ineligible_metadata)
    controlled = make_drug(504, "Restricted medicine", dispensing_status="CONTROLLED", **ineligible_metadata)
    request = ChatRequest(message="سعر الدواء", account_context=AccountContext(authenticated=True))
    unauthenticated = ChatRequest(message="سعر الدواء", account_context=AccountContext())

    assert _account_action_eligible(eligible)
    assert [item.type for item in _suggested_actions(eligible, request)] == ["add_medication", "create_reminder"]
    assert _suggested_actions(prescription, request) == []
    assert _suggested_actions(controlled, request) == []
    assert _suggested_actions(eligible, unauthenticated) == []


def test_account_context_schema_rejects_oversized_and_extra_fields():
    with pytest.raises(ValidationError):
        AccountContext.model_validate({"authenticated": True, "unexpected": True})

    medications = [{"drug_name": f"Drug {index}"} for index in range(51)]
    with pytest.raises(ValidationError):
        AccountContext.model_validate({"authenticated": True, "medications": medications})


def test_account_interaction_warning_only_names_pairs_with_the_requested_product(db, monkeypatch):
    candidate = db.get(Drug, 1)
    account_a = make_drug(
        901, "Account A", active_ingredient_key="ingredient-a", active_ingredients=["ingredient-a"]
    )
    account_b = make_drug(
        902, "Account B", active_ingredient_key="ingredient-b", active_ingredients=["ingredient-b"]
    )
    db.add_all([account_a, account_b])
    db.flush()
    context = AccountContext(
        authenticated=True,
        medications=[
            AccountMedicationContext(drug_name="Account A", product_id=901),
            AccountMedicationContext(drug_name="Account B", product_id=902),
        ],
    )
    request = ChatRequest(message="معلومات الدواء", account_context=context)
    monkeypatch.setattr(
        "app.chat.service.check_interactions",
        lambda _db, _drugs: [SimpleNamespace(
            drug_a_id=901,
            drug_b_id=902,
            drug_a_name="Account A",
            drug_b_name="Account B",
            severity="major",
        )],
    )

    assert _account_warning(db, candidate, request) is None

    monkeypatch.setattr(
        "app.chat.service.check_interactions",
        lambda _db, _drugs: [SimpleNamespace(
            drug_a_id=1,
            drug_b_id=901,
            drug_a_name=candidate.name_en,
            drug_b_name="Account A",
            severity="major",
        )],
    )
    warning = _account_warning(db, candidate, request)
    assert warning is not None
    assert "Account A" in warning
