"""Extract the official EDA lists into DRAFT CSVs for pharmacist review.

  python -m scripts.extract_eda_lists --eda-dir ../data/raw/eda \
      --core ../data/raw/dawai_core.csv --excluded ../data/raw/dawai_excluded.csv \
      --out ../data/raw/eda/draft

Needs pdfplumber (pip install -r requirements-data.txt). Nothing here is loaded into the app: every
row is PRELIMINARY until a named pharmacist signs it off (docs/DATA_SOURCES.md)."""

import argparse
import collections
import csv
import sys
from pathlib import Path

from scripts.eda import dnc, dnc_match, high_alert, match_db, otc


def read_db(core: Path, excluded: Path | None) -> list[dict]:
    rows: list[dict] = []
    for path, in_core in ((core, True), (excluded, False)):
        if path and path.exists():
            with path.open(encoding="utf-8-sig", newline="") as fh:
                for r in csv.DictReader(fh):
                    r["_in_core"] = in_core
                    rows.append(r)
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:  # BOM so Excel shows Arabic correctly
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eda-dir", type=Path, default=Path("../data/raw/eda"))
    ap.add_argument("--core", type=Path, default=Path("../data/raw/dawai_core.csv"))
    ap.add_argument("--excluded", type=Path, default=Path("../data/raw/dawai_excluded.csv"))
    ap.add_argument("--out", type=Path, default=Path("../data/raw/eda/draft"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    db = read_db(args.core, args.excluded)
    report: list[str] = ["# EDA lists: draft extraction report", "",
                         "Everything below is PRELIMINARY. Verify against the PDFs before loading.", ""]
    problems = 0

    otc_pdf = args.eda_dir / "otc_list_2026-06.pdf"
    if otc_pdf.exists():
        rows = otc.build_rows(str(otc_pdf))
        write_csv(args.out / "otc_products_draft.csv", rows)
        reasons = collections.Counter(x for r in rows for x in r["review_reasons"].split(";") if x)
        n_review = sum(r["needs_review"] == "True" for r in rows)
        report += ["## OTC list", f"- rows: {len(rows)} | needs review: {n_review}",
                   f"- adults approved: {sum(r['adult_ok'] == 'True' for r in rows)} | "
                   f"pediatric only: {sum(r['pediatric_only'] == 'True' for r in rows)} | "
                   f"age group unclear: {sum(r['adult_ok'] == '' for r in rows)}",
                   f"- review reasons: {dict(reasons)}"]
        if db:
            matches = match_db.match_rows(rows, db)
            write_csv(args.out / "otc_db_matches_draft.csv", matches)
            ids = {m["otc_id"] for m in matches}
            unmatched = [r for r in rows if r["otc_id"] not in ids]
            write_csv(args.out / "otc_unmatched_draft.csv", unmatched)
            report += [f"- linked to DB products: {len(ids)} of {len(rows)} OTC rows "
                       f"({len({m['product_id'] for m in matches})} products; "
                       f"{sum(m['match_class'] == 'STRONG' for m in matches)} STRONG, "
                       f"{sum(m['match_class'] == 'MEDIUM' for m in matches)} MEDIUM links)",
                       f"- OTC rows with no DB product: {len(unmatched)} (see otc_unmatched_draft.csv)"]
        report.append("")
    else:
        report += ["## OTC list", f"- missing file: {otc_pdf}", ""]
        problems += 1

    dnc_pdf = args.eda_dir / "do_not_crush_2026.pdf"
    if dnc_pdf.exists():
        d_rows = dnc.parse(str(dnc_pdf))
        write_csv(args.out / "do_not_crush_draft.csv", d_rows)
        report += ["## Do Not Crush list", f"- rows: {len(d_rows)} | by category: "
                   f"{dict(collections.Counter(r['category'] for r in d_rows))}"]
        if db:
            cands = dnc_match.candidates(d_rows, db)
            write_csv(args.out / "dnc_db_candidates_draft.csv", cands)
            per = collections.defaultdict(set)
            for c in cands:
                per[c["category"]].add(c["product_id"])
            report += [f"- candidate products: {len({c['product_id'] for c in cands})} "
                       f"(by category: { {k: len(v) for k, v in per.items()} })",
                       "- caution: marker-based categories (enteric, modified-release) can MISS products whose "
                       "name does not say so (e.g. most PPIs). The pharmacist decides which ingredients are "
                       "ingredient-level flags."]
        report.append("")
    else:
        report += ["## Do Not Crush list", f"- missing file: {dnc_pdf}", ""]
        problems += 1

    ha_pdf = args.eda_dir / "high_alert_2025-10.pdf"
    if ha_pdf.exists():
        h_rows, h_problems = high_alert.build(str(ha_pdf))
        write_csv(args.out / "high_alert_community_draft.csv", h_rows)
        report += ["## High Alert list (community section)",
                   f"- rows: {len(h_rows)} | problems: {h_problems or 'none'}", ""]
        problems += len(h_problems)
    else:
        report += ["## High Alert list", f"- missing file: {ha_pdf}", ""]
        problems += 1

    (args.out / "REVIEW_REPORT.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
