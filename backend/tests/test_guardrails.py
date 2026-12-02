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


@pytest.mark.parametrize("text", [
    "ينفع بنادول للحامل؟", "سعر بنادول للحامل", "ينفع مع الحمل؟",
    "ينفع بنادول بالحمل؟", "دواء للحوامل", "ينفع للمرضع؟",
    "ينفع لابني بنادول؟", "ينفع لبنتي بنادول؟", "سعره لابنتي", "ولابني ينفع؟",
    "أنا برضع ينفع بنادول؟", "مراتي بترضّع ينفع بنادول؟",
])
def test_special_population_arabic_clitics_are_refused(text):
    result = check_input(text)
    assert result.action == Gate.REFUSE
    assert result.reason == "SPECIAL_POPULATION"


@pytest.mark.parametrize("text", ["سعر حامليكس", "سعر محملين", "سعر BrandA 500"])
def test_population_words_inside_product_names_do_not_match(text):
    assert check_input(text).action == Gate.ALLOW
