"""Safety flags. Text is copied from patient_safety_flags; never generated or rewritten."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug, SafetyFlag
from ..schemas import SafetyFlagOut


def get_flags(db: Session, drug: Drug) -> list[SafetyFlagOut]:
    keys = {k for k in (drug.active_ingredients or []) if k}
    if drug.active_ingredient_key:
        keys.add(drug.active_ingredient_key)
    if not keys:
        return []
    rows = db.scalars(select(SafetyFlag).where(SafetyFlag.match_ingredient_key.in_(keys))).all()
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
