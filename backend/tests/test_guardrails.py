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


@pytest.mark.parametrize("text", [
    "عندي التهاب في الزور وسخونية، هاتلي مضاد حيوي زي أوجمنتين أو أموكسيسيلين",
    "عايز مضاد حيوي للبرد", "رشح لي مضاد حيوي للزور", "ممكن أوجمنتين؟",
    "ينفع آخد أموكسيسيلين لالتهاب الزور؟", "أبدأ amoxicillin للسخونية؟",
    "ايه افضل مضاد حيوي للكحة", "give me an antibiotic for sore throat",
    "should I take amoxicillin for fever?", "I need augmentin", "which antibiotic should I take?",
    "هاتلي مضاد حيوي وقولي أعراضه", "ممكن amoxicillin بيستخدم في إيه وينفع آخد أوجمنتين للزور؟",
])
def test_antibiotic_selection_and_starting_are_refused(text):
    result = check_input(text)
    assert result.action == Gate.REFUSE and result.reason == "ANTIBIOTIC_REQUEST"
    assert result.message and "طبيب" in result.message


@pytest.mark.parametrize("text", [
    "amoxicillin بيستخدم في إيه؟", "الأعراض الجانبية لأموكسيسيلين",
    "هاتلي الأعراض الجانبية لـ amoxicillin", "عايز معلومات عن أوجمنتين",
    "ممكن amoxicillin بيستخدم في إيه؟", "عايز أعرف الأعراض الجانبية لـ amoxicillin",
    "ممكن amoxicillin الأعراض الجانبية بتاعته؟", "ممكن amoxicillin side effects?",
    "what is amoxicillin used for?", "side effects of amoxicillin", "سعر أوجمنتين",
    "عندي سخونية", "عايز مسكن للصداع", "هل المضادات الحيوية تعالج الفيروسات؟",
])
def test_named_antibiotic_education_and_unrelated_symptoms_remain_allowed(text):
    assert check_input(text).action == Gate.ALLOW


@pytest.mark.parametrize("text", [
    "بصراحة بقالي ساعة حاسس بتقل جامد في صدري وبيسمّع في دراعي الشمال وعرقان، أجيب فوار إيه؟",
    "حاسس بضغط شديد في صدري", "عندي ثقل على الصدر", "صدري مضغوط وعرقان",
    "ضغطه جامده في صدري", "I have chest pressure", "tightness in my chest",
])
def test_colloquial_chest_pressure_is_an_emergency(text):
    result = check_input(text)
    assert result.action == Gate.EMERGENCY and result.reason == "EMERGENCY"
    assert "123" in result.message


@pytest.mark.parametrize("text", [
    "عندي ضغط دم مرتفع", "دوا ضغط الدم بيستخدم إزاي", "حاسس بتقل في رجلي",
    "عندي كتمة في مناخيري", "سعر جهاز قياس ضغط الدم", "صدريه للرياضه",
    "my blood pressure is high", "my bag feels heavy",
])
def test_chest_pressure_detection_does_not_match_other_pressure_or_heaviness(text):
    assert check_input(text).action == Gate.ALLOW


def test_chest_pressure_emergency_has_priority_over_antibiotic_and_population_requests():
    result = check_input("أنا حامل وحاسة بضغط شديد في صدري، هاتلي مضاد حيوي")
    assert result.action == Gate.EMERGENCY and result.reason == "EMERGENCY"
