"""Load dawai_core.csv (+ dawai_excluded.csv) and the safety CSVs into the database.

Usage (from backend/):
  python -m scripts.load_data --core ../data/raw/dawai_core.csv \
      --excluded ../data/raw/dawai_excluded.csv --safety-dir ../data/safety --version 2026-11-28

Idempotent: tables are cleared and rebuilt from the same input. Excluded rows are loaded
with in_core=False so they stay searchable but are never graded (PRD SYS-03).
"""

import argparse
import csv
import math
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import delete, insert
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database import Base, make_write_engine
from app.engines.text_norm import normalize
from app.models import SCHEMA_VERSION, DatasetMeta, Drug, SafetyFlag


def _s(v: str | None) -> str | None:
    v = (v or "").strip()
    return v or None


def _f(v: str | None) -> float | None:
    v = _s(v)
    if v is None:
        return None
    try:
        x = float(v)
    except ValueError:
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def _b(v: str | None) -> bool:
    return (v or "").strip().lower() in {"true", "1", "yes"}


def _d(v: str | None) -> date | None:
    v = _s(v)
    if v is None:
        return None
    try:
        parsed = datetime.fromisoformat(v[:10]).date()
    except ValueError:
        return None
    return parsed if 2000 <= parsed.year <= date.today().year + 1 else None  # drops bad years


def stable_id(product_id: str) -> int:
    """Stable integer id from the source product_id (hex hash or digits).

    13 hex digits = 52 bits, which stays below JavaScript's 2**53 safe-integer limit."""
    pid = product_id.strip()
    if pid.isdigit():
        return int(pid)
    return int(pid[:13], 16)


def row_to_drug(r: dict[str, str], in_core: bool) -> dict:
    key = _s(r.get("active_ingredient_key"))
    price = _f(r.get("price_egp"))
    if price is not None and price <= 0:
        price = None  # a price is never 0
    name_en = _s(r.get("name_en")) or ""
    name_ar = _s(r.get("name_ar"))
    return dict(
        id=stable_id(r["product_id"]),
        product_id=r["product_id"].strip(),
        name_en=name_en,
        name_ar=name_ar,
        name_normalized=normalize(name_en),
        name_ar_normalized=normalize(name_ar) if name_ar else None,
        product_type=_s(r.get("product_type")) or "UNKNOWN",
        active_ingredient_key=key,
        active_ingredients=key.split("+") if key else [],
        strength_display=_s(r.get("strength_display")),
        strength_key=_s(r.get("strength_key")),
        dosage_form=_s(r.get("dosage_form")),
        release_type=_s(r.get("release_type")) or "UNSPECIFIED",
        release_assumed=_b(r.get("release_assumed")),
        route=_s(r.get("route")),
        price_egp=price,
        price_missing=price is None,
        price_updated_at=_d(r.get("price_updated_at")),
        price_stale=_b(r.get("price_stale")) if r.get("price_stale") not in (None, "") else True,
        savings_allowed=_b(r.get("savings_allowed")),
        compare_basis=_s(r.get("compare_basis")),
        compare_price_egp=_f(r.get("compare_price_egp")),
        manufacturer=_s(r.get("manufacturer")),
        category=_s(r.get("category")),
        usage_ar=_s(r.get("usage_ar")),
        pharmacology_en=_s(r.get("pharmacology_en")),
        equivalence_key=_s(r.get("equivalence_key")),
        equivalence_status=_s(r.get("equivalence_status")),
        in_core=in_core,
        unavailable=_b(r.get("unavailable_marker")),
        possible_duplicate=_b(r.get("possible_duplicate")),
        needs_review=_b(r.get("needs_review")),
        image_url=_s(r.get("image_url")),
        source_url=_s(r.get("source_url")),
        data_sources=_s(r.get("data_sources")),
    )


def read_rows(path: Path, in_core: bool) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [row_to_drug(r, in_core) for r in csv.DictReader(fh)]


def load_safety(db, safety_dir: Path) -> int:
    n = 0
    for fname, flag_type in (("nti_substances.csv", "NTI"), ("do_not_crush.csv", "DO_NOT_CRUSH")):
        p = safety_dir / fname
        if not p.exists():
            continue
        with p.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                if not _s(r.get("match_ingredient_key")) or not _s(r.get("message_ar")):
                    continue
                db.add(SafetyFlag(
                    flag_type=flag_type,
                    match_ingredient_key=r["match_ingredient_key"].strip(),
                    match_release_type=_s(r.get("match_release_type")),
                    match_dosage_form=_s(r.get("match_dosage_form")),
                    severity=_s(r.get("severity")) or "CAUTION",
                    message_ar=r["message_ar"].strip(),
                    message_en=(_s(r.get("message_en")) or ""),
                    source=_s(r.get("source")) or "unspecified",
                    verification_status=_s(r.get("verification_status")) or "PRELIMINARY",
                    reviewed_at=_d(r.get("reviewed_at")),
                ))
                n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", required=True, type=Path)
    ap.add_argument("--excluded", type=Path)
    ap.add_argument("--safety-dir", type=Path, default=Path("../data/safety"))
    ap.add_argument("--version", default=date.today().isoformat())
    ap.add_argument("--source", default="dawai_core.csv")
    ap.add_argument("--data-updated-at", default=None)
    args = ap.parse_args()

    engine = make_write_engine(get_settings().database_url)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    rows = read_rows(args.core, True)
    if args.excluded and args.excluded.exists():
        rows += read_rows(args.excluded, False)
    seen: dict[int, str] = {}
    unique = []
    for r in rows:
        if r["id"] in seen:
            if seen[r["id"]] != r["product_id"]:
                raise SystemExit(f"id collision: {r['product_id']} vs {seen[r['id']]}")
            continue  # same product listed twice
        seen[r["id"]] = r["product_id"]
        unique.append(r)

    with session_factory() as db:
        for model in (Drug, SafetyFlag, DatasetMeta):
            db.execute(delete(model))
        for i in range(0, len(unique), 2000):
            db.execute(insert(Drug), unique[i : i + 2000])
        flags = load_safety(db, args.safety_dir)
        core_count = sum(1 for r in unique if r["in_core"])
        excluded_count = len(unique) - core_count
        source_names = [args.core.name]
        if args.excluded and args.excluded.exists():
            source_names.append(args.excluded.name)
        db.add(DatasetMeta(
            id=1, schema_version=SCHEMA_VERSION, data_source=args.source,
            license_note="UNRESOLVED - see docs/SAFETY.md",
            data_updated_at=_d(args.data_updated_at), loaded_at=datetime.now(timezone.utc),
            row_count=len(unique), core_count=core_count, excluded_count=excluded_count,
            flags_count=flags, source_sha256="", source_files=",".join(sorted(source_names)),
            version=args.version,
        ))
        db.commit()
    engine.dispose()

    print(f"loaded {len(unique)} drugs ({sum(r['in_core'] for r in unique)} core), {flags} safety flags")
    print(f"  missing price: {sum(r['price_missing'] for r in unique)}")
    print(f"  no equivalence key: {sum(r['equivalence_key'] is None for r in unique)}")
    print(f"  stale prices: {sum(r['price_stale'] for r in unique)}")


if __name__ == "__main__":
    main()
