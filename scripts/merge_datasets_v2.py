"""Merge the two raw drug files into data/processed/merged_drugs.csv."""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAIN_FILE = ROOT / "data" / "raw" / "eg_drugs.csv"
EXTRA_FILE = ROOT / "data" / "raw" / "egyptian_drugs.csv"
OUTPUT = ROOT / "data" / "processed" / "merged_drugs_v2.csv"

MISSING = {"", ".", "-", "nan", "null", "none", "n/a", "unknown"}


def read_raw(path, required):
    if not path.exists():
        raise SystemExit(f"Missing file: {path}")
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    absent = set(required) - set(df.columns)
    if absent:
        raise SystemExit(f"{path.name} is missing columns: {sorted(absent)}")
    df = df.apply(lambda column: column.str.strip())
    return df.drop_duplicates()


def clean(value):
    # أي قيمة وهمية بتتحول لفاضي
    if pd.isna(value) or str(value).strip().lower() in MISSING:
        return ""
    return str(value).strip()


def match_key(name):
    # توحيد كتابة الاسم مع الحفاظ على الأرقام والتركيز
    # علامة (N/A) مش جزء من اسم المنتج
    text = name.lower().replace("(n/a)", "")
    text = re.sub(r"tablets?|tabs?\b", "tab", text)
    text = re.sub(r"capsules?|caps?\b", "cap", text)
    return re.sub(r"[^a-z0-9%./+]|\.(?!\d)|(?<!\d)\.", "", text)


def ingredient_key(value):
    parts = [re.sub(r"[^a-z0-9]", "", part) for part in value.lower().split("+")]
    return "+".join(sorted(part for part in parts if part))


def to_price(value):
    # السعر الفاضي أو الصفر يفضل null
    number = pd.to_numeric(value, errors="coerce")
    if pd.isna(number) or number <= 0:
        return None
    return round(float(number), 2)


def merge_row(row):
    def first(main_column, extra_column):
        return clean(row.get(main_column)) or clean(row.get(extra_column))

    main_price = to_price(row.get("price"))
    extra_price = to_price(row.get("price_egp"))
    main_active = clean(row.get("active"))
    extra_active = clean(row.get("scientific_name"))
    name_en = first("name", "commercial_name_en")

    price_conflict = (main_price is not None and extra_price is not None
                      and abs(main_price - extra_price) > 0.01)
    active_conflict = bool(main_active and extra_active
                           and ingredient_key(main_active) != ingredient_key(extra_active))
    unavailable_marker = bool(re.search(
        r"\(n/a\)|cancel|discontinu|illegal",
        f"{name_en} {clean(row.get('commercial_name_en'))}", re.I))
    sources = {"both": "eg_drugs;egyptian_drugs", "left_only": "eg_drugs",
               "right_only": "egyptian_drugs"}

    return {
        "name_en": name_en,
        "name_ar": first("arabic", "commercial_name_ar"),
        "active_ingredients_raw": main_active or extra_active,
        "active_ingredients_alt": extra_active if active_conflict else "",
        "manufacturer": first("company", "manufacturer"),
        "category": first("description", "drug_class"),
        "route_raw": clean(row.get("route")),
        "price_egp": main_price if main_price is not None else extra_price,
        "price_alt_egp": extra_price if price_conflict else None,
        "old_price_egp": to_price(row.get("oldprice")),
        "barcode": clean(row.get("barcode")) if row.get("barcode_valid") == "1" else "",
        "usage_ar": clean(row.get("uses")),
        "price_conflict": price_conflict,
        "active_conflict": active_conflict,
        "unavailable_marker": unavailable_marker,
        "eg_source_id": clean(row.get("id")),
        "eg_source_slug": clean(row.get("slug")),
        "extra_source_key": (f"{row.get('commercial_name_en')}#{int(row['occurrence'])}"
                             if clean(row.get("commercial_name_en")) else ""),
        "data_sources": sources[row["_merge"]],
    }


def main():
    main_df = read_raw(MAIN_FILE, ["name", "arabic", "active", "company", "price"])
    extra_df = read_raw(EXTRA_FILE, ["commercial_name_en", "scientific_name", "price_egp"])

    main_df["key"] = main_df["name"].map(match_key)
    extra_df["key"] = extra_df["commercial_name_en"].map(match_key)
    # الترقيم بيمنع إن الأسماء المكررة تتضرب في بعض
    for df in (main_df, extra_df):
        df["occurrence"] = df.groupby("key").cumcount()

    joined = main_df.merge(extra_df, on=["key", "occurrence"], how="outer", indicator=True)
    joined["_merge"] = joined["_merge"].astype(str)
    records = joined.astype(object).where(joined.notna(), "").to_dict("records")
    result = pd.DataFrame([merge_row(row) for row in records])

    # تعليم المنتجات اللي ممكن تكون متكررة بكتابة مختلفة (مراجعة فقط، من غير حذف)
    signature = (result["active_ingredients_raw"].map(ingredient_key) + "|"
                 + result["price_egp"].astype(str) + "|"
                 + result["name_en"].map(match_key).str[:5])
    from_main = set(signature[result["data_sources"] == "eg_drugs"])
    result["possible_duplicate"] = ((result["data_sources"] == "egyptian_drugs")
                                    & signature.isin(from_main))
    result["needs_review"] = result[["price_conflict", "active_conflict",
                                     "unavailable_marker", "possible_duplicate"]].any(axis=1)

    result = result.sort_values(["name_en", "data_sources"], kind="stable")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT, index=False, encoding="utf-8-sig")

    print(f"Total rows: {len(result)}")
    print(result["data_sources"].value_counts().to_string())
    for column in ("price_conflict", "active_conflict", "unavailable_marker",
                   "possible_duplicate", "needs_review"):
        print(f"{column}: {int(result[column].sum())}")
    for column in ("active_ingredients_raw", "manufacturer", "category", "usage_ar"):
        print(f"{column} filled: {(result[column] != '').mean():.1%}")
    print(f"price_egp filled: {result['price_egp'].notna().mean():.1%}")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()