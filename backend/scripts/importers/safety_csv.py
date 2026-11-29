"""Strict loader for patient safety CSV files (NTI and Do-Not-Crush)."""

import csv
from pathlib import Path

from .base import ImporterError
from .dawai_csv import ALLOWED_RELEASE_TYPES, _d, _s

SAFETY_REQUIRED_COLUMNS: tuple[str, ...] = (
    "match_ingredient_key",
    "message_ar",
    "message_en",
    "source",
    "verification_status",
)
ALLOWED_SEVERITIES = frozenset({"INFO", "CAUTION"})
ALLOWED_VERIFICATION_STATUS = frozenset({"PRELIMINARY", "PHARMACIST_REVIEWED"})
SAFETY_EMPTY_WARNING = "WARNING: no safety flags loaded. Do not launch publicly like this."

SAFETY_FILE_SPECS: tuple[tuple[str, str], ...] = (
    ("nti_substances.csv", "NTI"),
    ("do_not_crush.csv", "DO_NOT_CRUSH"),
    ("ismp_do_not_crush.csv", "DO_NOT_CRUSH"),
)


def _load_single_safety_csv(path: Path, flag_type: str) -> list[dict]:
    flags: list[dict] = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return []
        header = set(reader.fieldnames)
        missing = [col for col in SAFETY_REQUIRED_COLUMNS if col not in header]
        if missing:
            raise ImporterError(
                f"{path.name} is missing required columns: {', '.join(missing)}"
            )
        for line_num, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            ingredient_key = _s(raw.get("match_ingredient_key"))
            message_ar = _s(raw.get("message_ar"))
            message_en = _s(raw.get("message_en"))
            source = _s(raw.get("source"))
            if not all((ingredient_key, message_ar, message_en, source)):
                raise ImporterError(
                    f"{path.name} row {line_num}: missing required safety field."
                )

            verification_status = (_s(raw.get("verification_status")) or "").upper()
            if verification_status not in ALLOWED_VERIFICATION_STATUS:
                raise ImporterError(
                    f"{path.name} row {line_num}: invalid verification_status."
                )

            severity = (_s(raw.get("severity")) or "CAUTION").upper()
            if severity not in ALLOWED_SEVERITIES:
                raise ImporterError(f"{path.name} row {line_num}: invalid severity.")

            release_type = _s(raw.get("match_release_type"))
            if release_type is not None:
                release_type = release_type.upper()
                if release_type not in ALLOWED_RELEASE_TYPES:
                    raise ImporterError(
                        f"{path.name} row {line_num}: invalid match_release_type."
                    )

            flags.append(
                {
                    "flag_type": flag_type,
                    "match_ingredient_key": ingredient_key,
                    "match_release_type": release_type,
                    "match_dosage_form": _s(raw.get("match_dosage_form")),
                    "severity": severity,
                    "message_ar": message_ar,
                    "message_en": message_en,
                    "source": source,
                    "verification_status": verification_status,
                    "reviewed_at": _d(raw.get("reviewed_at")),
                }
            )
    return flags


def load_safety_csvs(safety_dir: Path | None) -> tuple[list[dict], list[Path], list[str]]:
    """Load NTI and Do-Not-Crush safety CSVs from safety_dir with strict validation."""
    flags: list[dict] = []
    loaded_files: list[Path] = []
    warnings: list[str] = []

    if safety_dir is not None and safety_dir.is_dir():
        for filename, flag_type in SAFETY_FILE_SPECS:
            candidate = safety_dir / filename
            if candidate.is_file():
                loaded_files.append(candidate)
                flags.extend(_load_single_safety_csv(candidate, flag_type))

    if not flags:
        warnings.append(SAFETY_EMPTY_WARNING)

    return flags, loaded_files, warnings
