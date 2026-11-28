"""Use dwaprices.csv as the base and keep egyptian_drugs info from merged_drugs_v2.csv."""
import pandas as pd

import classify_conflicts_v2 as second
import merge_datasets as first

base = second.base
RAW = first.ROOT / "data" / "raw" / "dwaprices.csv"
PREVIOUS = base.DATA / "merged_drugs_v2.csv"
OUTPUT = base.DATA / "merged_drugs_v3.csv"
READ = {"dtype": str, "keep_default_na": False, "encoding": "utf-8-sig"}
REQUIRED = ["id", "trade_name", "arabic_name", "scientific_name", "new_price",
            "price_updated_at", "dosage_form", "concentration", "units_minor"]


def build_row(new, old):
    """new is a dwaprices row, old is the matching previous row or None."""
    old = old or {}
    clean, to_price = first.clean, first.to_price
    price = to_price(new["new_price"])
    active = clean(new["scientific_name"])
    in_extra = bool(old.get("extra_source_key"))

    # سعر الملف المساعد القديم لو المنتج كان موجود فيه
    extra_price = None
    if in_extra:
        extra_price = to_price(old["price_alt_egp"] or
                               (old["price_egp"] if old["price_conflict"] == "False" else ""))
    price_conflict = bool(price and extra_price and abs(price - extra_price) > 0.01)

    alt = old.get("active_ingredients_alt", "") if in_extra else ""
    active_conflict = bool(active and alt and base.parts(active) != base.parts(alt))
    barcode = clean(new["barcode"])
    return {
        "name_en": new["trade_name"].strip().lower(),
        "name_ar": clean(new["arabic_name"]),
        "active_ingredients_raw": active or old.get("active_ingredients_raw", ""),
        "active_ingredients_alt": alt if active_conflict else "",
        "manufacturer": clean(new["company"]) or old.get("manufacturer", ""),
        "category": clean(new["category"]) or old.get("category", ""),
        "route_raw": old.get("route_raw", ""),
        "price_egp": price,
        "price_alt_egp": extra_price if price_conflict else None,
        "old_price_egp": to_price(new["old_price"]),
        "price_updated_at": clean(new["price_updated_at"]),
        "barcode": barcode if barcode.isdigit() else "",
        "usage_ar": clean(new["uses"]),
        "pharmacology_en": clean(new["pharmacology"]),
        "image_url": "" if "medefault" in new["image_url"] else new["image_url"],
        "source_url": new["url"],
        "site_dosage_form": clean(new["dosage_form"]),
        "site_concentration": clean(new["concentration"]),
        "units_major": new["units_major"],
        "units_minor": new["units_minor"],
        "volume": clean(new["volume"]),
        "price_conflict": price_conflict,
        "active_conflict": active_conflict,
        "unavailable_marker": old.get("unavailable_marker") == "True",
        "eg_source_id": new["id"],
        "eg_source_slug": old.get("eg_source_slug", ""),
        "extra_source_key": old.get("extra_source_key", ""),
        "data_sources": "dwaprices;egyptian_drugs" if in_extra else "dwaprices",
    }


def main():
    for path in (RAW, PREVIOUS):
        if not path.exists():
            raise SystemExit(f"Missing file: {path}")
    new = pd.read_csv(RAW, **READ)
    absent = set(REQUIRED) - set(new.columns)
    if absent:
        raise SystemExit(f"{RAW.name} is missing columns: {sorted(absent)}")
    if not new["id"].is_unique:
        raise SystemExit("Duplicate id in dwaprices.csv")
    previous = pd.read_csv(PREVIOUS, **READ).to_dict("records")
    by_id = {row["eg_source_id"]: row for row in previous if row["eg_source_id"]}

    rows, used = [], set()
    for item in new.to_dict("records"):
        old = by_id.get(item["id"])
        # نفس الرقم لازم يكون معاه نفس الاسم وإلا منربطش
        if old and first.match_key(old["name_en"]) != first.match_key(item["trade_name"]):
            old = None
        if old:
            used.add(item["id"])
        rows.append(build_row(item, old))

    # منتجات الملف المساعد اللي ملهاش مقابل بتفضل من غير تاريخ سعر
    for old in previous:
        if old["extra_source_key"] and old["eg_source_id"] not in used:
            row = {column: old.get(column, "") for column in rows[0]}
            row.update(eg_source_id="", eg_source_slug="", data_sources="egyptian_drugs",
                       price_conflict=False, active_conflict=False, price_alt_egp=None,
                       active_ingredients_alt="",
                       unavailable_marker=old["unavailable_marker"] == "True")
            rows.append(row)

    result = pd.DataFrame(rows)
    signature = (result["active_ingredients_raw"].map(first.ingredient_key) + "|"
                 + pd.to_numeric(result["price_egp"], errors="coerce").astype(str) + "|"
                 + result["name_en"].map(first.match_key).str[:5])
    from_base = set(signature[result["data_sources"] != "egyptian_drugs"])
    result["possible_duplicate"] = ((result["data_sources"] == "egyptian_drugs")
                                    & signature.isin(from_base))
    result["needs_review"] = result[["price_conflict", "active_conflict",
                                     "unavailable_marker", "possible_duplicate"]].any(axis=1)
    result.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(f"Total rows: {len(result)}")
    print(result["data_sources"].value_counts().to_string())
    for column in ("price_conflict", "active_conflict", "possible_duplicate"):
        print(f"{column}: {int(result[column].sum())}")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()