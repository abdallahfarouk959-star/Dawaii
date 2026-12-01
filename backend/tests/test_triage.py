from app.chat.triage.fsm import next_step
from app.chat.triage.kb import load_kb
from tests.conftest import FIXTURES


def test_only_reviewed_and_valid_entries_load(kb):
    assert set(kb.questions) == {"gate_other", "fact_a", "fact_b"}
    assert set(kb.rules) == {"ingredient_x", "ingredient_y"}  # z: not OTC, w: unknown question
    assert set(kb.symptoms) == {"test_symptom"}
    assert kb.symptoms["test_symptom"].candidates == ("ingredient_x", "ingredient_y")
    assert any("not reviewed" in w for w in kb.warnings)
    assert not kb.has_unreviewed


def test_unreviewed_loads_only_when_explicitly_allowed():
    kb = load_kb(FIXTURES, FIXTURES / "otc_ingredients.csv", allow_unreviewed=True)
    assert "unreviewed_q" in kb.questions and kb.has_unreviewed


def test_invalid_candidate_blocks_entire_symptom_path(kb):
    assert "ingredient_x" in kb.rules
    assert "ingredient_z" not in kb.rules
    assert "invalid_candidate_symptom" not in kb.symptoms
    assert next_step(kb, "invalid_candidate_symptom", {}).kind == "UNAVAILABLE"
    assert any(
        warning == "symptom invalid_candidate_symptom: dropped (invalid or unreviewed candidate)"
        for warning in kb.warnings
    )


def test_empty_kb_is_unavailable(tmp_path):
    kb = load_kb(tmp_path, tmp_path / "none.csv")
    assert not kb.available


def test_flow_asks_red_flags_then_gates_then_facts(kb):
    s = "test_symptom"
    assert next_step(kb, s, {}).question.id == "rf_one"
    assert next_step(kb, s, {"rf_one": "no"}).question.id == "gate_other"
    assert next_step(kb, s, {"rf_one": "no", "gate_other": "no"}).question.id == "fact_a"


def test_red_flag_yes_is_emergency_and_unknown_is_handoff(kb):
    assert next_step(kb, "test_symptom", {"rf_one": "yes"}).kind == "EMERGENCY"
    assert next_step(kb, "test_symptom", {"rf_one": "unknown"}).kind == "HANDOFF"


def test_gate_handoff(kb):
    step = next_step(kb, "test_symptom", {"rf_one": "no", "gate_other": "yes"})
    assert step.kind == "HANDOFF" and step.reason == "GATE:gate_other"


def test_rule_excludes_and_unknown_fails_closed(kb):
    base = {"rf_one": "no", "gate_other": "no"}
    yes = next_step(kb, "test_symptom", {**base, "fact_a": "yes"})
    assert yes.kind == "RESULT" and yes.eligible == ["ingredient_y"]
    assert yes.excluded == [("ingredient_x", "سبب تجريبي")]
    no = next_step(kb, "test_symptom", {**base, "fact_a": "no"})
    assert no.eligible == ["ingredient_x", "ingredient_y"]
    unk = next_step(kb, "test_symptom", {**base, "fact_a": "unknown"})
    assert unk.eligible == ["ingredient_y"] and unk.excluded == [("ingredient_x", "UNKNOWN_FACT")]


def test_unknown_symptom_is_unavailable(kb):
    assert next_step(kb, "nope", {}).kind == "UNAVAILABLE"
