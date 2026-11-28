from ..models import Drug


def summary_fields(d: Drug) -> dict:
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
    }


def detail_fields(d: Drug) -> dict:
    return {**summary_fields(d), "category": d.category, "usage_ar": d.usage_ar,
            "unavailable": bool(d.unavailable)}
