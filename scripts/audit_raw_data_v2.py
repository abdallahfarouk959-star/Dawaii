"""Audit raw drug CSV files. Read-only: never changes data/raw."""
from pathlib import Path

import pandas as pd

# المسارات محسوبة من مكان السكريبت علشان يشتغل من أي فولدر
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REPORT = ROOT / "data" / "processed" / "audit_report.csv"
FILES = ["eg_drugs.csv", "egyptian_drugs.csv"]

# قيم شكلها مليانة بس هي فعليا فاضية
PLACEHOLDERS = {".", "-", "nan", "null", "none", "n/a", "unknown"}


def audit_file(path):
    # بنقرا كل حاجة كنص علشان مفيش قيمة تتغير لوحدها
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    print(f"\n=== {path.name}: {len(df)} rows, {len(df.columns)} columns")
    print(f"Full duplicate rows: {df.duplicated().sum()}")
    rows = []
    for column in df.columns:
        values = df[column].str.strip()
        empty = int((values == "").sum())
        fake = int(values.str.lower().isin(PLACEHOLDERS).sum())
        missing_pct = round((empty + fake) / max(len(df), 1) * 100, 1)
        print(f"{column}: empty={empty} placeholder={fake} missing={missing_pct}%")
        rows.append({"file": path.name, "column": column, "empty": empty,
                     "placeholder": fake, "missing_pct": missing_pct})

    # فحص الأسعار الغريبة
    for column in ("price", "price_egp"):
        if column in df.columns:
            price = pd.to_numeric(df[column], errors="coerce")
            print(f"Price check: invalid={price.isna().sum()} zero={(price == 0).sum()} "
                  f"negative={(price < 0).sum()} above_5000={(price > 5000).sum()}")
    return rows


def main():
    report = []
    for name in FILES:
        path = RAW / name
        if not path.exists():
            print(f"Missing file: {path}")
            continue
        report.extend(audit_file(path))
    if not report:
        raise SystemExit("No input files found.")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(report).to_csv(REPORT, index=False, encoding="utf-8-sig")
    print(f"\nReport saved: {REPORT}")


if __name__ == "__main__":
    main()