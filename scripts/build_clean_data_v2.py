"""Build dawai_clean_v2.csv from merged_drugs_v3.csv. Use --rxnorm to check conflicts online."""
import re

import build_clean_data as old

base = old.base
base.INPUT = base.DATA / "merged_drugs_v3.csv"
base.OUTPUT = base.DATA / "conflicts_classified_v3.csv"
old.INPUT = base.INPUT
old.CONFLICTS = base.OUTPUT
old.OUTPUT = base.DATA / "dawai_clean_v2.csv"

SITE_FORMS = {"tablet": "TABLET", "capsule": "CAPSULE", "cream": "CREAM", "vial": "INJECTION",
              "ampoule": "INJECTION", "syrup": "SYRUP", "gel": "GEL", "sachet": "SACHET",
              "drops": "DROPS", "spray": "SPRAY", "lotion": "LOTION", "shampoo": "SHAMPOO",
              "suspension": "SUSPENSION", "ointment": "OINTMENT", "suppository": "SUPPOSITORY"}
WEIGHED = {"CREAM", "GEL", "OINTMENT", "LOTION", "SHAMPOO", "SPRAY", "DROPS"}
original_clean_row = old.clean_row
original_first_match = old.first_match
site = {"form": ""}


def first_match(table, text):
    found = original_first_match(table, text)
    # شكل الموقع بيملا الفاضي بس، والاسم له الأولوية
    if not found and table is old.FORMS:
        # اللصقات والبودرة الموقع بيصنفها غلط ساعات
        if "patch" in text:
            return ""
        if re.search(r"powder|\bpd\b|\bpd\.", text) and site["form"] != "INJECTION":
            return ""
        return site["form"]
    return found


def clean_row(row):
    site["form"] = SITE_FORMS.get(row["site_dosage_form"].lower(), "")
    result = original_clean_row(row)

    # لو تركيز الاسم مخالف لعمود الموقع المنتج يتمنع من المثائل
    named = old.parse_strength(row["name_en"].lower())[1]
    listed = old.parse_strength("x " + row["site_concentration"].lower())[1]
    if result["equivalence_status"] == "OK" and named and listed and named != listed:
        result["equivalence_status"] = "STRENGTH_CONFLICT"
        result["equivalence_key"] = ""

    # وزن العبوة في الكريمات والجل مش تركيز
    weight = re.fullmatch(r"[\d.,]+\s*gm?", result["strength_display"])
    if weight and result["dosage_form"] in WEIGHED:
        result.update(strength_display="", strength_key="", equivalence_key="")
        if result["equivalence_status"] == "OK":
            result["equivalence_status"] = "NO_STRENGTH"

    # اللصقة مينفعش تتقارن بجل أو كريم
    if "patch" in row["name_en"].lower():
        result.update(dosage_form="OTHER", equivalence_key="")
        if result["equivalence_status"] == "OK":
            result["equivalence_status"] = "NO_FORM"

    units = row["units_minor"]
    if (not result["pack_size"] and result["dosage_form"] in ("TABLET", "CAPSULE")
            and units.isdigit() and int(units) > 1):
        result["pack_size"] = int(units)
        if row["price_egp"]:
            result["unit_price_egp"] = round(float(row["price_egp"]) / int(units), 2)
    return result


old.first_match = first_match
old.clean_row = clean_row

if __name__ == "__main__":
    base.main()
    old.main()