"""Equivalents and alternatives. Grades come from stored fields only (never from AI).

A: same equivalence_key (ingredient set, strength, form group, release type, route)
B: same ingredients, form and release type, different strength
C: same ingredients, different form or different release type
D: different ingredient in the same category (needs a doctor's decision)
IR and XR are never grade A. A drug that cannot be graded safely returns INSUFFICIENT_DATA.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import DatasetMeta, Drug, DrugDuplicateAlias
from ..schemas import AlternativeItem, Evidence, SafetyFlagOut
from .safety import get_flags_batch
from .serializers import summary_fields

CAPS = {"A": 30, "B": 10, "C": 10, "D": 20}

REASONS = {
    "NO_STRENGTH": "STRENGTH_UNPARSED",
    "NO_FORM": "FORM_UNKNOWN",
    "NO_ROUTE": "ROUTE_UNKNOWN",
    "NO_INGREDIENT": "INGREDIENT_UNKNOWN",
    "NO_RELEASE": "RELEASE_UNKNOWN",
    "RELEASE_RISK": "RELEASE_UNCERTAIN",
    "COMBO_STRENGTH_UNMAPPED": "COMBINATION_STRENGTH_UNPARSED",
    "ACTIVE_CONFLICT": "SOURCES_DISAGREE_ON_INGREDIENTS",
    "STRENGTH_CONFLICT": "SOURCES_DISAGREE_ON_STRENGTH",
    "POSSIBLE_DUPLICATE": "POSSIBLE_DUPLICATE_ROW",
    "UNAVAILABLE_MARKER": "PRODUCT_UNAVAILABLE",
    "NOT_MEDICINE": "NOT_A_MEDICINE",
}


@dataclass
class AlternativesResult:
    equivalents: list[AlternativeItem] = field(default_factory=list)
    related: list[AlternativeItem] = field(default_factory=list)
    therapeutic: list[AlternativeItem] = field(default_factory=list)
    note: str | None = None  # INSUFFICIENT_DATA | NONE_FOUND | None
    reason: str | None = None


VALID_COMPARE_BASES = frozenset({"PER_UNIT", "PER_ML", "PER_G"})


def _is_real_key(val: str | None) -> bool:
    return bool(val and val.isascii())


def _is_real_equiv_key(val: str | None) -> bool:
    return bool(val and val.isascii() and "|" in val)


def _clean_basis(val: str | None) -> str | None:
    return val if val in VALID_COMPARE_BASES else None


def _sort_key(d: Drug) -> tuple:
    cp = d.compare_price_egp
    return (d.price_missing or d.price_egp is None, cp is None, cp or 0.0, d.price_egp or 0.0)


def _price_compare(base: Drug, cand: Drug) -> tuple[float | None, float | None, bool | None, str | None]:
    """Per-unit comparison, only when both prices are fresh and comparable."""
    if (
        base.compare_price_egp is None
        or cand.compare_price_egp is None
        or base.price_missing
        or cand.price_missing
    ):
        return None, None, None, "PRICE_MISSING"
    base_basis = _clean_basis(base.compare_basis)
    cand_basis = _clean_basis(cand.compare_basis)
    if base_basis is None or cand_basis is None or base_basis != cand_basis:
        return None, None, None, "BASIS_MISMATCH"
    if base.price_stale or cand.price_stale or not (base.savings_allowed and cand.savings_allowed):
        return None, None, None, "STALE_PRICE"
    diff = round(cand.compare_price_egp - base.compare_price_egp, 2)
    pct = round(diff / base.compare_price_egp * 100, 1) if base.compare_price_egp else None
    return diff, pct, diff < 0, None


def _matched_fields(base: Drug, cand: Drug) -> dict[str, bool]:
    return {
        "active_ingredient": (
            _is_real_key(base.active_ingredient_key)
            and base.active_ingredient_key == cand.active_ingredient_key
        ),
        "strength": (
            _is_real_key(base.strength_key)
            and base.strength_key == cand.strength_key
        ),
        "dosage_form": base.dosage_form == cand.dosage_form,
        "release_type": base.release_type == cand.release_type,
        "route": base.route == cand.route,
    }


def _item(
    base: Drug,
    cand: Drug,
    grade: str,
    meta: DatasetMeta | None,
    flags: list[SafetyFlagOut],
    *,
    expose_image_urls: bool = False,
    allowed_image_hosts: Iterable[str] = (),
) -> AlternativeItem:
    diff, pct, cheaper, note = _price_compare(base, cand)
    return AlternativeItem(
        **summary_fields(
            cand,
            expose_image_urls=expose_image_urls,
            allowed_image_hosts=allowed_image_hosts,
        ),
        match_grade=grade,
        compare_basis=_clean_basis(cand.compare_basis),
        compare_price_egp=cand.compare_price_egp,
        price_difference_egp=diff,
        price_difference_pct=pct,
        is_cheaper=cheaper,
        price_note=note,
        safety_flags=flags,
        evidence=Evidence(
            data_source=meta.data_source if meta else "unknown",
            data_updated_at=(
                cand.price_updated_at.isoformat() if cand.price_updated_at else None
            ),
            verification_status="PRELIMINARY",
            bioequivalence="NOT_VERIFIED",
            matched_fields=_matched_fields(base, cand),
        ),
    )


def find_alternatives(
    db: Session,
    drug: Drug,
    *,
    expose_image_urls: bool = False,
    allowed_image_hosts: Iterable[str] = (),
) -> AlternativesResult:
    res = AlternativesResult()
    if not _is_real_equiv_key(drug.equivalence_key):
        res.note = "INSUFFICIENT_DATA"
        res.reason = REASONS.get(drug.equivalence_status or "", "NOT_GRADEABLE")
        return res

    meta = db.get(DatasetMeta, 1)
    canonical_id = db.scalar(
        select(DrugDuplicateAlias.canonical_drug_id)
        .where(DrugDuplicateAlias.duplicate_drug_id == drug.id)
    )
    base_filter = (
        Drug.id != drug.id,
        Drug.id != (canonical_id if canonical_id is not None else drug.id),
        Drug.in_core.is_(True),
        Drug.unavailable.is_(False),
        Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id)),
    )

    a_rows = sorted(
        db.scalars(select(Drug).where(Drug.equivalence_key == drug.equivalence_key, *base_filter)),
        key=_sort_key,
    )[: CAPS["A"]]
    a_ids = {r.id for r in a_rows}

    b_top: list[Drug] = []
    c_top: list[Drug] = []
    if _is_real_key(drug.active_ingredient_key):
        same_ing = db.scalars(
            select(Drug).where(
                Drug.active_ingredient_key == drug.active_ingredient_key,
                Drug.product_type == "MEDICINE",
                *base_filter,
            )
        ).all()
        b_rows, c_rows = [], []
        for r in same_ing:
            if r.id in a_ids:
                continue
            same_form = r.dosage_form == drug.dosage_form
            same_release = r.release_type == drug.release_type
            if same_form and same_release:
                if (
                    _is_real_key(r.strength_key)
                    and _is_real_key(drug.strength_key)
                    and r.strength_key != drug.strength_key
                ):
                    b_rows.append(r)
            else:
                c_rows.append(r)
        b_top = sorted(b_rows, key=_sort_key)[: CAPS["B"]]
        c_top = sorted(c_rows, key=_sort_key)[: CAPS["C"]]

    d_top: list[Drug] = []
    if drug.category and drug.category.strip() not in ("غير مصنف", "Unclassified", "Excluded / System"):
        d_rows = [
            r
            for r in db.scalars(
                select(Drug).where(
                    Drug.category == drug.category,
                    Drug.active_ingredient_key.is_not(None),
                    Drug.active_ingredient_key != drug.active_ingredient_key,
                    Drug.product_type == "MEDICINE",
                    *base_filter,
                )
            ).all()
            if _is_real_key(r.active_ingredient_key)
        ]
        d_top = sorted(d_rows, key=_sort_key)[: CAPS["D"]]

    all_cands = a_rows + b_top + c_top + d_top
    flags_by_id = get_flags_batch(db, all_cands)

    res.equivalents = [
        _item(
            drug,
            r,
            "A",
            meta,
            flags_by_id.get(r.id, []),
            expose_image_urls=expose_image_urls,
            allowed_image_hosts=allowed_image_hosts,
        )
        for r in a_rows
    ]
    res.related = [
        _item(
            drug,
            r,
            "B",
            meta,
            flags_by_id.get(r.id, []),
            expose_image_urls=expose_image_urls,
            allowed_image_hosts=allowed_image_hosts,
        )
        for r in b_top
    ] + [
        _item(
            drug,
            r,
            "C",
            meta,
            flags_by_id.get(r.id, []),
            expose_image_urls=expose_image_urls,
            allowed_image_hosts=allowed_image_hosts,
        )
        for r in c_top
    ]
    res.therapeutic = [
        _item(
            drug,
            r,
            "D",
            meta,
            flags_by_id.get(r.id, []),
            expose_image_urls=expose_image_urls,
            allowed_image_hosts=allowed_image_hosts,
        )
        for r in d_top
    ]

    if not res.equivalents:
        res.note = "NONE_FOUND"
    return res
