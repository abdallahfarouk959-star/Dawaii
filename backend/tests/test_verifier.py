from app.chat.composer import build_answer
from app.chat.verifier import Fact, Sentence, verify

FACTS = [Fact("name", "Panadol 500 mg"), Fact("price", "السعر 32 جنيه")]


def test_grounded_sentence_passes():
    ok, errs = verify([Sentence("Panadol 500 mg", ("name",)), Sentence("السعر 32 جنيه", ("price",))], FACTS)
    assert ok and not errs


def test_invented_number_name_or_missing_citation_fails():
    assert not verify([Sentence("السعر 40 جنيه", ("price",))], FACTS)[0]
    assert not verify([Sentence("Brufen 500 mg", ("name",))], FACTS)[0]
    assert not verify([Sentence("السعر 32 جنيه", ())], FACTS)[0]
    assert not verify([Sentence("السعر 32 جنيه", ("nope",))], FACTS)[0]


def test_bad_composer_falls_back_to_facts():
    class Bad:
        def compose(self, facts):
            return [Sentence("السعر 99 جنيه", ("price",))]

    assert build_answer(FACTS, Bad()) == "Panadol 500 mg\nالسعر 32 جنيه"


def test_composer_exception_falls_back():
    class Boom:
        def compose(self, facts):
            raise RuntimeError("provider down")

    assert "السعر 32" in build_answer(FACTS, Boom())
