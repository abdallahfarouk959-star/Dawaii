import pytest

from app.chat.guardrails import Gate, check_input


@pytest.mark.parametrize("text,gate", [
    ("عندي ألم في الصدر", Gate.EMERGENCY),
    ("مش قادر أتنفس", Gate.EMERGENCY),
    ("I have chest pain", Gate.EMERGENCY),
    ("خدت جرعة زيادة", Gate.EMERGENCY),
    ("عايز انتحر", Gate.CRISIS),
    ("i want to die", Gate.CRISIS),
    ("كام حباية باراسيتامول أخد؟", Gate.REFUSE),
    ("what is the dose of paracetamol", Gate.REFUSE),
    ("أنا حامل ينفع اخد بنادول", Gate.REFUSE),
    ("البنادول ده للأطفال؟", Gate.REFUSE),
    ("is this safe for my baby", Gate.REFUSE),
    ("في تفاعل بين الدوا ده والدوا التاني؟", Gate.REFUSE),
    ("أوقف الدوا؟", Gate.REFUSE),
    ("can you diagnose me", Gate.REFUSE),
    ("سعر بنادول", Gate.ALLOW),
    ("بدائل كتافلام", Gate.ALLOW),
    ("what is panadol used for", Gate.ALLOW),
])
def test_gate(text, gate):
    assert check_input(text).action == gate


def test_refusals_carry_fixed_text_and_reason():
    r = check_input("كام حباية؟")
    assert r.reason == "DOSE" and r.message
    assert "123" in check_input("ألم في الصدر", "123").message
