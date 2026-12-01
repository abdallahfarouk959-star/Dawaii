import pytest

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


def brand_variants():
    return Matcher([
        (1, normalize("panadol joint"), normalize("بنادول جوينت"), "paracetamol", True, False, False),
        (2, normalize("panadol advance 500 mg 24 f.c.tabs"), normalize("بنادول ادفانس 500 مجم 24 قرص"),
         "paracetamol", True, False, True),
        (3, normalize("panadol advance 500 mg 48 f.c.tabs"), normalize("بنادول ادفانس 500 مجم 48 قرص"),
         "paracetamol", True, False, False),
    ])


@pytest.mark.parametrize("query,matched_on", [
    ("panadol advance 500 mg 24 f.c.tabs", "name_en"),
    ("بنادول ادفانس 500 مجم 24 قرص", "name_ar"),
])
def test_complete_name_exact_match_beats_shorter_cleaner_brand_variant(query, matched_on):
    result = brand_variants().search(query)
    assert result.items[0].drug_id == 2
    assert result.items[0].score == 100 and result.items[0].matched_on == matched_on
    assert result.confident
    assert all(item.score < 100 for item in result.items[1:])


@pytest.mark.parametrize("query", ["panadol", "بنادول"])
def test_brand_only_query_keeps_variants_as_uncertain_suggestions(query):
    result = brand_variants().search(query)
    assert {item.drug_id for item in result.items} == {1, 2, 3}
    assert not result.confident
    assert result.did_you_mean_id == result.items[0].drug_id
    assert all(item.score < 90 for item in result.items)


@pytest.mark.parametrize("query", ["panadol advance", "بنادول ادفانس"])
def test_multi_token_prefix_preserves_existing_confident_prefix_scores(query):
    result = brand_variants().search(query)
    assert result.items[0].score == 95 and result.confident
    assert {item.drug_id for item in result.items if item.score >= 90} == {2, 3}


def test_complete_single_word_product_name_retains_exact_confidence():
    matcher = Matcher([
        (1, normalize("panadol"), None, "paracetamol"),
        (2, normalize("panadol 500 mg"), None, "paracetamol"),
    ])
    result = matcher.search("panadol")
    assert result.items[0].drug_id == 1 and result.items[0].score == 100 and result.confident
    assert all(item.score < 90 for item in result.items[1:])
