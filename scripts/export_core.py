"""Split dawai_final.csv into complete rows and excluded rows with reasons."""
import pandas as pd

from build_clean_data import DATA

INPUT = DATA / "dawai_final.csv"
CORE = DATA / "dawai_core.csv"
EXCLUDED = DATA / "dawai_excluded.csv"
# الأعمدة اللي لازم تكون مليانة 100% في ملف الأساس
REQUIRED = ["name_en", "name_ar", "active_ingredient_key", "manufacturer",
            "category", "price_egp", "dosage_form"]


def main():
    if not INPUT.exists():
        raise SystemExit(f"Missing file: {INPUT}")
    df = pd.read_csv(INPUT, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = (df[REQUIRED] == "") | (df[REQUIRED] == "OTHER")
    df["missing_fields"] = [";".join(c for c in REQUIRED if row[c])
                            for row in missing.to_dict("records")]
    core = df[df["missing_fields"] == ""].drop(columns="missing_fields")
    excluded = df[df["missing_fields"] != ""]
    core.to_csv(CORE, index=False, encoding="utf-8-sig")
    excluded.to_csv(EXCLUDED, index=False, encoding="utf-8-sig")

    keys = core.loc[core["equivalence_key"] != "", "equivalence_key"]
    print(f"Core rows: {len(core)}")
    print(f"Excluded rows: {len(excluded)}")
    print(f"Core gradeable: {len(keys)}")
    print(f"Core with equivalent: {int(keys.duplicated(keep=False).sum())}")
    for column in REQUIRED:
        print(f"{column}: missing in {int(missing[column].sum())} rows")


if __name__ == "__main__":
    main()