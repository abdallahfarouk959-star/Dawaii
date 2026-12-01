"""Conservative, deterministic aliases for confirmed duplicate catalog records.

Run on structured source rows, before display placeholders are materialized.
Images, prices, descriptions and ``possible_duplicate`` alone never prove identity.
Original rows and IDs remain available; aliases only control catalog visibility.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

_AVAILABILITY_SUFFIX = re.compile(r"\(\s*n\s*/\s*a(?:\s+yet)?\s*\)", re.I)
_NAME_TOKENS = re.compile(r"[^\W\d_]+|\d+(?:\.\d+)?|[%+/]")
_IDENTITY_FIELDS = (
    "product_type", "active_ingredient_key", "strength_key", "strength_denominator",
    "dosage_form", "form_variant", "route", "release_type", "manufacturer",
)
_QUANTITY_FIELDS = ("pack_size", "volume", "units_major", "units_minor")


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _quantity(value: Any) -> str:
    text = _text(value).casefold()
    if not text:
        return ""
    try:
        return str(Decimal(text).normalize())
    except InvalidOperation:
        return re.sub(r"\s+", "", text)


def catalog_name_key(name: str | None) -> str:
    """Ignore case, spacing/punctuation and the legacy availability annotation only."""
    text = _AVAILABILITY_SUFFIX.sub(" ", name or "").casefold()
    return " ".join(_NAME_TOKENS.findall(text))


def _quantities(row: dict) -> tuple[str, ...]:
    return tuple(_quantity(row.get(key)) for key in _QUANTITY_FIELDS)


def _identity(row: dict) -> tuple[str, ...] | None:
    name = catalog_name_key(row.get("name_en"))
    fields = tuple(
        " ".join(_text(row.get(key)).casefold().split()) if key == "manufacturer"
        else re.sub(r"\s+", "", _text(row.get(key)).casefold())
        for key in _IDENTITY_FIELDS
    )
    product_type, ingredient, strength, _, form, _, route, release, manufacturer = fields
    if not name or not ingredient or not manufacturer or not route or not release:
        return None
    if not form or form == "other" or not product_type:
        return None
    if product_type == "medicine" and not strength:
        return None
    # Different barcodes (including missing vs supplied) stay separate unless reviewed upstream.
    # This also preserves every barcode lookup without transferring unverified metadata.
    return (name, *fields, _text(row.get("barcode")))


def _quantities_conflict(rows: list[dict]) -> bool:
    """Missing package details cannot bridge two different known presentations."""
    return any(
        len({value for row in rows if (value := _quantity(row.get(key)))}) > 1
        for key in _QUANTITY_FIELDS
    )


def _reviewed_conflicts(duplicate: dict, canonical: dict) -> bool:
    """Reject any known clinical, barcode, or package conflict on a reviewed alias.

    Allows missing legacy metadata (such as missing barcode/volume/manufacturer on a legacy
    egyptian_drugs duplicate), but never hides a row with a barcode that the canonical lacks.
    """
    if _quantities_conflict([duplicate, canonical]):
        return True
    dup_bc = _text(duplicate.get("barcode"))
    can_bc = _text(canonical.get("barcode"))
    if dup_bc and dup_bc != can_bc:
        return True
    for key in (
        "product_type",
        "active_ingredient_key",
        "strength_key",
        "strength_denominator",
        "dosage_form",
        "form_variant",
        "route",
    ):
        a = re.sub(r"\s+", "", _text(duplicate.get(key)).casefold())
        b = re.sub(r"\s+", "", _text(canonical.get(key)).casefold())
        if a and b and a != b:
            return True
    ra = _text(duplicate.get("release_type")).upper()
    rb = _text(canonical.get("release_type")).upper()
    if ra and rb and ra != "UNSPECIFIED" and rb != "UNSPECIFIED" and ra != rb:
        return True
    return False


def _canonical_rank(row: dict) -> tuple:
    sources = _text(row.get("data_sources")).casefold()
    return (
        int(bool(row.get("unavailable"))),
        -int("dwaprices" in sources),
        -int(bool(row.get("in_core"))),
        int(bool(_AVAILABILITY_SUFFIX.search(_text(row.get("name_en"))))),
        int(bool(row.get("possible_duplicate"))),
        -sum(bool(row.get(key)) for key in ("image_url", "usage_ar", "price_updated_at", "name_ar")),
        _text(row.get("product_id")),
    )


def read_reviewed_aliases(path: Path) -> list[dict[str, str]]:
    """Load explicit, auditable exceptions for source records with missing package data."""
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"duplicate_product_id", "canonical_product_id", "reason"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Duplicate alias CSV must contain product IDs and a review reason.")
        return [dict(row) for row in reader if any(_text(value) for value in row.values())]


def confirmed_duplicate_aliases(
    rows: list[dict], reviewed: list[dict[str, str]] | None = None,
) -> list[dict]:
    """Return direct old-ID -> canonical-ID aliases, with no mutation or fuzzy matching."""
    by_product_id = {_text(row.get("product_id")): row for row in rows}
    groups: dict[tuple, list[dict]] = defaultdict(list)
    aliases: dict[int, dict] = {}
    for row in rows:
        identity = _identity(row)
        quantities = _quantities(row)
        if identity is not None and any(quantities):
            # A known pack size/volume anchors the presentation; missing strip/unit
            # breakdowns alone must not keep an otherwise identical legacy row visible.
            package = quantities[:2] if any(quantities[:2]) else quantities
            groups[(*identity, *package)].append(row)
    for group in groups.values():
        if len(group) < 2 or _quantities_conflict(group):
            continue
        canonical, *duplicates = sorted(group, key=_canonical_rank)
        for duplicate in duplicates:
            aliases[duplicate["id"]] = {
                "duplicate_drug_id": duplicate["id"],
                "canonical_drug_id": canonical["id"],
                "reason": "EXACT_PRODUCT_IDENTITY",
            }
    for review in reviewed or []:
        old_pid = _text(review.get("duplicate_product_id"))
        new_pid = _text(review.get("canonical_product_id"))
        reason = _text(review.get("reason"))
        duplicate = by_product_id.get(old_pid)
        canonical = by_product_id.get(new_pid)
        if duplicate is None or canonical is None or old_pid == new_pid or not reason:
            raise ValueError("Reviewed duplicate alias has missing, identical, or unknown product IDs/reason.")
        if _reviewed_conflicts(duplicate, canonical):
            raise ValueError(f"Reviewed alias contains conflicting product identity: {old_pid} -> {new_pid}")
        if canonical["id"] in aliases:
            raise ValueError("Reviewed alias canonical target is itself a duplicate.")
        existing = aliases.get(duplicate["id"])
        if existing and existing["canonical_drug_id"] != canonical["id"]:
            raise ValueError("Reviewed alias conflicts with an automatically confirmed canonical record.")
        aliases[duplicate["id"]] = {
            "duplicate_drug_id": duplicate["id"],
            "canonical_drug_id": canonical["id"],
            "reason": reason,
        }
    duplicate_ids = set(aliases)
    if any(alias["canonical_drug_id"] in duplicate_ids for alias in aliases.values()):
        raise ValueError("Duplicate aliases must point directly to a visible canonical record.")
    return [aliases[key] for key in sorted(aliases)]
