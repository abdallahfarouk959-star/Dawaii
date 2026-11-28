from app.engines.matcher import Matcher
from app.engines.text_norm import normalize


def build():
    return Matcher([
        (1, normalize("panadol 500 mg"), normalize("بنادول ٥٠٠"), "paracetamol"),
        (2, normalize("cataflam 50 mg"), None, "diclofenac"),
        (3, normalize("panadol extra"), None, "paracetamol+caffeine"),
    ])


def test_exact_and_prefix_beat_fuzzy():
    r = build().search("cataflam 50 mg")
    assert r.items[0].drug_id == 2 and r.items[0].score == 100 and r.confident
    assert {m.drug_id for m in build().search("panadol").items} >= {1, 3}


def test_arabic_and_english_find_the_same_drug():
    assert build().search("بنادول").items[0].drug_id == 1


def test_typo_is_found():
    assert build().search("panadool").items[0].drug_id in {1, 3}
    assert build().search("pandol").items[0].drug_id in {1, 3}


def test_short_query_returns_nothing():
    assert build().search("p").items == []


def test_uncertain_match_offers_did_you_mean():
    r = build().search("catafel 50")
    assert r.items and (r.did_you_mean_id == 2 or r.confident)
