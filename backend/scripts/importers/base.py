"""Base types and strict format detection for Dawai offline catalog imports."""

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .dwaprices_db import refuse_dwaprices_db

REQUIRED_FORMAT_A_COLUMNS: tuple[str, ...] = (
    "product_id",
    "name_en",
    "name_ar",
    "active_ingredient_key",
    "strength_display",
    "strength_key",
    "dosage_form",
    "release_type",
    "release_assumed",
    "route",
    "price_egp",
    "price_missing",
    "price_updated_at",
    "price_stale",
    "savings_allowed",
    "compare_basis",
    "compare_price_egp",
    "manufacturer",
    "category",
    "usage_ar",
    "pharmacology_en",
    "equivalence_key",
    "equivalence_status",
    "product_type",
    "unavailable_marker",
    "possible_duplicate",
    "needs_review",
    "image_url",
    "source_url",
    "data_sources",
)


class ImporterError(Exception):
    """Raised when input format detection, schema checks, or data validation fails."""


@dataclass
class ImportedDataset:
    drugs: list[dict]
    safety_flags: list[dict] = field(default_factory=list)
    source_files: list[str] = field(default_factory=list)
    source_sha256: str = ""
    dropped_by_reason: dict[str, int] = field(default_factory=dict)
    total_raw_rows: int = 0
    duplicate_rows_skipped: int = 0
    warnings: list[str] = field(default_factory=list)


def _read_csv_header(path: Path) -> set[str]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return set(reader.fieldnames or [])


def _missing_format_a_columns(path: Path) -> list[str]:
    header = _read_csv_header(path)
    return [col for col in REQUIRED_FORMAT_A_COLUMNS if col not in header]


def detect(input_dir: Path) -> str:
    """Detect input dataset format without guessing or silently renaming columns."""
    if not input_dir.is_dir():
        raise ImporterError("Input path is not an existing directory.")

    core_csv = input_dir / "dawai_core.csv"
    excluded_csv = input_dir / "dawai_excluded.csv"

    if core_csv.is_file():
        missing_core = _missing_format_a_columns(core_csv)
        if missing_core:
            raise ImporterError(
                f"dawai_core.csv is missing required columns: {', '.join(missing_core)}"
            )
        if excluded_csv.is_file():
            missing_excl = _missing_format_a_columns(excluded_csv)
            if missing_excl:
                raise ImporterError(
                    f"dawai_excluded.csv is missing required columns: {', '.join(missing_excl)}"
                )
        return "format_a"

    if (input_dir / "dwaprices.db").is_file() or (input_dir / "dwaprices.db.gz").is_file():
        refuse_dwaprices_db(input_dir)

    file_names = sorted(p.name for p in input_dir.iterdir() if p.is_file())
    csv_notes: list[str] = []
    for name in file_names:
        if name.lower().endswith(".csv"):
            missing = _missing_format_a_columns(input_dir / name)
            csv_notes.append(f"{name} missing columns: {', '.join(missing)}")

    found_summary = ", ".join(file_names) if file_names else "(empty directory)"
    extra = f" CSV checks: {'; '.join(csv_notes)}." if csv_notes else ""
    raise ImporterError(
        f"Unsupported input format. Expected Format A (dawai_core.csv). "
        f"Files found: {found_summary}.{extra}"
    )
