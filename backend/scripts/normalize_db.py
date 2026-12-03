"""Atomic, validated SQLite catalog builder for Dawai (Layer 4).

Usage (from backend/):
  python -m scripts.normalize_db --input ..\\data\\processed --out ..\\data\\dawai.db \
      --version 2026-11-28 [--data-updated-at 2026-11-28] \
      [--source-name "dwaprices + egyptian_drugs (merged)"] \
      [--safety-dir ..\\data\\incoming\\safety]

Exit codes:
  0: build and atomic publish succeeded
  1: path, format detection, importer, or validation error
  2: publish error (e.g. target DB file locked by running API server)
"""

import argparse
import os
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import insert, text
from sqlalchemy.orm import sessionmaker

from app.catalog_identity import confirmed_duplicate_aliases, read_reviewed_aliases
from app.config import REPO_ROOT
from app.database import Base, make_write_engine
from app.models import (
    SCHEMA_VERSION,
    DatasetMeta,
    Drug,
    DrugDuplicateAlias,
    DrugIngredient,
    DrugInteraction,
    DrugTherapeuticUse,
    SafetyFlag,
)

from .importers.base import ImporterError, detect
from .importers.dawai_csv import (
    ALLOWED_RELEASE_TYPES,
    MAX_SAFE_JS_INT,
    _d,
    compute_files_sha256,
    import_format_a,
)
from .importers.safety_csv import load_interactions_csv, load_safety_csvs

MAX_INVALID_RATIO = 0.005
BULK_CHUNK_SIZE = 2000
LICENSE_NOTE = "UNRESOLVED - see data/processed/README (A).md"
DEFAULT_SOURCE_NAME = "dwaprices + egyptian_drugs (merged)"


class PublishError(Exception):
    """Raised when the validated temporary DB cannot be atomically published."""


@dataclass
class BuildReport:
    total: int
    core: int
    excluded: int
    missing_price: int
    no_equivalence_key: int
    stale_prices: int
    flags: int
    dropped_by_reason: dict[str, int]
    duplicate_rows_skipped: int
    source_sha256: str
    source_files: list[str]
    elapsed_seconds: float
    warnings: list[str]
    interactions: int = 0
    confirmed_duplicates: int = 0


def _is_protected_output_path(out_path: Path, input_dir: Path) -> bool:
    protected_dirs = (
        (REPO_ROOT / "data" / "processed").resolve(),
        (REPO_ROOT / "data" / "incoming").resolve(),
        input_dir.resolve(),
    )
    for protected in protected_dirs:
        if out_path == protected or out_path.is_relative_to(protected):
            return True
    parts = [p.lower() for p in out_path.parts]
    for idx in range(len(parts) - 2):
        if parts[idx] == "data" and parts[idx + 1] in ("processed", "incoming"):
            return True
    return False


def validate_paths(
    input_dir: Path,
    out_path: Path,
    safety_dir: Path | None = None,
) -> tuple[Path, Path, Path | None]:
    """Resolve and validate CLI paths so source data is never overwritten."""
    resolved_input = input_dir.resolve()
    resolved_out = out_path.resolve()
    resolved_safety = safety_dir.resolve() if safety_dir is not None else None

    if not resolved_input.is_dir():
        raise ImporterError("Input path must be an existing directory.")
    if not resolved_out.parent.is_dir():
        raise ImporterError("Output parent directory does not exist.")
    if resolved_out.is_dir():
        raise ImporterError("Output path must be a file path, not a directory.")
    if _is_protected_output_path(resolved_out, resolved_input):
        raise ImporterError(
            "Refusing to write output inside data/processed/, data/incoming/, or input directory."
        )
    return resolved_input, resolved_out, resolved_safety


def validate_drugs_in_memory(
    drugs: list[dict],
    dropped_by_reason: dict[str, int],
    total_raw_rows: int,
) -> list[dict]:
    """Verify domain and DB constraints in memory before creating any DB file."""
    valid: list[dict] = []
    seen_ids: set[int] = set()
    seen_pids: set[str] = set()

    for row in drugs:
        reason: str | None = None
        drug_id = row.get("id")
        pid = row.get("product_id")
        name_en = row.get("name_en")
        price = row.get("price_egp")
        price_missing = row.get("price_missing")
        release_type = row.get("release_type")

        if not isinstance(drug_id, int) or not (1 <= drug_id < MAX_SAFE_JS_INT):
            reason = "invalid_id"
        elif not pid:
            reason = "missing_product_id"
        elif drug_id in seen_ids or pid in seen_pids:
            reason = "duplicate_key"
        elif not name_en:
            reason = "missing_name_en"
        elif price is not None and price <= 0:
            reason = "non_positive_price"
        elif bool(price_missing) != (price is None):
            reason = "price_missing_inconsistent"
        elif release_type not in ALLOWED_RELEASE_TYPES:
            reason = "invalid_release_type"

        if reason is not None:
            dropped_by_reason[reason] = dropped_by_reason.get(reason, 0) + 1
            continue

        seen_ids.add(drug_id)
        seen_pids.add(pid)
        valid.append(row)

    if total_raw_rows == 0 or not valid:
        raise ImporterError("Validation failed: dataset contains 0 valid drug rows.")

    total_dropped = sum(dropped_by_reason.values())
    if total_dropped / total_raw_rows > MAX_INVALID_RATIO:
        raise ImporterError(
            f"Validation failed: {total_dropped} of {total_raw_rows} rows invalid "
            f"(exceeds 0.5% threshold). Reasons: {dropped_by_reason}"
        )
    return valid


_FORM_VARIANT_AR: dict[str, str] = {
    "TABLET": "قرص عادي",
    "CAPSULE": "كبسولة عادية",
    "SYRUP": "شراب",
    "SUSPENSION": "معلق",
    "CREAM": "كريم",
    "OINTMENT": "مرهم",
    "GEL": "جل",
    "LOTION": "لوشن",
    "DROPS": "نقط / قطرة",
    "INJECTION": "حقن",
    "SPRAY": "بخاخ",
    "SACHET": "أكياس",
    "SUPPOSITORY": "لبوس",
    "INHALER": "استنشاق",
    "SHAMPOO": "شامبو",
    "SOAP": "صابون",
    "WASH": "غسول",
    "POWDER": "بودرة",
    "SOLUTION": "محلول",
    "PATCH": "لصقة",
}

_SINGLE_CONTAINER_FORMS = frozenset({
    "SYRUP",
    "SUSPENSION",
    "CREAM",
    "OINTMENT",
    "GEL",
    "LOTION",
    "SHAMPOO",
    "WASH",
    "SOLUTION",
    "DROPS",
    "SPRAY",
    "INHALER",
    "SOAP",
})

_SOLID_UNIT_FORMS = frozenset({"TABLET", "CAPSULE", "SUPPOSITORY", "SACHET", "PATCH"})


_EQUIV_REASON_AR: dict[str, str] = {
    "NO_STRENGTH": "غير قابل للمقارنة (ينقصه التركيز)",
    "COMBO_STRENGTH_UNMAPPED": "غير قابل للمقارنة (تركيبة متعددة غير مفصلة التركيز)",
    "NO_INGREDIENT": "غير قابل للمقارنة (تنقصه المادة الفعالة)",
    "NO_FORM": "غير قابل للمقارنة (الشكل الصيدلي غير محدد)",
    "NO_ROUTE": "غير قابل للمقارنة (مسار الإعطاء غير محدد)",
    "NO_RELEASE": "غير قابل للمقارنة (نوع الإطلاق غير محدد)",
    "RELEASE_RISK": "غير قابل للمقارنة (نوع الإطلاق غير مؤكد)",
    "UNAVAILABLE_MARKER": "غير قابل للمقارنة (منتج غير متوفر)",
    "POSSIBLE_DUPLICATE": "غير قابل للمقارنة (سجل مكرر محتمل)",
    "ACTIVE_CONFLICT": "غير قابل للمقارنة (تضارب بالمادة الفعالة)",
    "STRENGTH_CONFLICT": "غير قابل للمقارنة (تضارب بالتركيز)",
}

_COUNTED_COMPARE_FORMS = frozenset({"TABLET", "CAPSULE", "SUPPOSITORY", "SACHET", "INJECTION"})


def _materialize_clean_display_fields(drugs: list[dict]) -> list[dict]:
    """Eliminate ALL NULL/empty cells across ALL columns of drugs_normalized in SQLite.

    Every absent or non-applicable value receives an explicit Arabic explanation of WHY
    it is absent (e.g. 'لا ينطبق (أقراص/كبسولات)', 'لم يتغير السعر المسجل',
    'غير مسجل بالمصدر'), while DisplayFloat/DisplayInt/DisplayDate and backend engine
    guards transparently decode those explanatory labels back to None for the API,
    Pydantic schemas, and Grade A/B/C/D matching.
    """
    live_cutoff = date(2026, 11, 30)
    out: list[dict] = []
    for raw in drugs:
        d = dict(raw)
        pt = (d.get("product_type") or "MEDICINE").upper()
        df = (d.get("dosage_form") or "OTHER").upper()
        ak_raw = d.get("active_ingredient_key") or ""
        price_raw = d.get("price_egp")
        old_price_raw = d.get("old_price_egp")
        pack_raw = d.get("pack_size")
        pv_raw = d.get("price_verified_at")
        eq_status = (d.get("equivalence_status") or "").upper()

        if not d.get("name_ar"):
            d["name_ar"] = d["name_en"]
            d["name_ar_normalized"] = d["name_normalized"]

        if not d.get("dosage_form"):
            d["dosage_form"] = "OTHER"
            df = "OTHER"

        if not ak_raw:
            if pt == "COSMETIC":
                d["active_ingredient_key"] = "لا ينطبق (مستحضر تجميل وعناية)"
            elif pt == "MEDICAL_DEVICE":
                d["active_ingredient_key"] = "لا ينطبق (مستلزم طبي)"
            elif pt == "NUTRITION":
                d["active_ingredient_key"] = "تركيبة تغذية (راجع العبوة)"
            elif pt == "SUPPLEMENT":
                d["active_ingredient_key"] = "تركيبة مكمل غذائي (غير مفصلة بالمصدر)"
            elif pt == "EXCLUDED":
                d["active_ingredient_key"] = "لا ينطبق (سجل مستبعد)"
            else:
                d["active_ingredient_key"] = "غير مسجلة بالمصدر"

        if not d.get("strength_display"):
            if pt == "COSMETIC":
                d["strength_display"] = "لا ينطبق (مستحضر تجميل)"
            elif pt == "MEDICAL_DEVICE":
                d["strength_display"] = "لا ينطبق (مستلزم طبي)"
            elif pt == "SUPPLEMENT":
                d["strength_display"] = "تركيبة مكمل غذائي"
            elif pt == "NUTRITION":
                d["strength_display"] = "تركيبة تغذية"
            elif pt == "EXCLUDED":
                d["strength_display"] = "لا ينطبق"
            elif "+" in ak_raw:
                d["strength_display"] = "تركيبة متعددة"
            else:
                d["strength_display"] = "غير مسجل بالمصدر"

        if not d.get("strength_key"):
            if pt == "COSMETIC":
                d["strength_key"] = "لا ينطبق (مستحضر تجميل)"
            elif pt == "MEDICAL_DEVICE":
                d["strength_key"] = "لا ينطبق (مستلزم طبي)"
            elif pt == "SUPPLEMENT":
                d["strength_key"] = "لا ينطبق (تركيبة مكمل غذائي)"
            elif pt == "NUTRITION":
                d["strength_key"] = "لا ينطبق (منتج تغذية)"
            elif pt == "EXCLUDED":
                d["strength_key"] = "لا ينطبق (سجل مستبعد)"
            elif "+" in ak_raw:
                d["strength_key"] = "تركيبة متعددة (تركيز غير مفصل بالمصدر)"
            else:
                d["strength_key"] = "غير مسجل بالمصدر"

        if not d.get("volume"):
            if df in ("TABLET", "CAPSULE"):
                d["volume"] = "لا ينطبق (أقراص/كبسولات)"
            elif df in ("SUPPOSITORY", "SACHET", "PATCH"):
                d["volume"] = "لا ينطبق (وحدات مفردة)"
            elif pt == "MEDICAL_DEVICE":
                d["volume"] = "لا ينطبق (مستلزم طبي)"
            elif pt == "EXCLUDED":
                d["volume"] = "لا ينطبق"
            else:
                d["volume"] = "الحجم غير مسجل بالمصدر"

        if not d.get("form_variant"):
            d["form_variant"] = _FORM_VARIANT_AR.get(df, "قياسي")

        if not d.get("strength_denominator"):
            if pt in ("COSMETIC", "MEDICAL_DEVICE", "EXCLUDED"):
                d["strength_denominator"] = "لا ينطبق"
            elif df in _SOLID_UNIT_FORMS:
                d["strength_denominator"] = "لكل وحدة"
            else:
                d["strength_denominator"] = "غير محدد بالمصدر"

        if not d.get("route"):
            d["route"] = "UNSPECIFIED"

        if not d.get("manufacturer"):
            d["manufacturer"] = "غير مسجل بالمصدر"

        if not d.get("category"):
            if pt == "COSMETIC":
                d["category"] = "Skin & Hair Care"
            elif pt == "SUPPLEMENT":
                d["category"] = "Dietary supplement"
            elif pt == "NUTRITION":
                d["category"] = "Infant Formula & Nutrition"
            elif pt == "MEDICAL_DEVICE":
                d["category"] = "Medical Devices & Supplies"
            elif pt == "EXCLUDED":
                d["category"] = "Excluded / System"
            else:
                d["category"] = "غير مصنف"

        if not d.get("dispensing_status"):
            d["dispensing_status"] = (
                "OTC" if pt in ("COSMETIC", "SUPPLEMENT", "NUTRITION", "MEDICAL_DEVICE") else "UNKNOWN"
            )

        if not d.get("equivalence_status"):
            d["equivalence_status"] = "NOT_MEDICINE" if pt != "MEDICINE" else "NOT_GRADEABLE"
            eq_status = d["equivalence_status"]

        if not d.get("equivalence_key"):
            if eq_status == "NOT_MEDICINE" or pt != "MEDICINE":
                if pt == "COSMETIC":
                    d["equivalence_key"] = "لا ينطبق (مستحضر تجميل - ليس دواء)"
                elif pt == "SUPPLEMENT":
                    d["equivalence_key"] = "لا ينطبق (مكمل غذائي - ليس دواء)"
                elif pt == "NUTRITION":
                    d["equivalence_key"] = "لا ينطبق (منتج تغذية - ليس دواء)"
                elif pt == "MEDICAL_DEVICE":
                    d["equivalence_key"] = "لا ينطبق (مستلزم طبي - ليس دواء)"
                elif pt == "EXCLUDED":
                    d["equivalence_key"] = "لا ينطبق (سجل مستبعد)"
                else:
                    d["equivalence_key"] = "لا ينطبق (ليس دواء)"
            else:
                d["equivalence_key"] = _EQUIV_REASON_AR.get(eq_status, "غير قابل للمقارنة")

        # Pricing, pack economics, and date explanatory reasons (decoded back to None by DisplayFloat/Int/Date)
        if not d.get("price_status_ar"):
            if price_raw is None:
                d["price_status_ar"] = "غير متوفر / غير مسعّر" if d.get("unavailable") else "غير مسعّر"
            elif isinstance(pv_raw, date) and pv_raw >= live_cutoff:
                d["price_status_ar"] = "مؤكد لايف 2026"
            elif not d.get("price_stale"):
                d["price_status_ar"] = "سعر حديث"
            else:
                d["price_status_ar"] = "سعر قديم يحتاج مراجعة"

        if price_raw is None:
            d["price_egp"] = "غير متوفر / استيراد غير مسجل" if d.get("unavailable") else "غير مسعّر بالمصدر"

        if old_price_raw is None:
            d["old_price_egp"] = "لا ينطبق (غير مسعّر)" if price_raw is None else "لم يتغير السعر المسجل"

        if d.get("price_updated_at") is None:
            d["price_updated_at"] = "لا ينطبق (غير مسعّر)" if price_raw is None else "تاريخ التحديث غير مسجل بالمصدر"

        if pv_raw is None:
            d["price_verified_at"] = (
                "لا ينطبق (غير مسعّر)" if price_raw is None else "لم يتم التحقق لايف من الصيدليات بعد"
            )

        if not d.get("pack_size_display"):
            if pack_raw is not None:
                d["pack_size_display"] = f"{pack_raw} وحدة"
            elif df in _SINGLE_CONTAINER_FORMS:
                d["pack_size_display"] = "عبوة واحدة"
            elif pt in ("MEDICAL_DEVICE", "EXCLUDED"):
                d["pack_size_display"] = "لا ينطبق"
            else:
                d["pack_size_display"] = "عدد الوحدات غير مسجل"

        if pack_raw is None:
            if df in _SINGLE_CONTAINER_FORMS:
                d["pack_size"] = "لا ينطبق (عبوة واحدة)"
            elif pt in ("MEDICAL_DEVICE", "EXCLUDED"):
                d["pack_size"] = "لا ينطبق (مستلزم / سجل مستبعد)"
            else:
                d["pack_size"] = "عدد الوحدات غير مسجل بالمصدر"

        if d.get("unit_price_egp") is None:
            if price_raw is None:
                d["unit_price_egp"] = "لا ينطبق (غير مسعّر)"
            elif df in _SINGLE_CONTAINER_FORMS:
                d["unit_price_egp"] = "لا ينطبق (يُباع كعبوة واحدة)"
            elif pt in ("MEDICAL_DEVICE", "EXCLUDED"):
                d["unit_price_egp"] = "لا ينطبق"
            else:
                d["unit_price_egp"] = "لا ينطبق (عدد الوحدات غير مسجل)"

        if d.get("units_major") is None:
            if df in _SINGLE_CONTAINER_FORMS:
                d["units_major"] = "لا ينطبق (عبوة واحدة)"
            elif pt in ("MEDICAL_DEVICE", "EXCLUDED"):
                d["units_major"] = "لا ينطبق"
            else:
                d["units_major"] = "غير مسجل بالمصدر"

        if d.get("units_minor") is None:
            if df in _SINGLE_CONTAINER_FORMS:
                d["units_minor"] = "لا ينطبق (عبوة واحدة)"
            elif pt in ("MEDICAL_DEVICE", "EXCLUDED"):
                d["units_minor"] = "لا ينطبق"
            else:
                d["units_minor"] = "غير مسجل بالمصدر"

        if price_raw is None:
            cmp_reason = "لا ينطبق (غير مسعّر)"
        elif pt in ("MEDICAL_DEVICE", "EXCLUDED"):
            cmp_reason = "لا ينطبق (ليس دواء)"
        elif df in _COUNTED_COMPARE_FORMS:
            cmp_reason = "لا ينطبق (عدد الوحدات غير مسجل)"
        else:
            cmp_reason = "لا ينطبق (الحجم غير مسجل)"

        if not d.get("compare_basis"):
            d["compare_basis"] = cmp_reason

        if d.get("compare_price_egp") is None:
            d["compare_price_egp"] = cmp_reason

        if not d.get("barcode"):
            d["barcode"] = "غير مسجل بالمصدر"

        if not d.get("image_url"):
            d["image_url"] = "لا توجد صورة متاحة بالمصادر"

        if not d.get("source_url"):
            d["source_url"] = "مصدر محلي (egyptian_drugs - بدون رابط)"

        if not d.get("usage_ar"):
            if pt == "COSMETIC":
                d["usage_ar"] = "مستحضر عناية وتجميل للاستخدام الظاهري وفقاً لإرشادات العبوة."
            elif pt == "SUPPLEMENT":
                d["usage_ar"] = "مكمل غذائي لدعم الصحة العامة وفقاً لإرشادات العبوة أو الصيدلي."
            elif pt == "NUTRITION":
                d["usage_ar"] = "منتج تغذية متوازن للاستخدام وفقاً لإرشادات العبوة أو الطبيب."
            elif pt == "MEDICAL_DEVICE":
                d["usage_ar"] = "مستلزم طبي للاستخدام وفقاً لتعليمات الاستخدام المرفقة أو إرشادات الطبيب."
            elif pt == "EXCLUDED":
                d["usage_ar"] = "لا ينطبق."
            else:
                d["usage_ar"] = "يُستخدم وفقاً لتوجيهات الطبيب أو الصيدلي."
            if not d.get("usage_source"):
                d["usage_source"] = "general"
        elif not d.get("usage_source"):
            d["usage_source"] = "direct"

        if not d.get("pharmacology_en"):
            if pt == "COSMETIC":
                d["pharmacology_en"] = "Cosmetic / personal care product for external use."
            elif pt == "SUPPLEMENT":
                d["pharmacology_en"] = "Dietary supplement; refer to product label for full nutritional profile."
            elif pt == "NUTRITION":
                d["pharmacology_en"] = "Nutritional / infant formula product; refer to product label."
            elif pt == "MEDICAL_DEVICE":
                d["pharmacology_en"] = "Medical device / supply; follow included instructions for use."
            elif pt == "EXCLUDED":
                d["pharmacology_en"] = "Not applicable."
            else:
                d["pharmacology_en"] = "Refer to package insert for full pharmacological profile."
            if not d.get("pharmacology_source"):
                d["pharmacology_source"] = "general"
        elif not d.get("pharmacology_source"):
            d["pharmacology_source"] = "direct"

        if not d.get("overview_ar"):
            d["overview_ar"] = f"{d['name_ar']} ({d['name_en']})."
        if not d.get("ingredients_ar"):
            d["ingredients_ar"] = (
                f"• المادة الفعالة المسجلة: {ak_raw.replace('+', ' + ')}."
                if ak_raw
                else "• راجع العبوة أو النشرة الداخلية لمعرفة المكونات الكاملة."
            )
        if not d.get("dosage_ar"):
            d["dosage_ar"] = "• يجب مراجعة الطبيب أو الصيدلي لتحديد الجرعة وطريقة الاستخدام المناسبة."
        if not d.get("side_effects_ar"):
            d["side_effects_ar"] = "• راجع النشرة الداخلية واستشر الطبيب أو الصيدلي عند ظهور أي أعراض غير معتادة."
        if not d.get("contraindications_ar"):
            d["contraindications_ar"] = "• فرط الحساسية لأي من مكونات المنتج."
        if not d.get("warnings_ar"):
            d["warnings_ar"] = "• استشر الطبيب أو الصيدلي قبل الاستخدام في حالات الحمل أو الرضاعة أو الأمراض المزمنة."

        out.append(d)
    return out


def _cleanup_temp_files(tmp_path: Path) -> None:
    for suffix in ("", "-wal", "-shm", "-journal"):
        candidate = Path(f"{tmp_path}{suffix}")
        if candidate.exists():
            try:
                candidate.unlink()
            except OSError:
                pass


def build_database(
    *,
    input_dir: Path,
    out_path: Path,
    version: str,
    data_updated_at: str | None = None,
    source_name: str = DEFAULT_SOURCE_NAME,
    safety_dir: Path | None = None,
) -> BuildReport:
    """Detect format, import, validate, build temp SQLite DB, and publish atomically."""
    started = time.perf_counter()
    resolved_input, resolved_out, resolved_safety = validate_paths(input_dir, out_path, safety_dir)

    fmt = detect(resolved_input)
    if fmt != "format_a":
        raise ImporterError(f"Unsupported format: {fmt}")

    dataset = import_format_a(resolved_input)
    safety_flags, safety_files, safety_warnings = load_safety_csvs(resolved_safety)
    interactions, interaction_files = load_interactions_csv(resolved_safety)

    all_source_paths: list[Path] = [resolved_input / name for name in dataset.source_files]
    all_source_paths.extend(safety_files)
    all_source_paths.extend(interaction_files)
    alias_source = resolved_input / "manual_duplicate_aliases.csv"
    if alias_source.is_file():
        all_source_paths.append(alias_source)
    source_files = sorted(p.name for p in all_source_paths)
    source_sha256 = compute_files_sha256(all_source_paths)

    dropped_by_reason = dict(dataset.dropped_by_reason)
    valid_drugs = validate_drugs_in_memory(
        dataset.drugs,
        dropped_by_reason,
        dataset.total_raw_rows,
    )

    try:
        duplicate_aliases = confirmed_duplicate_aliases(valid_drugs, read_reviewed_aliases(alias_source))
    except ValueError as exc:
        raise ImporterError(str(exc)) from exc
    duplicate_ids = {alias["duplicate_drug_id"] for alias in duplicate_aliases}
    core_count = sum(1 for r in valid_drugs if r["in_core"])
    excluded_count = len(valid_drugs) - core_count
    missing_price = sum(1 for r in valid_drugs if r["price_missing"])
    no_equiv = sum(1 for r in valid_drugs if r["equivalence_key"] is None)
    stale_prices = sum(1 for r in valid_drugs if r["price_stale"])

    tmp_path = resolved_out.parent / f".{resolved_out.name}.tmp-{os.getpid()}"
    _cleanup_temp_files(tmp_path)

    # Snapshot FTS5 index rows from raw structured fields BEFORE filling human-readable fallbacks
    # so FTS searches never match generic fallback labels like "غير محدد" or "غير مصنف".
    fts_rows = [
        {
            "drug_id": d["id"],
            "name_normalized": d.get("name_normalized") or "",
            "name_ar_normalized": d.get("name_ar_normalized") or "",
            "active_ingredient_key": (d.get("active_ingredient_key") or "").replace("+", " "),
            "category": d.get("category") or "",
            "manufacturer": d.get("manufacturer") or "",
            "usage_ar": d.get("usage_ar") or "",
            "pharmacology_en": d.get("pharmacology_en") or "",
            "therapeutic_uses_text": " ".join(d.get("therapeutic_uses") or []),
        }
        for d in valid_drugs
        if d["id"] not in duplicate_ids
    ]
    materialized_drugs = _materialize_clean_display_fields(valid_drugs)

    engine = make_write_engine(f"sqlite:///{tmp_path.as_posix()}")
    try:
        Base.metadata.create_all(engine)
        session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        with session_factory() as db:
            for idx in range(0, len(materialized_drugs), BULK_CHUNK_SIZE):
                db.execute(insert(Drug), materialized_drugs[idx : idx + BULK_CHUNK_SIZE])

            if duplicate_aliases:
                db.execute(insert(DrugDuplicateAlias), duplicate_aliases)

            # Populate normalized relational index tables (drug_ingredients & drug_therapeutic_uses)
            ing_rows: list[dict] = []
            use_rows: list[dict] = []
            for d in valid_drugs:
                did = d["id"]
                seen_ing: set[str] = set()
                for ing in d.get("active_ingredients") or []:
                    ing_k = ing.strip()
                    if ing_k and ing_k not in seen_ing:
                        seen_ing.add(ing_k)
                        ing_rows.append({"drug_id": did, "ingredient_key": ing_k})
                seen_use: set[str] = set()
                for uname in d.get("therapeutic_uses") or []:
                    u_k = uname.strip()
                    if u_k and u_k not in seen_use:
                        seen_use.add(u_k)
                        use_rows.append({"drug_id": did, "use_name": u_k})

            if ing_rows:
                for idx in range(0, len(ing_rows), BULK_CHUNK_SIZE):
                    db.execute(insert(DrugIngredient), ing_rows[idx : idx + BULK_CHUNK_SIZE])
            if use_rows:
                for idx in range(0, len(use_rows), BULK_CHUNK_SIZE):
                    db.execute(insert(DrugTherapeuticUse), use_rows[idx : idx + BULK_CHUNK_SIZE])

            if safety_flags:
                for idx in range(0, len(safety_flags), BULK_CHUNK_SIZE):
                    db.execute(insert(SafetyFlag), safety_flags[idx : idx + BULK_CHUNK_SIZE])
            if interactions:
                for idx in range(0, len(interactions), BULK_CHUNK_SIZE):
                    db.execute(insert(DrugInteraction), interactions[idx : idx + BULK_CHUNK_SIZE])
            db.add(
                DatasetMeta(
                    id=1,
                    schema_version=SCHEMA_VERSION,
                    data_source=source_name,
                    license_note=LICENSE_NOTE,
                    data_updated_at=_d(data_updated_at),
                    loaded_at=datetime.now(timezone.utc),
                    row_count=len(valid_drugs),
                    core_count=core_count,
                    excluded_count=excluded_count,
                    flags_count=len(safety_flags),
                    source_sha256=source_sha256,
                    source_files=",".join(source_files),
                    version=version,
                )
            )
            db.commit()

            # Build SQLite FTS5 full-text search index (Arabic + English + uses + pharmacology)
            db.execute(
                text(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS drugs_fts USING fts5(
                        drug_id UNINDEXED,
                        name_normalized,
                        name_ar_normalized,
                        active_ingredient_key,
                        category,
                        manufacturer,
                        usage_ar,
                        pharmacology_en,
                        therapeutic_uses_text,
                        tokenize='unicode61'
                    )
                    """
                )
            )
            for idx in range(0, len(fts_rows), BULK_CHUNK_SIZE):
                db.execute(
                    text(
                        """
                        INSERT INTO drugs_fts (
                            drug_id, name_normalized, name_ar_normalized, active_ingredient_key,
                            category, manufacturer, usage_ar, pharmacology_en, therapeutic_uses_text
                        ) VALUES (
                            :drug_id, :name_normalized, :name_ar_normalized, :active_ingredient_key,
                            :category, :manufacturer, :usage_ar, :pharmacology_en, :therapeutic_uses_text
                        )
                        """
                    ),
                    fts_rows[idx : idx + BULK_CHUNK_SIZE],
                )
            db.commit()

            # Create human-readable SQLite VIEW aligned with drugs_normalized (without price_source)
            db.execute(
                text(
                    """
                    CREATE VIEW IF NOT EXISTS v_drugs_clean AS
                    SELECT
                        id,
                        product_id,
                        name_en,
                        name_ar,
                        product_type,
                        active_ingredient_key,
                        strength_display,
                        dosage_form,
                        form_variant,
                        strength_denominator,
                        release_type,
                        route,
                        CASE
                            WHEN price_missing = 0 AND price_egp IS NOT NULL AND typeof(price_egp) != 'text'
                                THEN CAST(price_egp AS TEXT) || ' ج.م'
                            ELSE CAST(price_egp AS TEXT)
                        END AS price_display,
                        CASE
                            WHEN old_price_egp IS NOT NULL AND typeof(old_price_egp) != 'text'
                                THEN CAST(old_price_egp AS TEXT) || ' ج.م'
                            ELSE CAST(old_price_egp AS TEXT)
                        END AS old_price_display,
                        pack_size_display,
                        volume AS volume_display,
                        manufacturer,
                        category,
                        barcode,
                        overview_ar,
                        ingredients_ar,
                        usage_ar,
                        dosage_ar,
                        side_effects_ar,
                        contraindications_ar,
                        warnings_ar,
                        pharmacology_en,
                        image_url,
                        equivalence_key AS equivalence_display,
                        dispensing_status,
                        in_core,
                        unavailable,
                        CAST(price_updated_at AS TEXT) AS price_updated_at,
                        CAST(price_verified_at AS TEXT) AS price_verified_at,
                        price_status_ar
                    FROM drugs_normalized
                    WHERE id NOT IN (SELECT duplicate_drug_id FROM drug_duplicate_aliases)
                    """
                )
            )
            db.commit()

        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            integrity = conn.exec_driver_sql("PRAGMA integrity_check").scalar()
            if str(integrity).lower() != "ok":
                raise ImporterError(f"SQLite integrity_check failed: {integrity}")
            journal_mode = conn.exec_driver_sql("PRAGMA journal_mode=DELETE").scalar()
            if str(journal_mode).lower() != "delete":
                raise ImporterError(f"Failed to set PRAGMA journal_mode=DELETE (got {journal_mode}).")
            conn.exec_driver_sql("VACUUM")
    except Exception:
        engine.dispose()
        _cleanup_temp_files(tmp_path)
        raise
    else:
        engine.dispose()

    last_perm_exc: PermissionError | None = None
    for attempt in range(4):
        try:
            os.replace(tmp_path, resolved_out)
            last_perm_exc = None
            break
        except PermissionError as exc:
            last_perm_exc = exc
            if attempt < 3:
                time.sleep(0.2)
        except OSError as exc:
            _cleanup_temp_files(tmp_path)
            raise PublishError(f"Failed to publish database: {exc}") from exc
    if last_perm_exc is not None:
        _cleanup_temp_files(tmp_path)
        raise PublishError("Stop the API server and re-run.") from last_perm_exc

    elapsed = time.perf_counter() - started
    return BuildReport(
        total=len(valid_drugs),
        core=core_count,
        excluded=excluded_count,
        missing_price=missing_price,
        no_equivalence_key=no_equiv,
        stale_prices=stale_prices,
        flags=len(safety_flags),
        dropped_by_reason=dropped_by_reason,
        duplicate_rows_skipped=dataset.duplicate_rows_skipped,
        source_sha256=source_sha256,
        source_files=source_files,
        elapsed_seconds=elapsed,
        warnings=safety_warnings,
        interactions=len(interactions),
        confirmed_duplicates=len(duplicate_aliases),
    )


def _print_report(report: BuildReport) -> None:
    for warning in report.warnings:
        print(warning)
    print(f"Total drugs:        {report.total}")
    print(f"Core drugs:         {report.core}")
    print(f"Excluded drugs:     {report.excluded}")
    print(f"Missing price:      {report.missing_price}")
    print(f"No equivalence_key: {report.no_equivalence_key}")
    print(f"Stale prices:       {report.stale_prices}")
    print(f"Safety flags:       {report.flags}")
    print(f"Interactions:       {report.interactions}")
    print(f"Duplicates skipped: {report.duplicate_rows_skipped}")
    print(f"Confirmed aliases:  {report.confirmed_duplicates}")
    print(f"Dropped by reason:  {report.dropped_by_reason or {}}")
    print(f"Source files:       {','.join(report.source_files)}")
    print(f"Source SHA-256:     {report.source_sha256}")
    print(f"Elapsed:            {report.elapsed_seconds:.2f}s")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and atomically publish Dawai SQLite DB.")
    parser.add_argument("--input", required=True, type=Path, dest="input_dir")
    parser.add_argument("--out", required=True, type=Path, dest="out_path")
    parser.add_argument("--version", default=date.today().isoformat())
    parser.add_argument("--data-updated-at", default=None)
    parser.add_argument("--source-name", default=DEFAULT_SOURCE_NAME)
    parser.add_argument("--safety-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        report = build_database(
            input_dir=args.input_dir,
            out_path=args.out_path,
            version=args.version,
            data_updated_at=args.data_updated_at,
            source_name=args.source_name,
            safety_dir=args.safety_dir,
        )
    except ImporterError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except PublishError as exc:
        print(f"PUBLISH ERROR: {exc}", file=sys.stderr)
        return 2

    _print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
