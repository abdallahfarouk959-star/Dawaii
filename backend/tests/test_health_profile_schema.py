import pytest
from pydantic import ValidationError

from app.schemas import ChatRequest, HealthProfile


def test_profile_is_optional_and_unknown_by_default():
    assert ChatRequest(message="hello").health_profile is None
    assert ChatRequest(message="hello", health_profile=None).health_profile is None
    assert set(HealthProfile().model_dump().values()) == {"unknown"}


def test_profile_has_only_structured_self_reported_facts():
    profile = HealthProfile(
        adult_confirmed="yes", allergies="no", chronic_conditions="unknown", regular_medicines="yes",
    )
    request = ChatRequest(message="hello", health_profile=profile)
    assert ChatRequest.model_validate_json(request.model_dump_json()) == request
    assert set(profile.model_dump()) == {
        "adult_confirmed", "allergies", "chronic_conditions", "regular_medicines",
    }


@pytest.mark.parametrize("field", [
    "adult_confirmed", "allergies", "chronic_conditions", "regular_medicines",
])
@pytest.mark.parametrize("value", ["", "penicillin", "confirmed", True, 18, [], {}, None])
def test_profile_rejects_free_text_and_non_enum_values(field, value):
    with pytest.raises(ValidationError):
        ChatRequest(message="hello", health_profile={field: value})


def test_profile_rejects_identity_or_medical_free_text_fields():
    for unexpected in ("patient_name", "age", "diagnosis", "allergy_details", "medication_names"):
        with pytest.raises(ValidationError):
            HealthProfile(**{unexpected: "not allowed"})
