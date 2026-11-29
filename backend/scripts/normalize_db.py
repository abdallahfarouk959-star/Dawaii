"""Atomic, validated SQLite catalog builder for Dawai (Layer 4).

Usage (from backend/):
  python -m scripts.normalize_db --input ..\\data\\processed --out ..\\data\\dawai.db \
      --version 2026-11-28 [--data-updated-at 2026-11-28] \
      [--source-name "dwaprices + egyptian_drugs (merged)"] \
      [--safety-dir ..\\data\\incoming\\safety]

Exit codes:
  0: build and atomic publish succeeded
  1: path, format detection, importer, or validation error
  2: publish error (e.g. target DB file locked by running API server)
"""

import argparse
import os
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import insert, text
from sqlalchemy.orm import sessionmaker

from app.config import REPO_ROOT
from app.database import Base, make_write_engine
from app.models import (
    SCHEMA_VERSION,
    DatasetMeta,
    Drug,
    DrugIngredient,
    DrugInteraction,
    DrugTherapeuticUse,
    SafetyFlag,
)

from .importers.base import ImporterError, detect
from .importers.dawai_csv import (
    ALLOWED_RELEASE_TYPES,
    MAX_SAFE_JS_INT,
    _d,
    compute_files_sha256,
    import_format_a,
)
from .importers.safety_csv import load_interactions_csv, load_safety_csvs

MAX_INVALID_RATIO = 0.005
BULK_CHUNK_SIZE = 2000
LICENSE_NOTE = "UNRESOLVED - see data/processed/README (A).md"
DEFAULT_SOURCE_NAME = "dwaprices + egyptian_drugs (merged)"


class PublishError(Exception):
    """Raised when the validated temporary DB cannot be atomically published."""


@dataclass
class BuildReport:
    total: int
    core: int
    excluded: int
    missing_price: int
    no_equivalence_key: int
    stale_prices: int
    flags: int
    dropped_by_reason: dict[str, int]
    duplicate_rows_skipped: int
    source_sha256: str
    source_files: list[str]
    elapsed_seconds: float
    warnings: list[str]
    interactions: int = 0


def _is_protected_output_path(out_path: Path, input_dir: Path) -> bool:
    protected_dirs = (
        (REPO_ROOT / "data" / "processed").resolve(),
        (REPO_ROOT / "data" / "incoming").resolve(),
        input_dir.resolve(),
    )
    for protected in protected_dirs:
        if out_path == protected or out_path.is_relative_to(protected):
            return True
    parts = [p.lower() for p in out_path.parts]
    for idx in range(len(parts) - 2):
        if parts[idx] == "data" and parts[idx + 1] in ("processed", "incoming"):
            return True
    return False


def validate_paths(
    input_dir: Path,
    out_path: Path,
    safety_dir: Path | None = None,
) -> tuple[Path, Path, Path | None]:
    """Resolve and validate CLI paths so source data is never overwritten."""
    resolved_input = input_dir.resolve()
    resolved_out = out_path.resolve()
    resolved_safety = safety_dir.resolve() if safety_dir is not None else None

    if not resolved_input.is_dir():
        raise ImporterError("Input path must be an existing directory.")
    if not resolved_out.parent.is_dir():
        raise ImporterError("Output parent directory does not exist.")
    if resolved_out.is_dir():
        raise ImporterError("Output path must be a file path, not a directory.")
    if _is_protected_output_path(resolved_out, resolved_input):
        raise ImporterError(
            "Refusing to write output inside data/processed/, data/incoming/, or input directory."
        )
    return resolved_input, resolved_out, resolved_safety


def validate_drugs_in_memory(
    drugs: list[dict],
    dropped_by_reason: dict[str, int],
    total_raw_rows: int,
) -> list[dict]:
    """Verify domain and DB constraints in memory before creating any DB file."""
    valid: list[dict] = []
    seen_ids: set[int] = set()
    seen_pids: set[str] = set()

    for row in drugs:
        reason: str | None = None
        drug_id = row.get("id")
        pid = row.get("product_id")
        name_en = row.get("name_en")
        price = row.get("price_egp")
        price_missing = row.get("price_missing")
        release_type = row.get("release_type")

        if not isinstance(drug_id, int) or not (1 <= drug_id < MAX_SAFE_JS_INT):
            reason = "invalid_id"
        elif not pid:
            reason = "missing_product_id"
        elif drug_id in seen_ids or pid in seen_pids:
            reason = "duplicate_key"
        elif not name_en:
            reason = "missing_name_en"
        elif price is not None and price <= 0:
            reason = "non_positive_price"
        elif bool(price_missing) != (price is None):
            reason = "price_missing_inconsistent"
        elif release_type not in ALLOWED_RELEASE_TYPES:
            reason = "invalid_release_type"

        if reason is not None:
            dropped_by_reason[reason] = dropped_by_reason.get(reason, 0) + 1
            continue

        seen_ids.add(drug_id)
        seen_pids.add(pid)
        valid.append(row)

    if total_raw_rows == 0 or not valid:
        raise ImporterError("Validation failed: dataset contains 0 valid drug rows.")

    total_dropped = sum(dropped_by_reason.values())
    if total_dropped / total_raw_rows > MAX_INVALID_RATIO:
        raise ImporterError(
            f"Validation failed: {total_dropped} of {total_raw_rows} rows invalid "
            f"(exceeds 0.5% threshold). Reasons: {dropped_by_reason}"
        )
    return valid


def _cleanup_temp_files(tmp_path: Path) -> None:
    for suffix in ("", "-wal", "-shm", "-journal"):
        candidate = Path(f"{tmp_path}{suffix}")
        if candidate.exists():
            try:
                candidate.unlink()
            except OSError:
                pass


def build_database(
    *,
    input_dir: Path,
    out_path: Path,
    version: str,
    data_updated_at: str | None = None,
    source_name: str = DEFAULT_SOURCE_NAME,
    safety_dir: Path | None = None,
) -> BuildReport:
    """Detect format, import, validate, build temp SQLite DB, and publish atomically."""
    started = time.perf_counter()
    resolved_input, resolved_out, resolved_safety = validate_paths(input_dir, out_path, safety_dir)

    fmt = detect(resolved_input)
    if fmt != "format_a":
        raise ImporterError(f"Unsupported format: {fmt}")

    dataset = import_format_a(resolved_input)
    safety_flags, safety_files, safety_warnings = load_safety_csvs(resolved_safety)
    interactions, interaction_files = load_interactions_csv(resolved_safety)

    all_source_paths: list[Path] = [resolved_input / name for name in dataset.source_files]
    all_source_paths.extend(safety_files)
    all_source_paths.extend(interaction_files)
    source_files = sorted(p.name for p in all_source_paths)
    source_sha256 = compute_files_sha256(all_source_paths)

    dropped_by_reason = dict(dataset.dropped_by_reason)
    valid_drugs = validate_drugs_in_memory(
        dataset.drugs,
        dropped_by_reason,
        dataset.total_raw_rows,
    )

    core_count = sum(1 for r in valid_drugs if r["in_core"])
    excluded_count = len(valid_drugs) - core_count
    missing_price = sum(1 for r in valid_drugs if r["price_missing"])
    no_equiv = sum(1 for r in valid_drugs if r["equivalence_key"] is None)
    stale_prices = sum(1 for r in valid_drugs if r["price_stale"])

    tmp_path = resolved_out.parent / f".{resolved_out.name}.tmp-{os.getpid()}"
    _cleanup_temp_files(tmp_path)

    engine = make_write_engine(f"sqlite:///{tmp_path.as_posix()}")
    try:
        Base.metadata.create_all(engine)
        session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        with session_factory() as db:
            for idx in range(0, len(valid_drugs), BULK_CHUNK_SIZE):
                db.execute(insert(Drug), valid_drugs[idx : idx + BULK_CHUNK_SIZE])

            # Populate normalized relational index tables (drug_ingredients & drug_therapeutic_uses)
            ing_rows: list[dict] = []
            use_rows: list[dict] = []
            for d in valid_drugs:
                did = d["id"]
                seen_ing: set[str] = set()
                for ing in d.get("active_ingredients") or []:
                    ing_k = ing.strip()
                    if ing_k and ing_k not in seen_ing:
                        seen_ing.add(ing_k)
                        ing_rows.append({"drug_id": did, "ingredient_key": ing_k})
                seen_use: set[str] = set()
                for uname in d.get("therapeutic_uses") or []:
                    u_k = uname.strip()
                    if u_k and u_k not in seen_use:
                        seen_use.add(u_k)
                        use_rows.append({"drug_id": did, "use_name": u_k})

            if ing_rows:
                for idx in range(0, len(ing_rows), BULK_CHUNK_SIZE):
                    db.execute(insert(DrugIngredient), ing_rows[idx : idx + BULK_CHUNK_SIZE])
            if use_rows:
                for idx in range(0, len(use_rows), BULK_CHUNK_SIZE):
                    db.execute(insert(DrugTherapeuticUse), use_rows[idx : idx + BULK_CHUNK_SIZE])

            if safety_flags:
                for idx in range(0, len(safety_flags), BULK_CHUNK_SIZE):
                    db.execute(insert(SafetyFlag), safety_flags[idx : idx + BULK_CHUNK_SIZE])
            if interactions:
                for idx in range(0, len(interactions), BULK_CHUNK_SIZE):
                    db.execute(insert(DrugInteraction), interactions[idx : idx + BULK_CHUNK_SIZE])
            db.add(
                DatasetMeta(
                    id=1,
                    schema_version=SCHEMA_VERSION,
                    data_source=source_name,
                    license_note=LICENSE_NOTE,
                    data_updated_at=_d(data_updated_at),
                    loaded_at=datetime.now(timezone.utc),
                    row_count=len(valid_drugs),
                    core_count=core_count,
                    excluded_count=excluded_count,
                    flags_count=len(safety_flags),
                    source_sha256=source_sha256,
                    source_files=",".join(source_files),
                    version=version,
                )
            )
            db.commit()

            # Build SQLite FTS5 full-text search index (Arabic + English + uses + pharmacology)
            db.execute(
                text(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS drugs_fts USING fts5(
                        drug_id UNINDEXED,
                        name_normalized,
                        name_ar_normalized,
                        active_ingredient_key,
                        category,
                        manufacturer,
                        usage_ar,
                        pharmacology_en,
                        therapeutic_uses_text,
                        tokenize='unicode61'
                    )
                    """
                )
            )
            fts_rows = [
                {
                    "drug_id": d["id"],
                    "name_normalized": d.get("name_normalized") or "",
                    "name_ar_normalized": d.get("name_ar_normalized") or "",
                    "active_ingredient_key": (d.get("active_ingredient_key") or "").replace("+", " "),
                    "category": d.get("category") or "",
                    "manufacturer": d.get("manufacturer") or "",
                    "usage_ar": d.get("usage_ar") or "",
                    "pharmacology_en": d.get("pharmacology_en") or "",
                    "therapeutic_uses_text": " ".join(d.get("therapeutic_uses") or []),
                }
                for d in valid_drugs
            ]
            for idx in range(0, len(fts_rows), BULK_CHUNK_SIZE):
                db.execute(
                    text(
                        """
                        INSERT INTO drugs_fts (
                            drug_id, name_normalized, name_ar_normalized, active_ingredient_key,
                            category, manufacturer, usage_ar, pharmacology_en, therapeutic_uses_text
                        ) VALUES (
                            :drug_id, :name_normalized, :name_ar_normalized, :active_ingredient_key,
                            :category, :manufacturer, :usage_ar, :pharmacology_en, :therapeutic_uses_text
                        )
                        """
                    ),
                    fts_rows[idx : idx + BULK_CHUNK_SIZE],
                )
            db.commit()

        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            integrity = conn.exec_driver_sql("PRAGMA integrity_check").scalar()
            if str(integrity).lower() != "ok":
                raise ImporterError(f"SQLite integrity_check failed: {integrity}")
            journal_mode = conn.exec_driver_sql("PRAGMA journal_mode=DELETE").scalar()
            if str(journal_mode).lower() != "delete":
                raise ImporterError(f"Failed to set PRAGMA journal_mode=DELETE (got {journal_mode}).")
            conn.exec_driver_sql("VACUUM")
    except Exception:
        engine.dispose()
        _cleanup_temp_files(tmp_path)
        raise
    else:
        engine.dispose()

    try:
        os.replace(tmp_path, resolved_out)
    except PermissionError as exc:
        _cleanup_temp_files(tmp_path)
        raise PublishError("Stop the API server and re-run.") from exc
    except OSError as exc:
        _cleanup_temp_files(tmp_path)
        raise PublishError(f"Failed to publish database: {exc}") from exc

    elapsed = time.perf_counter() - started
    return BuildReport(
        total=len(valid_drugs),
        core=core_count,
        excluded=excluded_count,
        missing_price=missing_price,
        no_equivalence_key=no_equiv,
        stale_prices=stale_prices,
        flags=len(safety_flags),
        dropped_by_reason=dropped_by_reason,
        duplicate_rows_skipped=dataset.duplicate_rows_skipped,
        source_sha256=source_sha256,
        source_files=source_files,
        elapsed_seconds=elapsed,
        warnings=safety_warnings,
        interactions=len(interactions),
    )


def _print_report(report: BuildReport) -> None:
    for warning in report.warnings:
        print(warning)
    print(f"Total drugs:        {report.total}")
    print(f"Core drugs:         {report.core}")
    print(f"Excluded drugs:     {report.excluded}")
    print(f"Missing price:      {report.missing_price}")
    print(f"No equivalence_key: {report.no_equivalence_key}")
    print(f"Stale prices:       {report.stale_prices}")
    print(f"Safety flags:       {report.flags}")
    print(f"Interactions:       {report.interactions}")
    print(f"Duplicates skipped: {report.duplicate_rows_skipped}")
    print(f"Dropped by reason:  {report.dropped_by_reason or {}}")
    print(f"Source files:       {','.join(report.source_files)}")
    print(f"Source SHA-256:     {report.source_sha256}")
    print(f"Elapsed:            {report.elapsed_seconds:.2f}s")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and atomically publish Dawai SQLite DB.")
    parser.add_argument("--input", required=True, type=Path, dest="input_dir")
    parser.add_argument("--out", required=True, type=Path, dest="out_path")
    parser.add_argument("--version", default=date.today().isoformat())
    parser.add_argument("--data-updated-at", default=None)
    parser.add_argument("--source-name", default=DEFAULT_SOURCE_NAME)
    parser.add_argument("--safety-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        report = build_database(
            input_dir=args.input_dir,
            out_path=args.out_path,
            version=args.version,
            data_updated_at=args.data_updated_at,
            source_name=args.source_name,
            safety_dir=args.safety_dir,
        )
    except ImporterError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except PublishError as exc:
        print(f"PUBLISH ERROR: {exc}", file=sys.stderr)
        return 2

    _print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
