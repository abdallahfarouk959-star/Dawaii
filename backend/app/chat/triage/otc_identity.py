"""Stable OTC-to-catalog identity fingerprints shared by offline import and runtime.

Prices and images intentionally do not participate. A clinical identity, release,
route, or quality-flag change invalidates the previously reviewed product link.
"""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction

_TEXT_FIELDS = (
    "product_id", "name_en", "active_ingredient_key", "strength_display", "strength_key",
    "dosage_form", "release_type", "route", "form_variant", "strength_denominator",
    "dispensing_status", "product_type", "equivalence_status",
)
_BOOL_FIELDS = (
    "in_core", "needs_review", "possible_duplicate", "unavailable", "release_assumed", "release_risk",
)
IDENTITY_FIELDS = ("id", "active_ingredients", *_TEXT_FIELDS, *_BOOL_FIELDS)
_NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
_AMOUNT = re.compile(
    rf"({_NUMBER})\s*(mg|mcg|ug|µg|g|gm|iu)"
    rf"(?:\s*/\s*({_NUMBER})?\s*(ml|l|spray|dose))?", re.IGNORECASE,
)
_PERCENT = re.compile(rf"({_NUMBER})\s*%\s*(w\s*/\s*v|w\s*/\s*w|v\s*/\s*v)?", re.IGNORECASE)
_MASS = {"mg": Decimal(1), "mcg": Decimal(".001"), "ug": Decimal(".001"),
         "µg": Decimal(".001"), "g": Decimal(1000), "gm": Decimal(1000)}


def ingredient_identity(value: str) -> Counter:
    """Compare whole component sets, retaining salts and duplicate components."""
    def normalize(part: str) -> str:
        return "".join(ch for ch in unicodedata.normalize("NFKC", part).casefold() if ch.isalnum())

    return Counter(normalize(part) for part in value.split("+") if normalize(part))


def strength_identity(value: str) -> tuple[Fraction, str] | None:
    """Parse the complete supported strength with exact dimensional comparison."""
    normalized = unicodedata.normalize("NFKC", value.strip()).casefold().replace("μg", "ug")
    match = _PERCENT.fullmatch(normalized)
    if match:
        amount = Decimal(match[1])
        return (Fraction(amount), "%:" + re.sub(r"\s+", "", match[2] or "unspecified")) if amount > 0 else None
    match = _AMOUNT.fullmatch(normalized)
    if not match:
        return None
    amount = Decimal(match[1])
    if amount <= 0:
        return None
    unit = match[2].casefold()
    dimension = "iu" if unit == "iu" else "mg"
    exact_amount = Fraction(amount) * Fraction(_MASS.get(unit, Decimal(1)))
    if match[4]:
        denominator = Decimal(match[3] or "1")
        if denominator <= 0:
            return None
        denominator_unit = match[4].casefold()
        if denominator_unit == "l":
            denominator *= 1000
            denominator_unit = "ml"
        exact_amount /= Fraction(denominator)
        dimension += "/" + denominator_unit
    return exact_amount, dimension


def _value(record, key: str):
    if isinstance(record, Mapping) or callable(getattr(record, "keys", None)):
        try:
            return record[key]
        except (KeyError, IndexError) as exc:
            raise ValueError(f"Missing OTC identity field: {key}") from exc
    try:
        return getattr(record, key)
    except AttributeError as exc:
        raise ValueError(f"Missing OTC identity field: {key}") from exc


def identity_digest(record) -> str:
    """Hash the same canonical payload from a Drug, mapping, or sqlite3.Row.

    Unknown and malformed values are not normalized to apparently safe defaults.
    Ingredient order is immaterial, but spelling, salts and duplicate components
    are retained. The caller must reject ValueError rather than invent a digest.
    """
    identifier = _value(record, "id")
    if isinstance(identifier, bool) or not isinstance(identifier, int):
        raise ValueError("Invalid catalog integer identity")
    payload = {"identity_version": 1, "id": identifier}
    for key in _TEXT_FIELDS:
        value = _value(record, key)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"Invalid OTC identity text field: {key}")
        payload[key] = value
    ingredients = _value(record, "active_ingredients")
    if isinstance(ingredients, str):
        try:
            ingredients = json.loads(ingredients)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid catalog ingredient JSON") from exc
    if not isinstance(ingredients, (list, tuple)) or any(not isinstance(x, str) for x in ingredients):
        raise ValueError("Invalid catalog ingredient collection")
    payload["active_ingredients"] = sorted(ingredients)
    for key in _BOOL_FIELDS:
        value = _value(record, key)
        if value is not None and (not isinstance(value, (bool, int)) or value not in (0, 1)):
            raise ValueError(f"Invalid OTC identity boolean field: {key}")
        payload[key] = None if value is None else bool(value)
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
