"""Follow-up fillers never become an invented drug identity."""

import pytest

from app.chat.guardrails import Gate, check_input
from app.chat.language import canonical_catalog_query, colloquial_drug_query


@pytest.mark.parametrize("message,expected", [
    ("عايز الأعراض الجانبية بتاعت البنادول", "بنادول"),
    ("الأعراض الجانبية لـ ibuprofen", "ibuprofen"),
    ("أضرار ibuprofen", "ibuprofen"),
    ("الاضرار الجانبية لـ ibuprofen", "ibuprofen"),
    ("طيب سعر panadol advance 500", "panadol advance 500"),
    ("سعر كذا", "كذا"),
    ("طيب إيه هي الأعراض الجانبية بتاعته؟", ""),
    ("طيب اي هيا الاعراض الجانبية بتاعته", ""),
    ("الأعراض الجانبية بتاعتها", ""),
    ("سعره كام", ""),
    ("what are the side effects of ibuprofen", "ibuprofen"),
])
def test_followup_query_keeps_only_explicit_name_tokens(message, expected):
    assert colloquial_drug_query(message) == expected


def test_name_alias_is_bounded_and_preserves_product_qualifiers():
    assert canonical_catalog_query("بنادول اكسترا 500") == "بانادول اكسترا 500"
    assert canonical_catalog_query("بانادول ادفانس") == "بانادول ادفانس"
    assert canonical_catalog_query("ibuprofen") == "ibuprofen"
    assert canonical_catalog_query("بنادولي") == "بنادولي"
    assert canonical_catalog_query("") == ""


@pytest.mark.parametrize("name", ["للبنادول", "لبنادول", "للبانادول", "لبانادول"])
def test_attached_preposition_is_expanded_only_for_the_explicit_known_name(name):
    query = colloquial_drug_query(f"الأعراض الجانبية {name} ادفانس 500")
    assert canonical_catalog_query(query) == "بانادول ادفانس 500"
    assert canonical_catalog_query(name + "ي") == name + "ي"


@pytest.mark.parametrize("name", ["باندول", "للباندول", "لباندول"])
def test_colloquial_panadol_spelling_is_bounded_to_catalog_alias(name):
    assert canonical_catalog_query(colloquial_drug_query(f"أضرار {name}")) == "بانادول"


@pytest.mark.parametrize("message,reason", [
    ("جرعة البنادول", "DOSE"),
    ("ينفع بنادول للحامل", "SPECIAL_POPULATION"),
    ("ينفع لابني بنادول", "SPECIAL_POPULATION"),
    ("ينفع اخد بنادول مع دواء", "INTERACTION"),
])
def test_original_followup_is_still_checked_by_the_input_gate(message, reason):
    gate = check_input(message)
    assert gate.action == Gate.REFUSE
    assert gate.reason == reason
