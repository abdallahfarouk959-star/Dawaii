"""Build data/processed/dawai_clean.csv: strength, form, release, pack, equivalence key."""
import hashlib
import re
from decimal import Decimal

import pandas as pd

import classify_conflicts_v2 as second

base = second.base
DATA = base.DATA
INPUT = DATA / "merged_drugs_v2.csv"
CONFLICTS = DATA / "conflicts_classified_v2.csv"
OUTPUT = DATA / "dawai_clean.csv"

# الترتيب مهم: الأشكال الأكثر تحديدا الأول
FORMS = [
    ("SUPPOSITORY", r"\bsupp"),
    ("SUSPENSION", r"\bsusp"),
    ("SYRUP", r"\bsyrup|\bsyp\b"),
    ("DROPS", r"\bdrops?\b"),
    ("SPRAY", r"\bspray"),
    ("INJECTION", r"\bamp|\bvials?\b|\binj|syringe|\bpen\b|infusion|\binf\.|cartridge"),
    ("CREAM", r"\bcream"),
    ("OINTMENT", r"\boint"),
    ("GEL", r"(?<!soft)(?<!soft )gel\b(?!\s*caps?)"),
    ("LOTION", r"\blotion"),
    ("SHAMPOO", r"shampoo"),
    ("SACHET", r"sachet"),
    ("CAPSULE", r"caps?\b|capsules?|caplets?(?!\w)|softgel"),
    ("TABLET", r"tabs?\b|tablets?|caplets?|f\.?c\.?t"),
]
# أنواع أقراص مختلفة مينفعش تتخلط بالقرص العادي
VARIANTS = [
    ("ORODISPERSIBLE", r"\bodt\b|oro.?dis|orally dis|dispers"),
    ("CHEWABLE", r"chew"),
    ("SUBLINGUAL", r"sublingual|\bs\.?l\.? tab"),
    ("EFFERVESCENT", r"\beff\b|\beff\.|efferv"),
    ("LOZENGE", r"lozenge"),
]
EXTENDED = (r"\b(xr|sr|mr|cr|er|xl|la|retard|depot|extended|prolonged|sustained|modified|"
            r"controlled)\b|(?<![a-z])[xsmce]\. ?r\b|(?<![a-z])[xc]\. ?l\b|"
            r"\b(ext|sust|slow)\.? ?rel|\d(xr|sr|mr)\b|\bexten[dt]|\bex\.? ?r\.|"
            r"\bcontr?\.? ?r|dual.?rel")
DELAYED = r"\b(dr|ec)\b|d\.r\.|e\.c\.|enteric|delayed|gastro.?resist"
COSMETIC = (r"skin|hair|cosmetic|sun ?(block|screen|protect)|massage|moistur|soap|shampoo|"
            r"lip |tooth|mouth ?wash|anti.?aging|whitening|lightening|deodorant|acne care")
# أملاح معتمدة للدمج (محتاجة موافقة التيم)
SALTS = {r"\bmetformin (hydrochloride|hcl)\b": "metformin"}
SUPPLEMENT = (r"supplement|vitamin|tonic|immun|slimming|weight|nutrition|herbal|collagen|"
              r"probiotic|memory|men.?s health|for men|sweetener")
NUMBER = r"\d+(?:[.,]\d+)*"
UNIT = r"(?:mg|mcg|µg|ug|gm|g|i\.?u\.?|%)"
STRENGTH = re.compile(
    rf"(?<![\w.])((?:{NUMBER}\s*{UNIT}?\s*[/+]\s*)*{NUMBER}\s*{UNIT})(?![a-z])"
    rf"(\s*/\s*(?:{NUMBER}\s*)?(?:ml|gm|g)(?![a-z]))?")
COUNT = re.compile(
    r"(\d+)\s*(?:(?:f\.?c\.?|s\.?r\.?|x\.?r\.?|ext\.?|rel\.?|hard|soft|gelatin|chewable|chew\.?|"
    r"eff\.?|extended|release|film|coated|c\.|oral|vaginal|sublingual|scored|e\.?c\.?|i\.?m\.?|i\.?v\.?|s\.?c\.?|prefilled)[\s./]*)*"
    r"(?:tabs?|tablets?|caps?|capsules?|caplets?|sachets?|amps?|ampoules?|vials?|supp\w*|"
    r"lozenges?|syringes?|cartridges?)(?![a-z])")


def to_number(text, unit):
    # في وحدات IU النقطة أو الفاصلة بتبقى فاصل آلاف
    if unit.startswith("i") and re.fullmatch(r"\d{1,3}([.,]\d{3})+", text):
        text = re.sub(r"[.,]", "", text)
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", text):
        text = text.replace(",", "")
    if text.count(".") + text.count(",") > 1:
        return None
    return Decimal(text.replace(",", "."))


def canonical(value, unit):
    unit = unit.replace(".", "")
    factor = {"g": 1000, "gm": 1000, "mcg": Decimal("0.001"),
              "ug": Decimal("0.001"), "µg": Decimal("0.001")}
    if unit in factor:
        value, unit = value * factor[unit], "mg"
    return f"{value.normalize():f}{unit}"


def ingredients_of(text):
    text = text.lower()
    for pattern, replacement in SALTS.items():
        text = re.sub(pattern, replacement, text)
    return sorted(base.parts(text))


def parse_strength(name):
    """Return (display, list of canonical values, denominator). Ambiguous gives empty."""
    matches = list(STRENGTH.finditer(name))
    # وزن العبوة (50 gm) مش تركيز لو فيه تركيز تاني في الاسم
    if len(matches) > 1 and "%" in matches[0].group(0):
        matches = [m for m in matches if not re.search(r"\d\s*gm?$", m.group(0))]
    if len(matches) != 1:
        return "", [], ""
    body, per = matches[0].group(1), matches[0].group(2) or ""
    pieces = [re.fullmatch(rf"\s*({NUMBER})\s*({UNIT})?\s*", p) for p in re.split(r"[/+]", body)]
    if not all(pieces):
        return "", [], ""
    # الوحدة الأخيرة بتتطبق على اللي قبلها زي 50/25mg
    values, unit = [], ""
    for piece in reversed(pieces):
        unit = piece.group(2) or unit
        number = to_number(piece.group(1), unit)
        if number is None or number == 0:
            return "", [], ""
        values.insert(0, canonical(number, unit))
    denominator = re.sub(r"[\s/]", "", per).replace("gm", "g")
    if denominator in ("ml", "g"):
        denominator = "1" + denominator
    return matches[0].group(0).strip(), values, denominator


def first_match(table, text):
    return next((label for label, pattern in table if re.search(pattern, text)), "")


def parse_route(name, form, route_raw):
    found = [label for label, pattern in (
        ("EYE", r"\beye|ophth"), ("EAR", r"\bear\b"), ("NASAL", r"nasal|\bnose"),
        ("VAGINAL", r"vag"), ("RECTAL", r"rectal|enema"),
        ("IM", r"\bi\.? ?m\b"), ("IV", r"\bi\.? ?v\b"), ("SC", r"\bs\.? ?c\b"))
        if re.search(pattern, name)]
    if found:
        return "+".join(found)
    if form in ("TABLET", "CAPSULE", "SYRUP", "SUSPENSION", "SACHET"):
        return "ORAL"
    if form in ("CREAM", "OINTMENT", "GEL", "LOTION", "SHAMPOO"):
        return "TOPICAL"
    return {"EYE": "EYE", "EAR": "EAR", "ORAL.LIQUID": "ORAL"}.get(route_raw, "")


def product_type(category, name):
    text = f"{category} ".lower()
    if re.search(r"\bmilk\b", f"{text} {name}"):
        return "NUTRITION"
    if re.search(COSMETIC, text):
        return "COSMETIC"
    if re.search(SUPPLEMENT, text):
        return "SUPPLEMENT"
    return "MEDICINE" if category else "UNKNOWN"


def clean_row(row):
    name = row["name_en"].lower()
    form = first_match(FORMS, name)
    variant = first_match(VARIANTS, name)
    if not form and variant:
        form = "TABLET"
    solid = form in ("TABLET", "CAPSULE")
    if re.search(EXTENDED, name):
        release = "EXTENDED"
    # أي ذكر لكلمة release من غير نوع معروف يفضل غير محدد
    elif re.search(DELAYED, name) or re.search(r"release|\brel\.", name) or not solid:
        release = "UNSPECIFIED"
    else:
        release = "IMMEDIATE"
    display, values, denominator = parse_strength(name)
    # شراب أو معلق من غير "لكل كام مل" تركيزه غير واضح
    if form in ("SYRUP", "SUSPENSION") and values and not denominator and "%" not in values[0]:
        values = []
    ingredients = ingredients_of(row["active_ingredients_raw"])
    other = row["active_ingredients_alt"]
    conflict = (row["active_conflict"] == "True" and not row["resolved"]
                and ingredients != ingredients_of(other))
    ordered = [p for p in row["active_ingredients_raw"].split("+") if p.strip()]
    combo = len(ordered) > 1
    unmapped = False
    if combo and len(values) == len(ordered):
        # ترتيب المواد مش مضمون إنه نفس ترتيب التركيزات
        unmapped = len(set(values)) > 1
        strength_key = "" if unmapped else "each=" + values[0]
    elif not combo and len(values) == 1:
        strength_key = values[0]
    else:
        strength_key = ""
    count = COUNT.search(name)
    pack = int(count.group(1)) if count and 0 < int(count.group(1)) <= 1000 else None
    price = float(row["price_egp"]) if row["price_egp"] else None
    kind = product_type(row["category"], name)
    route = parse_route(name, form, row["route_raw"])

    # أول سبب يمنع المنتج من المثائل
    checks = [
        ("NOT_MEDICINE", kind != "MEDICINE"),
        ("UNAVAILABLE_MARKER", row["unavailable_marker"] == "True"),
        ("ACTIVE_CONFLICT", conflict),
        ("POSSIBLE_DUPLICATE", row["possible_duplicate"] == "True"),
        ("NO_INGREDIENT", not ingredients),
        ("NO_FORM", not form),
        ("COMBO_STRENGTH_UNMAPPED", unmapped),
        ("NO_STRENGTH", not strength_key),
        ("NO_ROUTE", not route),
        ("NO_RELEASE", solid and release == "UNSPECIFIED"),
    ]
    status = next((reason for reason, failed in checks if failed), "OK")
    key = ""
    if status == "OK":
        key = "|".join(["+".join(ingredients), strength_key, denominator,
                        form, variant, release, route])
    source = row["eg_source_id"] and f"eg:{row['eg_source_id']}" or f"x:{row['extra_source_key']}"
    return {
        "product_id": hashlib.sha1(source.encode("utf-8")).hexdigest()[:16],
        "product_type": kind,
        "active_ingredient_key": "+".join(ingredients),
        "strength_display": display,
        "strength_key": strength_key,
        "strength_denominator": denominator,
        "dosage_form": form or "OTHER",
        "form_variant": variant,
        "release_type": release,
        "release_assumed": release == "IMMEDIATE",
        "route": route,
        "pack_size": pack,
        "unit_price_egp": round(price / pack, 2) if price and pack else None,
        "price_missing": price is None,
        "equivalence_status": status,
        "equivalence_key": key,
    }


def main():
    for path in (INPUT, CONFLICTS):
        if not path.exists():
            raise SystemExit(f"Missing file: {path}")
    read = {"dtype": str, "keep_default_na": False, "encoding": "utf-8-sig"}
    df = pd.read_csv(INPUT, **read)
    checked = pd.read_csv(CONFLICTS, **read)
    ids = ["eg_source_id", "extra_source_key"]
    good = set(map(tuple, checked.loc[checked["safe_for_alternatives"] == "True", ids].values))
    df["resolved"] = [pair in good for pair in map(tuple, df[ids].values)]
    extra = pd.DataFrame([clean_row(row) for row in df.to_dict("records")])
    result = pd.concat([df.drop(columns="resolved"), extra], axis=1)
    if not result["product_id"].is_unique:
        raise SystemExit("Duplicate product_id found.")
    # قرص من غير علامة وفيه نسخة ممتدة بنفس المادة والتركيز يتمنع من المثائل
    same = result["active_ingredient_key"] + "|" + result["strength_key"] + "|" + result["dosage_form"]
    extended = set(same[result["release_type"] == "EXTENDED"])
    result["release_risk"] = result["release_assumed"] & same.isin(extended)
    blocked = result["release_risk"] & (result["equivalence_status"] == "OK")
    result.loc[blocked, "equivalence_status"] = "RELEASE_RISK"
    result.loc[blocked, "equivalence_key"] = ""
    result.to_csv(OUTPUT, index=False, encoding="utf-8-sig")

    print(f"Rows: {len(result)}")
    for column in ("product_type", "equivalence_status", "release_type"):
        print(f"\n{result[column].value_counts().to_string()}")
    keys = result.loc[result["equivalence_key"] != "", "equivalence_key"]
    print(f"\nGradeable: {len(keys)}")
    print(f"With at least one equivalent: {int(keys.duplicated(keep=False).sum())}")
    print(f"Pack size found: {result['pack_size'].notna().mean():.1%}")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()