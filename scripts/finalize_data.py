"""Final pass: search names, price flags, safe fixes and release checks -> dawai_final.csv"""
import re

import pandas as pd

from build_clean_data import DATA

INPUT = DATA / "dawai_clean_v2.csv"
OUTPUT = DATA / "dawai_final.csv"
STALE_BEFORE = "2025-01-01"
DISPLAY_FORMS = [("PATCH", r"patch"), ("INHALER", r"inhal|haler|diskus|aerosol"),
                 ("SOLUTION", r"solution|\bsoln?\b|\bsol\."), ("POWDER", r"powder"),
                 ("SOAP", r"\bsoap\b"), ("WASH", r"\bwash\b|douche|cleanser"),
                 ("INJECTION", r"penfill|\bpens?\b")]
LETTERS = str.maketrans("أإآىةؤئ٠١٢٣٤٥٦٧٨٩", "ااايهوي0123456789")


def search_name(text):
    # نفس قواعد البحث لازم تتطبق على كلام المستخدم
    text = str(text).lower().translate(LETTERS)
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    text = re.sub(r"[^\w%.]+|(?<!\d)\.|\.(?!\d)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def block(df, mask, reason):
    mask = mask & (df["equivalence_key"] != "")
    df.loc[mask, "equivalence_status"] = reason
    df.loc[mask, "equivalence_key"] = ""
    return int(mask.sum())


def main():
    if not INPUT.exists():
        raise SystemExit(f"Missing file: {INPUT}")
    df = pd.read_csv(INPUT, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df["search_name_en"] = df["name_en"].map(search_name)
    df["search_name_ar"] = df["name_ar"].map(search_name)

    # شكل للعرض فقط للمنتجات اللي شكلها غير محدد
    for label, pattern in DISPLAY_FORMS:
        mask = (df["dosage_form"] == "OTHER") & df["name_en"].str.contains(pattern, regex=True)
        df.loc[mask, "dosage_form"] = label

    # لبوس مؤكد إنه شرجي من الملف المساعد
    fix = ((df["equivalence_status"] == "NO_ROUTE") & (df["dosage_form"] == "SUPPOSITORY")
           & (df["route_raw"] == "RECTAL") & (df["strength_key"] != ""))
    df.loc[fix, "route"] = "RECTAL"
    df.loc[fix, "equivalence_status"] = "OK"
    parts = ["active_ingredient_key", "strength_key", "strength_denominator",
             "dosage_form", "form_variant", "release_type", "route"]
    df.loc[fix, "equivalence_key"] = df.loc[fix, parts].agg("|".join, axis=1)

    # اسم فيه plus ومادة واحدة معناه غالبا مادة ناقصة
    plus = (df["name_en"].str.contains(r"\bplus\b|\bcomp\b", regex=True)
            & ~df["active_ingredient_key"].str.contains("+", regex=False))
    blocked_plus = block(df, plus, "NAME_SUGGESTS_COMBO")

    # عبوات زي 20*6 معناها 120 وحدة
    multi = df["name_en"].str.extract(r"(\d+)\s*[*x]\s*(\d+)\s*(?:f\.?c\.? ?)?(?:tab|cap|sachet|amp|vial)")
    total = pd.to_numeric(multi[0], errors="coerce") * pd.to_numeric(multi[1], errors="coerce")
    price = pd.to_numeric(df["price_egp"], errors="coerce")
    pack = pd.to_numeric(df["pack_size"], errors="coerce")
    pack = total.where(total.notna(), pack)
    df["pack_size"] = pack.astype("Int64")
    df["unit_price_egp"] = (price / pack).round(2)

    # الأساس: سعر الوحدة للأقراص والحقن، وسعر المللي أو الجرام للباقي
    counted = df["dosage_form"].isin(["TABLET", "CAPSULE", "SUPPOSITORY", "SACHET", "INJECTION"])
    single = df["dosage_form"].eq("INJECTION") & pack.isna() & df["units_minor"].isin(["", "1"])
    volume = df["volume"].str.lower().str.extract(r"^\s*([\d.]+)\s*(ml|gm|g)\s*$")
    amount = pd.to_numeric(volume[0], errors="coerce")
    # عبوات زي 10 x 0.5 ml حجمها الكلي مش واضح فمنقارنش
    amount = amount.mask(df["name_en"].str.contains(r"\d+\s*[x*]\s*[\d.]+\s*ml", regex=True))
    compare = (price / pack.where(~single, 1)).where(counted, price / amount)
    unit = volume[1].replace("gm", "g")
    df["compare_basis"] = ("PER_" + unit.str.upper()).where(~counted, "PER_UNIT")
    df.loc[compare.isna(), "compare_basis"] = ""
    grouped = df["equivalence_key"] != ""
    median = compare[grouped].groupby(df.loc[grouped, "equivalence_key"]).transform("median")
    size = compare[grouped].groupby(df.loc[grouped, "equivalence_key"]).transform("count")
    ratio = compare[grouped] / median
    df["price_outlier"] = False
    df.loc[grouped, "price_outlier"] = (size >= 3) & ((ratio > 5) | (ratio < 0.2))
    df["price_stale"] = ~(df["price_updated_at"] >= STALE_BEFORE)
    df["compare_price_egp"] = compare.round(2)
    # التوفير يتعرض بس لو المقارنة ليها أساس
    df["savings_allowed"] = ((df["equivalence_key"] != "") & compare.notna()
                             & ~df["price_outlier"].astype(bool)
                             & (df["price_conflict"] != "True"))

    # فحوصات لازم تنجح قبل ما الملف يتكتب
    keyed = df[df["equivalence_key"] != ""]
    checks = {
        "unique product_id": df["product_id"].is_unique,
        "every product has a name": (df["name_en"] != "").all(),
        "no zero or negative price": not (price <= 0).any(),
        "only medicines are graded": (keyed["product_type"] == "MEDICINE").all(),
        "graded rows are complete": (keyed[["active_ingredient_key", "strength_key",
                                            "route"]] != "").all().all(),
        "one release type per group": (keyed.groupby("equivalence_key")["release_type"]
                                       .nunique() <= 1).all(),
        "savings only with a comparison basis":
            (df.loc[df["savings_allowed"], "compare_basis"] != "").all(),
        "no patches graded": not keyed["name_en"].str.contains("patch").any(),
        "no unavailable products graded": not (keyed["unavailable_marker"] == "True").any(),
    }
    failed = [name for name, passed in checks.items() if not passed]
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {name}")
    if failed:
        raise SystemExit(f"Release checks failed: {failed}")

    df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    keys = keyed["equivalence_key"]
    print(f"\nRows: {len(df)}")
    print(f"Gradeable: {len(keys)}")
    print(f"With at least one equivalent: {int(keys.duplicated(keep=False).sum())}")
    print(f"Fixed rectal route: {int(fix.sum())}")
    print(f"Blocked (name suggests combo): {blocked_plus}")
    print(f"Price outliers: {int(df['price_outlier'].sum())}")
    print(f"Stale or undated prices: {int(df['price_stale'].sum())}")
    print(f"Savings allowed: {int(df['savings_allowed'].sum())}")
    print(f"Other form left: {int((df['dosage_form'] == 'OTHER').sum())}")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()