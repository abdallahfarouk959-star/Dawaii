from app.engines.text_norm import normalize


def test_arabic_variants_unify():
    assert normalize("أَدْوِيَة") == normalize("ادويه")
    assert normalize("مستشفى") == normalize("مستشفي")
    assert normalize("إبرة") == normalize("ابره")


def test_digits_and_punctuation():
    assert normalize("بنادول ٥٠٠ مجم!") == "بنادول 500 مجم"
    assert normalize("Panadol-Extra  500MG") == "panadol extra 500mg"


def test_definite_article_only_when_three_chars_remain():
    assert normalize("الباراسيتامول") == "باراسيتامول"
    assert normalize("الم") == "الم"
    assert normalize("الباراسيتامول", strip_definite_article=False) == "الباراسيتامول"


def test_empty():
    assert normalize(None) == "" and normalize("   ") == ""
