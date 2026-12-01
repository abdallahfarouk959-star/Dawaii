"""Pure-function tests for the EDA list extractors (no PDFs needed)."""

import pytest

from scripts.eda.age import parse_age
from scripts.eda.dnc import _section_of
from scripts.eda.dnc_match import category_ok, dnc_ingredients
from scripts.eda.match_db import (
    brand_ok,
    form_relation,
    ingredient_match,
    strength_relation,
    strength_set,
)
from scripts.eda.otc import form_group, norm_strength, release_hint, split_ingredients


@pytest.mark.parametrize("text,adult,min_age,max_age", [
    ("Relief of heartburn in adults ≥ 18 years.", True, 18, None),
    ("As in insert leaflet in adults and children 12 years of age and over", True, 12, None),
    ("As in insert leaflet in adults and adolescents over 15 years of age.", True, 15, None),
    ("Treatment of alopecia androgenetica in men aged 18 – 65 years", True, 18, 65),
    ("As in insert leaflet in children aged 6 months of age to 12 years of age", False, 0.5, 12),
    ("Short term treatment in pediatrics ≥ 6 months of age for short term", False, 0.5, None),
    ("Treat symptoms of reflux disease in adults", True, None, None),
])
def test_age_parse(text, adult, min_age, max_age):
    a = parse_age(text)
    assert a.adult_ok is adult
    assert a.min_age_years == min_age
    assert a.max_age_years == max_age


def test_age_weight_duration_sex_and_leaflet():
    a = parse_age("for adults and adolescents ≥ 40 Kg body weight (12 years of age and above) not exceeding 3 days")
    assert a.weight_min_kg == 40 and a.min_age_years == 12 and a.max_duration_days == 3
    assert parse_age("in men aged 18 – 65 years").sex_restriction == "MALE_ONLY"
    assert parse_age("As in insert leaflet in adults").as_in_leaflet is True


def test_unclear_and_arabic_rows_are_flagged_not_guessed():
    assert "AGE_GROUP_UNCLEAR" in parse_age("Relief of symptoms from 2 years of age.").flags
    ar = parse_age("\u0639\u0644\u0627\u062c \u0627\u0644\u0639\u062f\u0648\u0649")  # Arabic only
    assert "ARABIC_ONLY_INDICATION" in ar.flags
    assert "ADULT_NO_AGE_STATED" in parse_age("for adults").flags


def test_otc_field_helpers():
    assert form_group("Film Coated Tablets") == "TABLET"
    assert form_group("Oro-dispersible Film") == "FILM"
    assert form_group("Topical Gel") == "TOPICAL"
    assert release_hint("Delayed Release Enteric Coated Tablets") == "DELAYED"
    assert release_hint("Modified release capsules") == "EXTENDED"
    assert norm_strength("0.02 gm") == "0.02g"
    names, flags = split_ingredients(
        "Aluminum Hydroxide 460 mg equivalent to Aluminum Oxide 230 mg /Magnesium Hydroxide 400 mg")
    assert names == ["aluminum hydroxide", "magnesium hydroxide"] and "ACTIVE_COMPLEX" in flags
    assert split_ingredients("Herbal Medication") == ([], ["HERBAL_NO_INGREDIENT"])


def test_strength_relations_units_and_percent():
    assert strength_relation("667 mg / ml", "667gm/l", "duphalac 667gm/l syrup 200ml") == "EQUAL"
    assert strength_relation("1 mg / ml", "0.1%", "otrivin 0.1% adult nasal drops") == "EQUAL"
    assert strength_relation("500 mg", "1000 mg", "") == "DIFFERENT"
    assert strength_relation("50 mcg", "0.05%", "ticanase 0.05% nasal spray 12 gm") == "UNKNOWN"
    assert strength_relation("500 mg", "", "brand 20 tabs") == "UNKNOWN"
    assert strength_set("pack 355ml") == set()  # pack volumes never count as strength


def test_matching_helpers():
    assert brand_ok("Gaviscon Double Action Liquid", "gaviscon double action 24 sachets")
    assert not brand_ok("Perloc 20 mg", "mylocid 20 mg")
    assert ingredient_match(["sodium hydrogen carbonate", "calcium carbonate"], "calciumcarbonate+sodiumbicarbonate")
    assert ingredient_match(["hyoscine - n - butyl bromide"], "hyoscinnbutylbromid")
    assert not ingredient_match(["ibuprofen"], "ibuprofen+paracetamol")  # different product
    assert form_relation("TABLET", "SUPPOSITORY") == "CONFLICT"
    assert form_relation("TABLET", "TABLET") == "OK"
    assert form_relation("TABLET", "OTHER") == "UNKNOWN"


def test_dnc_helpers():
    names, combo = dnc_ingredients("Alendronate alone or in combination")
    assert names == ["alendronate"] and combo
    assert dnc_ingredients("Carbidopa / Levodopa")[0] == ["carbidopa", "levodopa"]
    assert _section_of("Enteric Coated Tablets").startswith("Enteric")
    xr = {
        "name_en": "metformin 1000 xr tab", "site_dosage_form": "",
        "dosage_form": "TABLET", "release_type": "IMMEDIATE",
    }
    plain = {
        "name_en": "metformin 500 tab", "site_dosage_form": "",
        "dosage_form": "TABLET", "release_type": "IMMEDIATE",
    }
    assert category_ok("MODIFIED_RELEASE", xr)[0] and not category_ok("MODIFIED_RELEASE", plain)[0]
    assert category_ok("IRRITANT", plain)[0]
