"""Read-only product-level OTC authorization after reviewed adult triage.

An approved ingredient is never enough. Every returned Drug needs a reviewed
source product, exact reviewed link, unchanged catalog identity, and a separately
reviewed symptom/form/route/release/duration binding. Missing information closes
the recommendation path, including when an older catalog has no OTC tables.
"""

import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ...models import Drug
from .otc_identity import identity_digest, ingredient_identity, strength_identity
from .otc_scope import approved_otc_scope

_SHA256 = re.compile(r"[a-f0-9]{64}\Z")
_RELEASES = {"IMMEDIATE_OR_UNSPECIFIED": {"IMMEDIATE"}, "EXTENDED": {"EXTENDED"}}


@dataclass(frozen=True)
class ReviewedProductContext:
    """A review applies to this exact source product in this exact symptom path."""

    otc_id: str
    ingredient_key: str
    dosage_form: str
    route: str
    release_type: str
    max_duration_days: int
    reviewed_by: str
    reviewed_at: str | date
    source: str = ""
    clinical_status: str = "DRAFT"
    symptom_id: str = ""


def _nonblank(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _review_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _reviewed(record, today: date) -> bool:
    stamp = _review_date(record.reviewed_at)
    return (
        record.verification_status == "PHARMACIST_REVIEWED"
        and _nonblank(record.reviewed_by) and _nonblank(record.source)
        and stamp is not None and stamp <= today
        and record.needs_review is False and not record.review_reasons
    )


def _context_reviewed(context: ReviewedProductContext, symptom_id: str, today: date) -> bool:
    stamp = _review_date(context.reviewed_at)
    return (
        _nonblank(context.clinical_status) and context.clinical_status in {"REVIEWED", "PHARMACIST_REVIEWED"}
        and context.symptom_id == symptom_id and _nonblank(context.symptom_id)
        and all(_nonblank(value) for value in (
            context.otc_id, context.ingredient_key, context.dosage_form, context.route,
            context.release_type, context.reviewed_by, context.source,
        ))
        and stamp is not None and stamp <= today
        and isinstance(context.max_duration_days, int) and not isinstance(context.max_duration_days, bool)
        and context.max_duration_days > 0 and context.release_type in {"IMMEDIATE", "EXTENDED"}
    )


def _adult_metadata(product, context: ReviewedProductContext) -> bool:
    minimum = product.min_age_years
    if (isinstance(minimum, bool) or not isinstance(minimum, (int, float))
            or not math.isfinite(minimum) or not 0 <= minimum <= 18):
        return False
    if (product.adult_ok is not True or product.pediatric_only is not False
            or product.as_in_leaflet is not False or product.duplicate_of
            or product.max_age_years is not None or product.weight_min_kg is not None
            or product.sex_restriction):
        return False
    duration = product.max_duration_days
    return duration is None or (
        isinstance(duration, int) and not isinstance(duration, bool)
        and duration > 0 and context.max_duration_days <= duration
    )


def _catalog_matches(product, link, drug: Drug, context: ReviewedProductContext) -> bool:
    if not approved_otc_scope(drug.active_ingredient_key, drug.route):
        return False
    if (drug.in_core is not True or drug.product_type != "MEDICINE" or drug.equivalence_status != "OK"
            or drug.needs_review is not False or drug.possible_duplicate is not False
            or drug.unavailable is not False or drug.release_assumed is not False or drug.release_risk is not False):
        return False
    if drug.dispensing_status not in {None, "", "UNKNOWN", "OTC"}:
        return False
    if (drug.active_ingredient_key != context.ingredient_key or drug.dosage_form != context.dosage_form
            or drug.route != context.route or drug.release_type != context.release_type
            or product.form_group != context.dosage_form
            or drug.release_type not in _RELEASES.get(product.release_hint, set())):
        return False
    ingredients = ingredient_identity(product.ingredient_names or "")
    if not ingredients or ingredients != ingredient_identity(drug.active_ingredient_key or ""):
        return False
    source_strength = strength_identity(product.strength_raw or "")
    if source_strength is None or source_strength != strength_identity(drug.strength_display or ""):
        return False
    if (not _SHA256.fullmatch(link.catalog_identity_sha256 or "")
            or not _SHA256.fullmatch(link.validated_catalog_sha256 or "")):
        return False
    return link.catalog_identity_sha256 == identity_digest(drug)


def approved_products(
    db: Session, ingredient_keys: list[str], *, adult_confirmed: bool, symptom_id: str,
    context: tuple[ReviewedProductContext, ...] | None = None, limit: int = 3,
) -> list[Drug]:
    """Return only reviewed product links for an explicitly confirmed adult.

    The full database file hash on OtcLink is import provenance; it cannot equal
    the new file hash after the additive import. Authorization compares the
    clinical identity fingerprint of each current Drug instead.
    """
    if (adult_confirmed is not True or not ingredient_keys or not _nonblank(symptom_id)
            or not isinstance(context, (tuple, list)) or not context
            or isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0):
        return []
    today = date.today()
    bindings = defaultdict(list)
    for item in context:
        if (isinstance(item, ReviewedProductContext) and item.ingredient_key in ingredient_keys
                and _context_reviewed(item, symptom_id, today)):
            bindings[item.otc_id].append(item)
    # Conflicting descriptions of the same OTC identity are not resolved by order.
    bindings = {key: values[0] for key, values in bindings.items() if len(set(values)) == 1}
    if not bindings:
        return []
    try:
        from ...models import OtcLink, OtcProduct

        if not all(inspect(db.connection()).has_table(name) for name in ("otc_products", "otc_links")):
            return []
        with db.no_autoflush:
            rows = db.execute(
                select(OtcProduct, OtcLink, Drug)
                .join(OtcLink, OtcLink.otc_id == OtcProduct.otc_id)
                .join(Drug, Drug.id == OtcLink.product_id)
                .where(OtcProduct.otc_id.in_(bindings), Drug.active_ingredient_key.in_(ingredient_keys))
            ).all()
        candidates = defaultdict(list)
        for product, link, drug in rows:
            binding = bindings[product.otc_id]
            if (_reviewed(product, today) and _reviewed(link, today) and link.match_class == "STRONG"
                    and _adult_metadata(product, binding) and _catalog_matches(product, link, drug, binding)):
                candidates[drug.id].append((product.otc_id, drug))
        # Multiple source identities cannot silently broaden a single product approval.
        result = [values[0][1] for values in candidates.values() if len({x[0] for x in values}) == 1]
        result.sort(key=lambda drug: (drug.price_missing, drug.compare_price_egp is None,
                                      drug.compare_price_egp or 0, drug.id))
        return result[:limit]
    except (ImportError, SQLAlchemyError, ValueError, TypeError):
        return []
