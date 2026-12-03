"""Strict, read-only checks for a proposed product-level OTC import.

This module validates technical identity and existing review metadata. It never
creates pharmacist approval and does not enable symptom recommendations.
"""

import csv
import hashlib
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

PRODUCT_COLUMNS = {
    "otc_id", "trade_name", "ingredient_names", "form_group", "release_hint",
    "strength_raw", "adult_ok", "pediatric_only", "min_age_years", "max_age_years",
    "weight_min_kg", "max_duration_days", "sex_restriction", "as_in_leaflet",
    "needs_review", "review_reasons", "duplicate_of", "source",
    "verification_status", "reviewed_by", "reviewed_at",
}
LINK_COLUMNS = {
    "otc_id", "product_id", "otc_trade_name", "db_name", "db_ingredient_key",
    "db_strength", "db_form", "otc_form_group", "match_class", "strength_relation",
    "form_relation", "in_core", "verification_status", "reviewed_by", "reviewed_at",
    "needs_review", "review_reasons", "source",
}
_RELEASE = {
    "IMMEDIATE_OR_UNSPECIFIED": {"IMMEDIATE", "UNSPECIFIED"},
    "EXTENDED": {"EXTENDED"},
    "DELAYED": {"DELAYED"},
}
_NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
_AMOUNT = re.compile(
    rf"({_NUMBER})\s*(mg|mcg|ug|µg|g|gm|iu)"
    rf"(?:\s*/\s*({_NUMBER})?\s*(ml|l|spray|dose))?", re.IGNORECASE,
)
_PERCENT = re.compile(rf"({_NUMBER})\s*%\s*(w\s*/\s*v|w\s*/\s*w|v\s*/\s*v)?", re.IGNORECASE)
_MASS = {"mg": Decimal(1), "mcg": Decimal(".001"), "ug": Decimal(".001"),
         "µg": Decimal(".001"), "g": Decimal(1000), "gm": Decimal(1000)}


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def text(value: str | None) -> str:
    return (value or "").strip()


def boolean(value: str | None) -> bool | None:
    normalized = text(value).casefold()
    if not normalized:
        return None
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    raise ValueError("invalid boolean")


def number(value: str | None) -> Decimal | None:
    if not text(value):
        return None
    try:
        result = Decimal(text(value))
    except InvalidOperation as exc:
        raise ValueError("invalid numeric value") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("numeric value must be finite and nonnegative")
    return result


def reviewed(row: dict, today: date) -> bool:
    if not (text(row.get("reviewed_by")) and text(row.get("source"))):
        return False
    try:
        reviewed_at = date.fromisoformat(text(row.get("reviewed_at")))
    except ValueError:
        return False
    return row.get("verification_status") == "PHARMACIST_REVIEWED" and reviewed_at <= today


def read_csv(path: Path, required: set[str]) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"{path.name}: missing or duplicate header")
        missing = required - set(reader.fieldnames)
        if missing:
            raise ValueError(f"{path.name}: missing columns: {', '.join(sorted(missing))}")
        rows = []
        for index, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path.name}: malformed CSV record {index}")
            rows.append(row)
        return rows


def _safe_boolean(row: dict, key: str, reasons: list[str]) -> bool | None:
    try:
        return boolean(row.get(key))
    except ValueError:
        reasons.append(f"INVALID_{key.upper()}")
        return None


def _safe_number(row: dict, key: str, reasons: list[str]) -> Decimal | None:
    try:
        return number(row.get(key))
    except ValueError:
        reasons.append(f"INVALID_{key.upper()}")
        return None


def _components(value: str) -> Counter:
    def normalize(part: str) -> str:
        return "".join(ch for ch in unicodedata.normalize("NFKC", part).casefold() if ch.isalnum())

    return Counter(normalize(part) for part in value.split("+") if normalize(part))


def _strength(value: str) -> tuple[Fraction, str] | None:
    normalized = unicodedata.normalize("NFKC", text(value)).casefold().replace("μg", "ug")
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


def _parent_reasons(row: dict, today: date) -> tuple[list[str], list[str]]:
    reasons: list[str] = []
    if not text(row.get("otc_id")) or not text(row.get("trade_name")):
        reasons.append("MISSING_IDENTITY")
    if not reviewed(row, today):
        reasons.append("NOT_REVIEWED")
    if _safe_boolean(row, "needs_review", reasons) is not False:
        reasons.append("NEEDS_REVIEW")
    if text(row.get("review_reasons")) or text(row.get("duplicate_of")):
        reasons.append("UNRESOLVED_SOURCE_REVIEW")
    adult: list[str] = []
    if _safe_boolean(row, "adult_ok", adult) is not True:
        adult.append("ADULT_NOT_CONFIRMED")
    if _safe_boolean(row, "pediatric_only", adult) is not False:
        adult.append("PEDIATRIC_SCOPE_NOT_EXCLUDED")
    minimum = _safe_number(row, "min_age_years", adult)
    maximum = _safe_number(row, "max_age_years", adult)
    _safe_number(row, "weight_min_kg", adult)
    duration = _safe_number(row, "max_duration_days", adult)
    if minimum is None:
        adult.append("MIN_AGE_UNKNOWN")
    elif minimum > 18:
        adult.append("AGE_ABOVE_GENERIC_ADULT_GATE")
    if minimum is not None and maximum is not None and maximum < minimum:
        adult.append("INVERTED_AGE_RANGE")
    if duration is not None and duration != duration.to_integral_value():
        adult.append("DURATION_NOT_INTEGER")
    for key in ["max_age_years", "weight_min_kg", "max_duration_days", "sex_restriction"]:
        if text(row.get(key)):
            adult.append(f"UNENCODED_{key.upper()}")
    if _safe_boolean(row, "as_in_leaflet", adult) is not False:
        adult.append("LEAFLET_LIMITS_NOT_ENCODED")
    # Unknown metadata can be preserved as NULL; malformed metadata must not be
    # advertised as importable merely because recommendations are also blocked.
    reasons.extend(reason for reason in adult if reason.startswith("INVALID_") or reason in {
        "INVERTED_AGE_RANGE", "DURATION_NOT_INTEGER",
    })
    return reasons, adult


def validate(products_path: Path, links_path: Path, database: Path, today: date) -> dict:
    """Check existing approved CSVs against the actual catalog without writing it."""
    source_hashes = {"products": file_sha256(products_path), "links": file_sha256(links_path)}
    products = read_csv(products_path, PRODUCT_COLUMNS)
    links = read_csv(links_path, LINK_COLUMNS)
    before = file_sha256(database)
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.execute("PRAGMA query_only=ON")
        connection.row_factory = sqlite3.Row
        catalog = defaultdict(list)
        for row in connection.execute("SELECT * FROM drugs_normalized"):
            catalog[row["product_id"]].append(dict(row))
        query_only = connection.execute("PRAGMA query_only").fetchone()[0] == 1
    product_results = []
    eligible_parents = defaultdict(list)
    for row_number, row in enumerate(products, start=2):
        reasons, adult_reasons = _parent_reasons(row, today)
        result = {"row_number": row_number, "otc_id": row["otc_id"],
                  "reviewed": reviewed(row, today), "publication_eligible": not reasons,
                  "adult_metadata_eligible": not reasons and not adult_reasons,
                  "reasons": reasons, "adult_reasons": adult_reasons,
                  "runtime_symptom_eligible": False}
        product_results.append(result)
        if not reasons:
            eligible_parents[row["otc_id"]].append((row, result))
    canonical = {}
    for otc_id, parents in eligible_parents.items():
        if len(parents) == 1:
            canonical[otc_id] = parents[0]
        else:
            for _, result in parents:
                result["reasons"].append("AMBIGUOUS_CANONICAL_PARENT")
                result["publication_eligible"] = result["adult_metadata_eligible"] = False

    pairs = Counter((row["otc_id"], row["product_id"]) for row in links)
    link_results = []
    for row_number, row in enumerate(links, start=2):
        reasons: list[str] = []
        if not reviewed(row, today):
            reasons.append("LINK_NOT_REVIEWED")
        if _safe_boolean(row, "needs_review", reasons) is not False or text(row["review_reasons"]):
            reasons.append("LINK_NEEDS_REVIEW")
        if pairs[row["otc_id"], row["product_id"]] != 1:
            reasons.append("DUPLICATE_LINK")
        parent = canonical.get(row["otc_id"])
        if parent is None:
            reasons.append("NO_REVIEWED_CANONICAL_PARENT")
        matches = catalog.get(row["product_id"], [])
        drug = matches[0] if len(matches) == 1 else None
        if drug is None:
            reasons.append("CATALOG_ID_MISSING_OR_AMBIGUOUS")
        if (row["match_class"], row["strength_relation"], row["form_relation"]) != ("STRONG", "EQUAL", "OK"):
            reasons.append("LINK_NOT_STRONG_EXACT")
        if _safe_boolean(row, "in_core", reasons) is not True:
            reasons.append("LINK_NOT_CORE")
        quality: list[str] = []
        if drug:
            if not drug["in_core"] or drug["product_type"] != "MEDICINE":
                reasons.append("CURRENT_NOT_CORE_MEDICINE")
            for source, current in [("db_name", "name_en"), ("db_ingredient_key", "active_ingredient_key"),
                                    ("db_strength", "strength_display"), ("db_form", "dosage_form")]:
                if text(row[source]) != text(drug[current]):
                    reasons.append("STALE_" + source.upper())
            if drug["equivalence_status"] == "ACTIVE_CONFLICT":
                reasons.append("CURRENT_ACTIVE_CONFLICT")
            for key in ["needs_review", "possible_duplicate", "unavailable"]:
                if drug[key]:
                    quality.append("CURRENT_" + key.upper())
        if parent and drug:
            source = parent[0]
            if row["otc_trade_name"] != source["trade_name"] or row["otc_form_group"] != source["form_group"]:
                reasons.append("STALE_PARENT_IDENTITY")
            ingredients = _components(source["ingredient_names"])
            if not ingredients or ingredients != _components(drug["active_ingredient_key"] or ""):
                reasons.append("INGREDIENT_IDENTITY_NOT_EXACT")
            if source["form_group"] != drug["dosage_form"]:
                reasons.append("FORM_IDENTITY_NOT_EXACT")
            if drug["release_type"] not in _RELEASE.get(source["release_hint"], set()):
                reasons.append("RELEASE_NOT_COMPATIBLE")
            source_strength = _strength(source["strength_raw"])
            if source_strength is None or source_strength != _strength(drug["strength_display"] or ""):
                reasons.append("STRENGTH_IDENTITY_NOT_EXACT")
        eligible = not reasons
        adult_reasons = parent[1]["adult_reasons"][:] if parent else ["PARENT_UNAVAILABLE"]
        link_results.append({"row_number": row_number, "otc_id": row["otc_id"],
                             "product_id": row["product_id"], "drug_id": drug["id"] if drug else None,
                             "publication_eligible": eligible,
                             "adult_metadata_eligible": eligible and not adult_reasons,
                             "patient_candidate_after_future_gate": eligible and not adult_reasons and not quality,
                             "reasons": reasons, "adult_reasons": adult_reasons,
                             "current_product_exclusions": quality,
                             "runtime_symptom_eligible": False})
    after = file_sha256(database)
    if before != after:
        raise RuntimeError("Catalog changed during validation; discard the report and rerun")
    if source_hashes != {"products": file_sha256(products_path), "links": file_sha256(links_path)}:
        raise RuntimeError("OTC input changed during validation; discard the report and rerun")
    return {
        "schema_version": 1, "validation_date": today.isoformat(),
        "mode": "read_only_preparation", "models_approval_pending": True,
        "runtime_symptom_eligible": False, "runtime_blockers": [
            "OTC_MODELS_AND_MIGRATION_REQUIRE_OWNER_APPROVAL",
            "PRODUCT_LEVEL_CHAT_GATE_NOT_ENABLED", "TRIAGE_REQUIRES_ACTUAL_PHARMACIST_REVIEW",
        ],
        "database_sha256_before": before, "database_sha256_after": after,
        "query_only": query_only,
        "source_sha256": source_hashes,
        "statistics": {
            "products": len(products), "reviewed_product_rows": sum(row["reviewed"] for row in product_results),
            "publication_products": sum(row["publication_eligible"] for row in product_results),
            "adult_metadata_products": sum(row["adult_metadata_eligible"] for row in product_results),
            "links": len(links), "publication_links": sum(row["publication_eligible"] for row in link_results),
            "adult_metadata_links": sum(row["adult_metadata_eligible"] for row in link_results),
            "future_gate_candidates": sum(row["patient_candidate_after_future_gate"] for row in link_results),
            "runtime_eligible": 0,
        },
        "products": product_results, "links": link_results,
    }
