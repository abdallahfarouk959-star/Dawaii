"""Safety flags. Text is copied from patient_safety_flags; never generated or rewritten."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug, SafetyFlag
from ..schemas import SafetyFlagOut


def _drug_ingredient_keys(drug: Drug) -> set[str]:
    keys = {k for k in (drug.active_ingredients or []) if k}
    if drug.active_ingredient_key:
        keys.add(drug.active_ingredient_key)
    return keys


def _filter_flags_for_drug(drug: Drug, rows: Iterable[SafetyFlag]) -> list[SafetyFlagOut]:
    out: list[SafetyFlagOut] = []
    for row in rows:
        if row.flag_type == "DO_NOT_CRUSH":
            if row.match_release_type and row.match_release_type != drug.release_type:
                continue
            if row.match_dosage_form and row.match_dosage_form != drug.dosage_form:
                continue
        out.append(
            SafetyFlagOut(
                type=row.flag_type,
                severity=row.severity,
                message_ar=row.message_ar,
                message_en=row.message_en,
                source=row.source,
                verification_status=row.verification_status,
            )
        )
    return out


def get_flags(db: Session, drug: Drug) -> list[SafetyFlagOut]:
    keys = _drug_ingredient_keys(drug)
    if not keys:
        return []
    rows = db.scalars(select(SafetyFlag).where(SafetyFlag.match_ingredient_key.in_(keys))).all()
    return _filter_flags_for_drug(drug, rows)


def get_flags_batch(db: Session, drugs: Iterable[Drug]) -> dict[int, list[SafetyFlagOut]]:
    """Fetch safety flags for multiple drugs in a single SQL query (avoids N+1)."""
    drug_list = list(drugs)
    if not drug_list:
        return {}
    keys_by_id: dict[int, set[str]] = {}
    all_keys: set[str] = set()
    for drug in drug_list:
        keys = _drug_ingredient_keys(drug)
        keys_by_id[drug.id] = keys
        all_keys.update(keys)
    if not all_keys:
        return {drug.id: [] for drug in drug_list}

    rows = db.scalars(select(SafetyFlag).where(SafetyFlag.match_ingredient_key.in_(all_keys))).all()
    rows_by_key: dict[str, list[SafetyFlag]] = {}
    for row in rows:
        rows_by_key.setdefault(row.match_ingredient_key, []).append(row)

    result: dict[int, list[SafetyFlagOut]] = {}
    for drug in drug_list:
        seen_ids: set[int] = set()
        matched_rows: list[SafetyFlag] = []
        for key in keys_by_id[drug.id]:
            for row in rows_by_key.get(key, ()):
                if row.id not in seen_ids:
                    seen_ids.add(row.id)
                    matched_rows.append(row)
        result[drug.id] = _filter_flags_for_drug(drug, matched_rows)
    return result
