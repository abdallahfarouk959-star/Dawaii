"""Validate or atomically publish reviewed EDA OTC products and exact links.

From backend, using the root virtual environment::

    ..\\.venv\\Scripts\\python.exe -B -m scripts.load_otc --validate-only

Default validation is read-only. --apply uses an offline copy and updates only
the two approved OTC tables. It never rebuilds the catalog or signs off drafts.
"""

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from .otc_import_validation import validate

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAFETY = REPO_ROOT / "data" / "safety"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products", type=Path, default=DEFAULT_SAFETY / "otc_products.csv")
    parser.add_argument("--links", type=Path, default=DEFAULT_SAFETY / "otc_db_matches.csv")
    parser.add_argument("--database", type=Path, default=REPO_ROOT / "data" / "dawai.db")
    parser.add_argument("--report", type=Path, default=None)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validate-only", action="store_true", help="Validate without a database write (default)")
    mode.add_argument("--dry-run", action="store_true", help="Alias for --validate-only")
    mode.add_argument("--apply", action="store_true", help="Publish the owner-approved additive OTC migration offline")
    args = parser.parse_args(argv)
    try:
        report_path = (args.report or DEFAULT_SAFETY / (
            "otc_apply_report.json" if args.apply else "otc_load_validation.json"
        )).resolve()
        if not report_path.is_relative_to(DEFAULT_SAFETY.resolve()) or report_path.suffix != ".json":
            raise ValueError("Report must be a .json file inside data/safety")
        if report_path in {args.products.resolve(), args.links.resolve(), args.database.resolve()}:
            raise ValueError("Report cannot replace an input or the database")
        if args.apply:
            from .otc_publication import publish_otc

            report = publish_otc(args.products, args.links, args.database, date.today())
        else:
            report = validate(args.products, args.links, args.database, date.today())
            report["models_approval_pending"] = False
            report["runtime_blockers"] = ["TRIAGE_REQUIRES_ACTUAL_PHARMACIST_REVIEW"]
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        print(f"OTC validation failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report["statistics"], sort_keys=True))
    if args.apply:
        print(f"APPLIED: {report['loaded_products']} reviewed OTC products, {report['loaded_links']} exact links; "
              "non-OTC catalog data preserved. Clinical drafts remain unpublished.")
    else:
        print("READ_ONLY: catalog unchanged. Clinical drafts remain unpublished.")
    print(f"Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
