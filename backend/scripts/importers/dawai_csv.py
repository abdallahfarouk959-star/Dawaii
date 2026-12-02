"""Format A importer: dawai_core.csv (+ optional dawai_excluded.csv)."""

import csv
import hashlib
import math
import re
from datetime import date, datetime
from pathlib import Path

from app.engines.text_norm import normalize

from .base import ImportedDataset, ImporterError

MAX_SAFE_JS_INT = 2**53
ALLOWED_RELEASE_TYPES = frozenset({"IMMEDIATE", "EXTENDED", "UNSPECIFIED"})
CSV_FIELD_SIZE_LIMIT = 10 * 1024 * 1024


def _s(value: str | None) -> str | None:
    cleaned = (value or "").strip()
    return cleaned or None


def _f(value: str | None) -> float | None:
    cleaned = _s(value)
    if cleaned is None:
        return None
    try:
        parsed = float(cleaned)
    except ValueError:
        return None
    return None if math.isnan(parsed) or math.isinf(parsed) else parsed


def _b(value: str | None) -> bool:
    return (value or "").strip().lower() in {"true", "1", "yes"}


def _d(value: str | None) -> date | None:
    cleaned = _s(value)
    if cleaned is None:
        return None
    try:
        parsed = datetime.fromisoformat(cleaned[:10]).date()
    except ValueError:
        return None
    return parsed if 2000 <= parsed.year <= date.today().year + 1 else None


def _i(value: str | None) -> int | None:
    parsed = _f(value)
    if parsed is None or parsed <= 0:
        return None
    val = int(round(parsed))
    return val if val > 0 else None


def _barcode(value: str | None) -> str | None:
    digits = re.sub(r"\D+", "", (value or "").strip())
    if len(digits) < 6 or len(digits) > 18 or set(digits) == {"0"}:
        return None
    return digits


def _semicolon_list(value: str | None) -> list[str]:
    cleaned = _s(value)
    if not cleaned:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for part in cleaned.split(";"):
        item = part.strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def parse_price(value: str | None) -> float | None:
    """Parse a positive EGP price. Empty, zero, negative, NaN, inf, or invalid -> None."""
    parsed = _f(value)
    if parsed is None or parsed <= 0:
        return None
    return parsed


def parse_release_type(value: str | None) -> str:
    cleaned = (_s(value) or "UNSPECIFIED").upper()
    return cleaned if cleaned in ALLOWED_RELEASE_TYPES else "UNSPECIFIED"


def stable_id(product_id: str) -> int:
    """Derive a stable JS-safe 52-bit positive integer id from source product_id.

    16-character hex hashes always use int(pid[:13], 16) (52 bits, < 2**53), even when
    all 16 characters happen to fall in 0-9.
    """
    pid = product_id.strip()
    if not pid:
        raise ValueError("Empty product_id.")
    if len(pid) == 16:
        num = int(pid[:13], 16)
    elif pid.isdigit():
        num = int(pid)
    else:
        num = int(pid[:13], 16)
    if not (1 <= num < MAX_SAFE_JS_INT):
        raise ValueError("Derived id is out of safe range (1..2**53-1).")
    return num


def row_to_drug(row: dict[str, str], in_core: bool) -> dict:
    product_id = _s(row.get("product_id"))
    if product_id is None:
        raise ValueError("missing_product_id")

    drug_id = stable_id(product_id)
    key = _s(row.get("active_ingredient_key"))
    price = parse_price(row.get("price_egp"))
    compare_price = parse_price(row.get("compare_price_egp"))
    name_en = _s(row.get("name_en")) or ""
    name_ar = _s(row.get("name_ar"))
    raw_stale = row.get("price_stale")

    return {
        "id": drug_id,
        "product_id": product_id,
        "name_en": name_en,
        "name_ar": name_ar,
        "name_normalized": normalize(name_en),
        "name_ar_normalized": normalize(name_ar) if name_ar else None,
        "product_type": _s(row.get("product_type")) or "UNKNOWN",
        "active_ingredient_key": key,
        "active_ingredients": [part.strip() for part in key.split("+") if part.strip()] if key else [],
        "strength_display": _s(row.get("strength_display")),
        "strength_key": _s(row.get("strength_key")),
        "dosage_form": _s(row.get("dosage_form")),
        "release_type": parse_release_type(row.get("release_type")),
        "release_assumed": _b(row.get("release_assumed")),
        "route": _s(row.get("route")),
        "price_egp": price,
        "price_missing": price is None,
        "price_updated_at": _d(row.get("price_updated_at")),
        "price_stale": _b(raw_stale) if raw_stale not in (None, "") else True,
        "savings_allowed": _b(row.get("savings_allowed")),
        "compare_basis": _s(row.get("compare_basis")),
        "compare_price_egp": compare_price,
        "manufacturer": _s(row.get("manufacturer")),
        "category": _s(row.get("category")),
        "usage_ar": _s(row.get("usage_ar")),
        "pharmacology_en": _s(row.get("pharmacology_en")),
        "equivalence_key": _s(row.get("equivalence_key")),
        "equivalence_status": _s(row.get("equivalence_status")),
        "in_core": in_core,
        "unavailable": _b(row.get("unavailable_marker")),
        "possible_duplicate": _b(row.get("possible_duplicate")),
        "needs_review": _b(row.get("needs_review")),
        "image_url": _s(row.get("image_url")),
        "source_url": _s(row.get("source_url")),
        "data_sources": _s(row.get("data_sources")),
        "barcode": _barcode(row.get("barcode")),
        "old_price_egp": parse_price(row.get("old_price_egp")),
        "pack_size": _i(row.get("pack_size")),
        "unit_price_egp": parse_price(row.get("unit_price_egp")),
        "units_major": _i(row.get("units_major")),
        "units_minor": _i(row.get("units_minor")),
        "volume": _s(row.get("volume")),
        "form_variant": _s(row.get("form_variant")),
        "strength_denominator": _s(row.get("strength_denominator")),
        "release_risk": _b(row.get("release_risk")),
        "usage_source": _s(row.get("usage_source")),
        "pharmacology_source": _s(row.get("pharmacology_source")),
        "price_verified_at": _d(row.get("price_verified_at")),
        "pack_size_display": _s(row.get("pack_size_display")),
        "price_status_ar": _s(row.get("price_status_ar")),
        "therapeutic_uses": _semicolon_list(row.get("therapeutic_uses")),
        "dispensing_status": _s(row.get("dispensing_status")),
        "overview_ar": _s(row.get("overview_ar")),
        "ingredients_ar": _s(row.get("ingredients_ar")),
        "dosage_ar": _s(row.get("dosage_ar")),
        "side_effects_ar": _s(row.get("side_effects_ar")),
        "contraindications_ar": _s(row.get("contraindications_ar")),
        "warnings_ar": _s(row.get("warnings_ar")),
    }


def compute_files_sha256(paths: list[Path]) -> str:
    """Compute SHA-256 over input file bytes in sorted file-name order."""
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda p: p.name):
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                digest.update(chunk)
    return digest.hexdigest()


def _read_csv_file(
    path: Path,
    in_core: bool,
    dropped_by_reason: dict[str, int],
) -> tuple[list[dict], int]:
    csv.field_size_limit(CSV_FIELD_SIZE_LIMIT)
    rows: list[dict] = []
    raw_count = 0
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw_row in reader:
            raw_count += 1
            try:
                rows.append(row_to_drug(raw_row, in_core))
            except ValueError as exc:
                reason = str(exc) if str(exc) == "missing_product_id" else "invalid_product_id"
                dropped_by_reason[reason] = dropped_by_reason.get(reason, 0) + 1
    return rows, raw_count


def import_format_a(input_dir: Path) -> ImportedDataset:
    """Read dawai_core.csv and optional dawai_excluded.csv into an ImportedDataset."""
    core_path = input_dir / "dawai_core.csv"
    excluded_path = input_dir / "dawai_excluded.csv"

    if not core_path.is_file():
        raise ImporterError("dawai_core.csv not found in input directory.")

    source_paths: list[Path] = [core_path]
    dropped_by_reason: dict[str, int] = {}

    all_rows, total_raw = _read_csv_file(core_path, True, dropped_by_reason)
    if excluded_path.is_file():
        source_paths.append(excluded_path)
        excl_rows, excl_raw = _read_csv_file(excluded_path, False, dropped_by_reason)
        all_rows.extend(excl_rows)
        total_raw += excl_raw

    seen_by_id: dict[int, dict] = {}
    unique_rows: list[dict] = []
    duplicate_skipped = 0

    for row in all_rows:
        drug_id = row["id"]
        existing = seen_by_id.get(drug_id)
        if existing is not None:
            if existing["product_id"] != row["product_id"]:
                raise ImporterError(
                    f"ID collision detected: product_id {row['product_id']!r} collides with "
                    f"{existing['product_id']!r} (id={drug_id})."
                )
            if existing == row:
                duplicate_skipped += 1
                continue
            dropped_by_reason["duplicate_product_id_conflict"] = (
                dropped_by_reason.get("duplicate_product_id_conflict", 0) + 1
            )
            continue
        seen_by_id[drug_id] = row
        unique_rows.append(row)

    return ImportedDataset(
        drugs=unique_rows,
        source_files=sorted(p.name for p in source_paths),
        source_sha256=compute_files_sha256(source_paths),
        dropped_by_reason=dropped_by_reason,
        total_raw_rows=total_raw,
        duplicate_rows_skipped=duplicate_skipped,
    )
