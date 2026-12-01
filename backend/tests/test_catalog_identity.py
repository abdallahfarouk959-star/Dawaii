from copy import deepcopy

import pytest

from app.catalog_identity import catalog_name_key, confirmed_duplicate_aliases


def _row(drug_id=1, **overrides):
    row = {
        "id": drug_id, "product_id": f"product-{drug_id}",
        "name_en": "Abrammune 50 mg 10 caps", "product_type": "MEDICINE",
        "active_ingredient_key": "cyclosporin", "strength_key": "50mg",
        "strength_denominator": None, "dosage_form": "CAPSULE", "form_variant": None,
        "route": "ORAL", "release_type": "IMMEDIATE", "manufacturer": "Amoun",
        "pack_size": 10, "volume": None, "units_major": None, "units_minor": None,
        "barcode": None, "in_core": True, "possible_duplicate": False,
        "data_sources": "dwaprices",
    }
    row.update(overrides)
    return row


def test_confirmed_alias_is_deterministic_idempotent_and_keeps_input_rows():
    primary = _row()
    legacy = _row(2, name_en="ABRAMMUNE 50 MG 10 CAPS.(N/A YET)",
                  manufacturer="AMOUN", data_sources="egyptian_drugs", possible_duplicate=True)
    rows = [legacy, primary]
    before = deepcopy(rows)
    expected = [{"duplicate_drug_id": 2, "canonical_drug_id": 1, "reason": "EXACT_PRODUCT_IDENTITY"}]
    assert confirmed_duplicate_aliases(rows) == expected
    assert confirmed_duplicate_aliases(list(reversed(rows))) == expected
    assert confirmed_duplicate_aliases(rows) == expected
    assert rows == before


@pytest.mark.parametrize("change", [
    {"name_en": "Abrammune Plus 50 mg 10 caps"},
    {"name_en": "Abrammune 25 mg 10 caps", "strength_key": "25mg"},
    {"name_en": "Abrammune 50 mg 20 caps", "pack_size": 20},
    {"manufacturer": "Different Pharma"},
    {"manufacturer": "A moun"},
    {"active_ingredient_key": "anotheringredient"},
    {"strength_key": "25mg"},
    {"strength_denominator": "5ml"},
    {"dosage_form": "SYRUP"},
    {"form_variant": "SOFTGEL"},
    {"route": "RECTAL"},
    {"release_type": "EXTENDED"},
    {"pack_size": 20},
    {"volume": "100 ml"},
    {"barcode": "6221234567890"},
])
def test_identity_differences_are_never_hidden(change):
    assert confirmed_duplicate_aliases([_row(), _row(2, **change)]) == []


def test_price_image_description_and_possible_flag_do_not_prove_identity():
    a = _row(image_url="https://example.test/shared.webp", usage_ar="same", price_egp=44)
    b = _row(2, name_en="Different brand 50 mg 10 caps", possible_duplicate=True,
             image_url=a["image_url"], usage_ar="same", price_egp=44)
    assert confirmed_duplicate_aliases([a, b]) == []


def test_missing_package_data_requires_explicit_review_without_identity_conflicts():
    a = _row(pack_size=None, units_major=1, units_minor=1, dosage_form="SYRUP", release_type="UNSPECIFIED",
             name_en="Abrammune 50mg/ml syrup", strength_denominator="1ml")
    b = _row(2, pack_size=None, dosage_form="SYRUP", release_type="UNSPECIFIED",
             name_en="ABRAMMUNE 50MG/ML SYRUP(N/A YET)", strength_denominator="1ml",
             data_sources="egyptian_drugs")
    review = [{"duplicate_product_id": b["product_id"], "canonical_product_id": a["product_id"],
               "reason": "REVIEWED_SOURCE_ALIAS"}]
    assert confirmed_duplicate_aliases([a, b]) == []
    assert confirmed_duplicate_aliases([a, b], review) == [
        {"duplicate_drug_id": 2, "canonical_drug_id": 1, "reason": "REVIEWED_SOURCE_ALIAS"}
    ]
    b["strength_denominator"] = "5ml"
    with pytest.raises(ValueError, match="conflicting product identity"):
        confirmed_duplicate_aliases([a, b], review)


def test_known_pack_size_allows_missing_unit_breakdown_but_rejects_known_conflicts():
    canonical = _row(units_major=1, units_minor=10)
    legacy = _row(2, data_sources="egyptian_drugs")
    assert confirmed_duplicate_aliases([canonical, legacy]) == [
        {"duplicate_drug_id": 2, "canonical_drug_id": 1, "reason": "EXACT_PRODUCT_IDENTITY"}
    ]
    conflicting = _row(3, units_major=2, units_minor=5)
    # The incomplete legacy record cannot connect two different known packages.
    assert confirmed_duplicate_aliases([canonical, legacy, conflicting]) == []


def test_available_record_wins_even_if_unavailable_record_has_more_metadata():
    unavailable = _row(unavailable=True, image_url="image", usage_ar="description",
                       data_sources="dwaprices", price_updated_at="2026-12-01")
    available = _row(2, unavailable=False, data_sources="egyptian_drugs")
    assert confirmed_duplicate_aliases([unavailable, available]) == [
        {"duplicate_drug_id": 1, "canonical_drug_id": 2, "reason": "EXACT_PRODUCT_IDENTITY"}
    ]


@pytest.mark.parametrize("change", [{"pack_size": 20}, {"volume": "100ml"}, {"units_minor": 20}])
def test_review_does_not_override_known_package_conflicts(change):
    canonical = _row(units_major=1, units_minor=10, volume="50ml")
    legacy = _row(2, units_major=1, units_minor=10, volume="50ml")
    legacy.update(change)
    with pytest.raises(ValueError, match="conflicting product identity"):
        confirmed_duplicate_aliases([canonical, legacy], [{
            "duplicate_product_id": legacy["product_id"],
            "canonical_product_id": canonical["product_id"],
            "reason": "REVIEW_CANNOT_OVERRIDE_CONFLICT",
        }])


def test_all_flagged_group_still_keeps_one_canonical_and_isolated_flag_is_visible():
    rows = [_row(possible_duplicate=True), _row(2, possible_duplicate=True),
            _row(3, name_en="Separate product", possible_duplicate=True)]
    aliases = confirmed_duplicate_aliases(rows)
    assert len(aliases) == 1
    assert aliases[0]["duplicate_drug_id"] == 2
    assert aliases[0]["canonical_drug_id"] == 1


def test_name_key_preserves_meaningful_modifiers_decimal_units_and_non_latin_letters():
    assert catalog_name_key("Drug 50mg 10 caps.(N/A YET)") == catalog_name_key("drug 50 mg 10 caps")
    assert catalog_name_key("Drug (Plus) 50mg") != catalog_name_key("Drug 50mg")
    assert catalog_name_key("Drug 0.5mg") != catalog_name_key("Drug 05mg")
    assert catalog_name_key("Drug 50mg/ml") != catalog_name_key("Drug 50mg/5ml")
    assert catalog_name_key("Drug 50µg") != catalog_name_key("Drug 50mg")
    assert catalog_name_key("دواء أول 50mg") != catalog_name_key("دواء ثان 50mg")


def test_review_cannot_create_cycle_or_hide_its_own_canonical():
    rows = [_row(), _row(2)]
    with pytest.raises(ValueError, match="itself a duplicate"):
        confirmed_duplicate_aliases(rows, [{
            "duplicate_product_id": "product-1", "canonical_product_id": "product-2", "reason": "bad",
        }])
