"""Real catalog/RAG regressions for messages following a terminal triage outcome."""

import copy
import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.database import reset_db_caches
from app.main import create_app
from app.rag.service import NOT_AVAILABLE
from scripts.activate_reviewed_otc import verify_runtime

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "data/dawai.db"
RAG = ROOT / "backend/rag.db"
OTC_HEADING = "منتجات متاحة بدون روشتة اجتازت التحقق للعرض ده"
CONFIRMED_PROFILE = {
    "adult_confirmed": "yes", "allergies": "no", "chronic_conditions": "no", "regular_medicines": "no",
}


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@pytest.fixture(scope="module")
def live_client():
    if not CATALOG.is_file() or not RAG.is_file():
        pytest.skip("Real catalog/RAG integration requires the local reviewed databases")
    before = {path: _digest(path) for path in (CATALOG, RAG)}
    # OTC availability is a reviewed catalog publication, not an environment flag.
    # Check every reviewed path read-only; never activate or change the real DB here.
    try:
        verify_runtime(CATALOG)
    except ValueError as exc:
        pytest.fail(
            f"Reviewed OTC catalog is not ready: {exc}. From backend, run "
            "python -m scripts.activate_reviewed_otc --apply before these integration tests.",
            pytrace=False,
        )
    settings = Settings(
        _env_file=None, env="production", cors_origins="https://qa.dawaii.test",
        database_url="sqlite:///" + CATALOG.as_posix(), rag_db_path=str(RAG),
        rag_enabled=True, rag_embedder="hash", allow_unreviewed_rules=False,
        triage_dir=str(ROOT / "data/triage"),
        otc_whitelist_path=str(ROOT / "data/safety/otc_ingredients.csv"),
        llm_enabled=False, llm_api_key=None, vision_api_url=None, vision_api_token=None,
        rate_limit_per_minute=1000, rate_limit_expensive_per_minute=100,
    )
    with pytest.MonkeyPatch.context() as patch:
        # get_db is deliberately left unmodified: point its cached runtime engine
        # to the same real file as the application's real lifespan.
        patch.setenv("DAWAI_DATABASE_URL", settings.database_url)
        reset_db_caches()
        get_settings.cache_clear()
        try:
            app = create_app(settings)
            with TestClient(app) as client:
                assert not app.dependency_overrides
                assert app.state.db_ready and app.state.retriever is not None
                assert not app.state.triage_kb.has_unreviewed
                yield client
        finally:
            reset_db_caches()
            get_settings.cache_clear()
    assert {path: _digest(path) for path in before} == before


def ask(client, message, state=None, profile=None, recommended_drug_ids=None):
    payload = {"message": message, "state": copy.deepcopy(state)}
    if profile is not None:
        payload["health_profile"] = profile
    if recommended_drug_ids is not None:
        payload["recommended_drug_ids"] = recommended_drug_ids
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def finish_triage(client, message, profile=None):
    current = ask(client, message, profile=profile)
    assert current["intent"] == "SYMPTOM_GUIDE" and current["next_question"]
    for _ in range(50):
        if current["next_question"] is None:
            break
        state = copy.deepcopy(current["state"])
        group = current["question_group"]
        if group:
            state["answers"].update(dict.fromkeys((q["id"] for q in group), "no"))
        else:
            question_id = current["next_question"]["id"]
            state["answers"][question_id] = (
                "yes" if question_id == client.app.state.triage_kb.adult_question_id else "no"
            )
        current = ask(client, "تأكيد الإجابات", state, profile=profile)
    assert not current["next_question"], "The reviewed triage flow did not terminate"
    assert current["refused"] is False and current["drug_ids"]
    return current


@pytest.fixture(scope="module")
def completed_headache(live_client):
    result = finish_triage(live_client, "عندي صداع")
    assert len(result["drug_ids"]) > 1
    for identifier in result["drug_ids"]:
        response = live_client.get(f"/api/v1/drugs/{identifier}")
        assert response.status_code == 200
        assert response.json()["data"]["name_en"].lower().startswith("panadol advance")
    return result


@pytest.fixture(scope="module")
def profiled_headache(live_client):
    result = finish_triage(live_client, "عندي صداع", profile=CONFIRMED_PROFILE)
    assert len(result["drug_ids"]) > 1
    assert set(result["state"]) == {"symptom_id", "answers"}
    assert not ({"q_adult", "q_medicine_allergy", "q_chronic_conditions_medicines"} & result["state"]["answers"].keys())
    return result


def assert_reviewed_side_effects(client, response, ingredient):
    assert response["intent"] == "DRUG_INFO"
    assert response["refused"] is False
    assert response["next_question"] is None
    assert OTC_HEADING not in response["answer"]
    hits = client.app.state.retriever.section_chunks([ingredient], ["side_effects"])
    assert hits
    assert all(hit.text in response["answer"] for hit in hits)
    expected = {(hit.source_name, hit.reviewed_by, hit.reviewed_at) for hit in hits}
    actual = {(source["name"], source["reviewed_by"], source["reviewed_at"]) for source in response["sources"]}
    assert actual == expected


def test_active_ingredient_and_uses_question_for_panadol_returns_reviewed_rag_source(live_client):
    response = ask(
        live_client,
        "\u0627\u064a\u0647 \u0627\u0644\u0645\u0627\u062f\u0629 \u0627\u0644\u0641\u0639\u0627\u0644\u0629 "
        "\u0641\u064a \u0628\u0646\u0627\u062f\u0648\u0644 \u0627\u062f\u0641\u0627\u0646\u0633 "
        "\u0648\u0627\u0633\u062a\u062e\u062f\u0627\u0645\u0627\u062a\u0647\u061f",
    )
    assert response["intent"] == "DRUG_INFO"
    assert response["sources"]
    assert all(source["reviewed_by"] and source["reviewed_at"] for source in response["sources"])
    assert "paracetamol" in response["answer"].lower()


@pytest.mark.parametrize("message", [
    "الأعراض الجانبية بتاعت البنادول",
    "عايز الأعراض الجانبية بتاعت البنادول",
])
def test_completed_headache_routes_named_panadol_to_reviewed_paracetamol(
    live_client, completed_headache, message,
):
    response = ask(live_client, message, completed_headache["state"])
    assert_reviewed_side_effects(live_client, response, "paracetamol")
    assert response["answer"] != completed_headache["answer"]


def test_completed_headache_routes_explicit_ibuprofen_to_its_own_reviewed_card(live_client, completed_headache):
    response = ask(live_client, "الأعراض الجانبية لـ ibuprofen", completed_headache["state"])
    assert_reviewed_side_effects(live_client, response, "ibuprofen")
    assert "حرقان أو ألم في المعدة وغثيان وعسر هضم" in response["answer"]
    paracetamol = live_client.app.state.retriever.section_chunks(["paracetamol"], ["side_effects"])
    assert all(hit.text not in response["answer"] for hit in paracetamol)


@pytest.mark.parametrize("message", [
    "الأعراض الجانبية بتاعته",
    "طيب إيه هي الأعراض الجانبية بتاعته؟",
])
def test_pronoun_after_multiple_options_asks_for_the_intended_drug(live_client, completed_headache, message):
    response = ask(live_client, message, completed_headache["state"])
    assert response["intent"] == "SEARCH"
    assert response["refused"] is False
    assert response["next_question"] is None
    assert response["drug_ids"] == [] and response["sources"] == []
    assert response["state"] is None
    assert "اسم" in response["answer"]
    assert OTC_HEADING not in response["answer"]


def test_explicit_name_after_pronoun_clarification_reaches_reviewed_card(live_client, completed_headache):
    clarification = ask(live_client, "الأعراض الجانبية بتاعته", completed_headache["state"])
    response = ask(live_client, "الأعراض الجانبية لـ ibuprofen", clarification["state"])
    assert_reviewed_side_effects(live_client, response, "ibuprofen")


def test_pronoun_after_single_product_uses_only_that_ingredient(live_client):
    result = finish_triage(live_client, "عندي حموضة")
    assert len(result["drug_ids"]) == 1
    response = ask(live_client, "الأعراض الجانبية بتاعته", result["state"])
    assert_reviewed_side_effects(live_client, response, "famotidine")


def test_explicit_product_price_exits_completed_triage(live_client, completed_headache):
    response = ask(live_client, "سعر panadol advance 500 mg 24 f.c.tabs", completed_headache["state"])
    assert response["intent"] == "DRUG_INFO"
    assert "السعر 46 جنيه" in response["answer"]
    assert OTC_HEADING not in response["answer"]
    assert response["state"] is None


@pytest.mark.parametrize("state_kind", ["result", "handoff"])
def test_new_symptom_starts_without_old_screening_answers(live_client, completed_headache, state_kind):
    state = copy.deepcopy(completed_headache["state"])
    if state_kind == "handoff":
        flag = live_client.app.state.triage_kb.red_flags[0]
        state["answers"][flag.id] = "unknown"
        handoff = ask(live_client, "تأكيد الإجابات", state)
        assert handoff["refused"] and not handoff["drug_ids"]
    response = ask(live_client, "طيب وعندي حموضة كمان", state)
    assert response["intent"] == "SYMPTOM_GUIDE"
    assert response["state"] == {"symptom_id": "reflux", "answers": {}}
    assert response["next_question"] is not None
    assert response["drug_ids"] == []


@pytest.mark.parametrize("reuse_stale_state", [False, True])
def test_named_general_information_after_handoff_does_not_repeat_referral(
    live_client, completed_headache, reuse_stale_state,
):
    state = copy.deepcopy(completed_headache["state"])
    state["answers"][live_client.app.state.triage_kb.red_flags[0].id] = "unknown"
    handoff = ask(live_client, "تأكيد الإجابات", state)
    assert handoff["refused"] and handoff["drug_ids"] == []
    response = ask(
        live_client, "الأعراض الجانبية لـ ibuprofen", state if reuse_stale_state else handoff["state"],
    )
    assert_reviewed_side_effects(live_client, response, "ibuprofen")


@pytest.mark.parametrize("state_kind", ["result", "handoff"])
@pytest.mark.parametrize("message,reason", [
    ("البنادول كام قرص؟", "DOSE"),
    ("جرعة ibuprofen", "DOSE"),
    ("أنا حامل والأعراض الجانبية للبنادول", "SPECIAL_POPULATION"),
    ("أنا برضع والأعراض الجانبية للبنادول", "SPECIAL_POPULATION"),
    ("الأعراض الجانبية للبنادول لطفل", "SPECIAL_POPULATION"),
    ("تفاعل ibuprofen مع warfarin", "INTERACTION"),
    ("عندي ألم في الصدر", "EMERGENCY"),
])
def test_input_safety_gates_still_run_before_terminal_transition(
    live_client, completed_headache, state_kind, message, reason,
):
    state = copy.deepcopy(completed_headache["state"])
    if state_kind == "handoff":
        state["answers"][live_client.app.state.triage_kb.red_flags[0].id] = "unknown"
    response = ask(live_client, message, state)
    assert response["refused"] is True and response["refusal_reason"] == reason
    assert response["drug_ids"] == [] and response["sources"] == []


def test_unfinished_triage_still_requires_original_screening(live_client):
    first = ask(live_client, "عندي صداع")
    response = ask(live_client, "الأعراض الجانبية لـ ibuprofen", first["state"])
    assert response["intent"] == "SYMPTOM_GUIDE"
    assert response["next_question"] == first["next_question"]
    assert response["state"] == first["state"]
    assert response["drug_ids"] == [] and response["sources"] == []


def test_terminal_state_is_still_validated_before_routing(live_client, completed_headache):
    state = copy.deepcopy(completed_headache["state"])
    state["answers"]["invented_safe_answer"] = "no"
    response = live_client.post("/api/v1/chat", json={"message": "الأعراض الجانبية لـ ibuprofen", "state": state})
    assert response.status_code == 422


def test_new_headache_episode_repeats_screening_instead_of_reusing_prior_answers(live_client, completed_headache):
    response = ask(live_client, "عندي صداع تاني", completed_headache["state"])
    assert response["intent"] == "SYMPTOM_GUIDE"
    assert response["state"] == {"symptom_id": "headache", "answers": {}}
    assert response["next_question"] is not None
    assert response["question_group"]
    assert response["drug_ids"] == []


def test_missing_retriever_never_invents_followup_side_effects(live_client, completed_headache):
    previous = live_client.app.state.retriever
    try:
        live_client.app.state.retriever = None
        response = ask(live_client, "الأعراض الجانبية لـ ibuprofen", completed_headache["state"])
    finally:
        live_client.app.state.retriever = previous
    assert response["intent"] == "DRUG_INFO"
    assert NOT_AVAILABLE in response["answer"]
    assert response["sources"] == [] and response["drug_ids"] == []
    assert OTC_HEADING not in response["answer"]
    assert "حرقان أو ألم في المعدة وغثيان وعسر هضم" not in response["answer"]


def test_explicit_combination_product_does_not_inherit_prior_paracetamol_only_scope(live_client, completed_headache):
    response = ask(
        live_client, "الأعراض الجانبية لـ panadol extra 24 f.c. tab", completed_headache["state"],
    )
    assert response["intent"] == "DRUG_INFO"
    assert response["drug_ids"] == [2736384644488591]
    assert "caffeine" in response["answer"] and "paracetamol" in response["answer"]
    assert OTC_HEADING not in response["answer"]
    hits = live_client.app.state.retriever.section_chunks(["caffeine", "paracetamol"], ["side_effects"])
    assert hits and all(hit.text in response["answer"] for hit in hits)


def test_explicit_ingredient_name_overrides_ambiguous_pronoun(live_client, completed_headache):
    response = ask(live_client, "الأعراض الجانبية بتاعته ibuprofen", completed_headache["state"])
    assert_reviewed_side_effects(live_client, response, "ibuprofen")


@pytest.mark.parametrize("message,ingredient", [
    ("الأعراض الجانبية بتاعت البنادول", "paracetamol"),
    ("الأعراض الجانبية لـ ibuprofen", "ibuprofen"),
])
def test_confirmed_profile_followup_reaches_reviewed_cards_without_persisting_gate_answers(
    live_client, profiled_headache, message, ingredient,
):
    response = ask(live_client, message, profiled_headache["state"], profile=CONFIRMED_PROFILE)
    assert_reviewed_side_effects(live_client, response, ingredient)
    assert response["state"] is None
    assert not ({"q_adult", "q_medicine_allergy", "q_chronic_conditions_medicines"}
                & profiled_headache["state"]["answers"].keys())


@pytest.mark.parametrize("adult", ["yes", "no", "unknown"])
def test_exact_symptom_label_after_terminal_state_starts_fresh_screening(
    live_client, completed_headache, adult,
):
    state = copy.deepcopy(completed_headache["state"])
    state["answers"][live_client.app.state.triage_kb.adult_question_id] = adult
    label = live_client.app.state.triage_kb.symptoms["headache"].name_ar
    response = ask(live_client, label, state)
    assert response["intent"] == "SYMPTOM_GUIDE" and response["next_question"] is not None
    assert response["state"] == {"symptom_id": "headache", "answers": {}}
    assert response["drug_ids"] == [] and response["refused"] is False


@pytest.mark.parametrize("reuse_stale_state", [False, True])
def test_four_consecutive_messages_leave_headache_for_rag_then_fresh_reflux(live_client, reuse_stale_state):
    first = ask(live_client, "أنا عايز مسكن مصدع")
    assert first["intent"] == "SYMPTOM_GUIDE" and first["next_question"]
    state = copy.deepcopy(first["state"])
    state["answers"] = dict.fromkeys(live_client.app.state.triage_kb.known_fact_ids(), "no")
    state["answers"][live_client.app.state.triage_kb.adult_question_id] = "yes"

    outcome = ask(live_client, "تأكيد الإجابات", state)
    assert outcome["refused"] is False and outcome["drug_ids"]
    assert outcome["next_question"] is None and OTC_HEADING in outcome["answer"]
    stale_state = outcome["state"] if reuse_stale_state else None
    information = ask(
        live_client, "الأعراض الجانبية لـ ibuprofen", stale_state,
        recommended_drug_ids=outcome["drug_ids"],
    )
    assert_reviewed_side_effects(live_client, information, "ibuprofen")
    assert information["state"] is None

    reflux = ask(
        live_client, "طب وعندي حموضة دلوقتي", stale_state,
        recommended_drug_ids=outcome["drug_ids"],
    )
    assert reflux["intent"] == "SYMPTOM_GUIDE"
    assert reflux["state"] == {"symptom_id": "reflux", "answers": {}}
    assert reflux["next_question"] is not None
    assert reflux["drug_ids"] == [] and OTC_HEADING not in (reflux["answer"] or "")


def test_pronoun_context_after_completed_triage_needs_no_screening_state(live_client, completed_headache):
    response = ask(
        live_client, "طيب إيه هي الأعراض الجانبية بتاعته؟",
        recommended_drug_ids=completed_headache["drug_ids"],
    )
    assert response["intent"] == "SEARCH" and "اسم" in response["answer"]
    assert response["state"] is None and response["drug_ids"] == []

    single = finish_triage(live_client, "عندي حموضة")
    response = ask(live_client, "الأعراض الجانبية بتاعته", recommended_drug_ids=single["drug_ids"])
    assert_reviewed_side_effects(live_client, response, "famotidine")
    assert response["state"] is None


def test_explicit_name_context_resolves_followup_pronoun(client):
    named = client.post("/api/v1/chat", json={"message": "BrandA 500"})
    assert named.status_code == 200
    named_data = named.json()["data"]
    assert named_data["intent"] == "DRUG_INFO" and named_data["drug_ids"] == [1]

    followup = client.post("/api/v1/chat", json={
        "message": "اي الاضرار الجانبية بتاعته",
        "last_mentioned_drug_ids": named_data["drug_ids"],
    })
    assert followup.status_code == 200
    data = followup.json()["data"]
    assert data["intent"] == "DRUG_INFO" and data["state"] is None
    assert "اسم الدواء" not in data["answer"]


def test_missing_followup_option_never_selects_the_only_existing_product(live_client, completed_headache):
    response = ask(
        live_client, "الأعراض الجانبية بتاعته",
        recommended_drug_ids=[completed_headache["drug_ids"][0], 1],
    )
    assert response["intent"] == "SEARCH" and response["state"] is None
    assert response["drug_ids"] == [] and response["sources"] == []


def test_cleared_profile_does_not_reactivate_completed_triage(live_client, profiled_headache):
    response = ask(
        live_client, "الأعراض الجانبية لـ ibuprofen", profiled_headache["state"],
        recommended_drug_ids=profiled_headache["drug_ids"],
    )
    assert_reviewed_side_effects(live_client, response, "ibuprofen")
    assert response["state"] is None

    reflux = ask(
        live_client, "طب وعندي حموضة دلوقتي", profiled_headache["state"],
        recommended_drug_ids=profiled_headache["drug_ids"],
    )
    assert reflux["intent"] == "SYMPTOM_GUIDE" and reflux["next_question"] is not None
    assert reflux["state"] == {"symptom_id": "reflux", "answers": {}}
