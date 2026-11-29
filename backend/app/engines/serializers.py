"""ORM-to-schema field serializers with strict image URL gating."""

from collections.abc import Iterable

from ..models import Drug
from ..schemas import sanitize_image_url
from ..services.categories import normalize_category


def summary_fields(
    d: Drug,
    *,
    expose_image_urls: bool = False,
    allowed_image_hosts: Iterable[str] = (),
) -> dict:
    return {
        "id": d.id,
        "name_en": d.name_en,
        "name_ar": d.name_ar,
        "active_ingredients": list(d.active_ingredients or []),
        "strength_display": d.strength_display,
        "dosage_form": d.dosage_form,
        "release_type": d.release_type,
        "price_egp": None if d.price_missing else d.price_egp,
        "price_updated_at": d.price_updated_at.isoformat() if d.price_updated_at else None,
        "price_stale": bool(d.price_stale),
        "manufacturer": d.manufacturer,
        "in_core": bool(d.in_core),
        "image_url": sanitize_image_url(
            d.image_url,
            expose=expose_image_urls,
            allowed_hosts=allowed_image_hosts,
        ),
    }


def detail_fields(
    d: Drug,
    *,
    expose_image_urls: bool = False,
    allowed_image_hosts: Iterable[str] = (),
) -> dict:
    return {
        **summary_fields(
            d,
            expose_image_urls=expose_image_urls,
            allowed_image_hosts=allowed_image_hosts,
        ),
        "category": d.category,
        "category_name_ar": (
            normalize_category(d.category).name_ar
            if d.category and d.category.strip()
            else None
        ),
        "pharmacology_en": d.pharmacology_en,
        "usage_ar": d.usage_ar,
        "unavailable": bool(d.unavailable),
    }
