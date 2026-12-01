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
    ("egypt_controlled_substances.csv", "CONTROLLED"),
    ("pregnancy_lactation_flags.csv", "PREGNANCY_RISK"),
)

INTERACTION_REQUIRED_COLUMNS: tuple[str, ...] = (
    "ingredient_a",
    "ingredient_b",
    "severity",
    "message_ar",
    "message_en",
    "source",
    "verification_status",
)
ALLOWED_INTERACTION_SEVERITIES = frozenset({"CONTRAINDICATED", "MAJOR"})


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

            if flag_type == "CONTROLLED":
                disp = (_s(raw.get("dispensing_status")) or "").upper()
                if disp and disp not in {"CONTROLLED", "HOSPITAL_ONLY"}:
                    continue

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


def load_interactions_csv(safety_dir: Path | None) -> tuple[list[dict], list[Path]]:
    """Load curated major/contraindicated drug-drug interactions from drug_interactions.csv."""
    interactions: list[dict] = []
    loaded_files: list[Path] = []
    if safety_dir is None or not safety_dir.is_dir():
        return interactions, loaded_files

    candidate = safety_dir / "drug_interactions.csv"
    if not candidate.is_file():
        return interactions, loaded_files

    loaded_files.append(candidate)
    with candidate.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return interactions, loaded_files
        missing = [c for c in INTERACTION_REQUIRED_COLUMNS if c not in set(reader.fieldnames)]
        if missing:
            raise ImporterError(
                f"{candidate.name} is missing required columns: {', '.join(missing)}"
            )
        for line_num, raw in enumerate(reader, start=2):
            if not any((v or "").strip() for v in raw.values()):
                continue
            ing_a = _s(raw.get("ingredient_a"))
            ing_b = _s(raw.get("ingredient_b"))
            msg_ar = _s(raw.get("message_ar"))
            msg_en = _s(raw.get("message_en"))
            source = _s(raw.get("source"))
            if not all((ing_a, ing_b, msg_ar, msg_en, source)):
                raise ImporterError(
                    f"{candidate.name} row {line_num}: missing required interaction field."
                )
            severity = (_s(raw.get("severity")) or "").upper()
            if severity not in ALLOWED_INTERACTION_SEVERITIES:
                raise ImporterError(f"{candidate.name} row {line_num}: invalid severity.")
            ver = (_s(raw.get("verification_status")) or "").upper()
            if ver not in ALLOWED_VERIFICATION_STATUS:
                raise ImporterError(
                    f"{candidate.name} row {line_num}: invalid verification_status."
                )
            a_low, b_low = sorted((ing_a.lower(), ing_b.lower()))
            interactions.append(
                {
                    "ingredient_a": a_low,
                    "ingredient_b": b_low,
                    "severity": severity,
                    "message_ar": msg_ar,
                    "message_en": msg_en,
                    "source": source,
                    "verification_status": ver,
                    "reviewed_at": _d(raw.get("reviewed_at")),
                }
            )
    return interactions, loaded_files
