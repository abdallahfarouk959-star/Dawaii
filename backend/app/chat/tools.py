"""The only path from chat to data: deterministic fact builders."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..engines.safety import get_flags
from ..engines.substitute import AlternativesResult
from ..models import Drug
from .verifier import Fact

FORM_AR = {
    "TABLET": "أقراص", "CAPSULE": "كبسولات", "SYRUP": "شراب", "SUSPENSION": "معلق",
    "DROPS": "نقط", "INJECTION": "حقن", "CREAM": "كريم", "OINTMENT": "مرهم", "GEL": "جل",
    "SUPPOSITORY": "تحاميل", "SACHET": "أكياس", "SPRAY": "سبراي", "SOLUTION": "محلول",
}
FORM_EN = {
    "TABLET": "Tablets", "CAPSULE": "Capsules", "SYRUP": "Syrup", "SUSPENSION": "Suspension",
    "DROPS": "Drops", "INJECTION": "Injection", "CREAM": "Cream", "OINTMENT": "Ointment",
    "GEL": "Gel", "SUPPOSITORY": "Suppositories", "SACHET": "Sachets", "SPRAY": "Spray",
    "SOLUTION": "Solution",
}
UNIT_AR = {"PER_UNIT": "وحدة", "PER_ML": "مل", "PER_G": "جرام"}
UNIT_EN = {"PER_UNIT": "unit", "PER_ML": "ml", "PER_G": "g"}
SEVERITY_AR = {
    "CONTRAINDICATED": "ممنوع الجمع بينهما (خطورة عالية جداً)",
    "MAJOR": "تداخل عالي الخطورة",
    "MODERATE": "تداخل متوسط الخطورة",
    "MINOR": "تداخل بسيط",
}
REASON_AR = {
    "STRENGTH_UNPARSED": "التركيز مش واضح في البيانات",
    "FORM_UNKNOWN": "الشكل الدوائي مش واضح",
    "ROUTE_UNKNOWN": "طريقة الاستخدام مش واضحة",
    "INGREDIENT_UNKNOWN": "المادة الفعالة مش واضحة",
    "PRODUCT_UNAVAILABLE": "المنتج متعلم إنه غير متاح",
}


def _n(x: float) -> str:
    return f"{x:g}"


def _trim(text: str, limit: int = 480) -> str:
    cleaned = " ".join(text.strip().split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0] + "…"


def price_text(d: Drug, *, english: bool = False) -> str:
    if d.price_missing or d.price_egp is None:
        return "Price unavailable" if english else "السعر غير متاح"
    if english:
        text = f"Price: {_n(d.price_egp)} EGP"
        if d.price_updated_at:
            text += f" (last updated {d.price_updated_at.isoformat()})"
        if d.price_stale:
            text += " — price may be outdated, please confirm at the pharmacy"
        return text
    text = f"السعر {_n(d.price_egp)} جنيه"
    if d.price_updated_at:
        text += f" (آخر تحديث للسعر {d.price_updated_at.isoformat()})"
    if d.price_stale:
        text += "، والسعر ده قديم فتأكد منه في الصيدلية"
    return text


def catalog_section_fact(d: Drug, section: str) -> Fact | None:
    """Build a fallback fact from the product's Arabic catalog monograph when no RAG card exists."""
    mapping: dict[str, tuple[str, str | None]] = {
        "uses": ("الاستخدام (حسب النشرة المسجلة)", d.usage_ar or d.overview_ar),
        "side_effects": ("الأعراض الجانبية الشائعة (حسب النشرة المسجلة)", d.side_effects_ar),
        "ask_first": (
            "موانع وتحذيرات الاستخدام (حسب النشرة المسجلة)",
            d.contraindications_ar or d.warnings_ar,
        ),
        "general_instructions": (
            "تعليمات وتحذيرات (حسب النشرة المسجلة)",
            d.warnings_ar or d.usage_ar,
        ),
    }
    label, raw = mapping.get(section, ("معلومات النشرة المسجلة", d.overview_ar or d.usage_ar))
    if not raw or not raw.strip():
        return None
    return Fact(f"catalog_{section}", f"{label}: {_trim(raw)}")


def catalog_summary_fact(d: Drug) -> Fact | None:
    """Short Arabic monograph summary for general drug info queries."""
    raw = (d.usage_ar or "").strip() or (d.overview_ar or "").strip()
    if not raw:
        return None
    return Fact("catalog_summary", f"نبذة والاستخدام (حسب النشرة المسجلة): {_trim(raw, 420)}")


def drug_facts(db: Session, d: Drug, *, english: bool = False) -> list[Fact]:
    ing = " + ".join(d.active_ingredients or []) or ("unspecified" if english else "غير محددة")
    if english:
        parts = [f"Name: {d.name_en}", f"Active ingredient: {ing}"]
        if d.strength_display:
            parts.append(f"Strength: {d.strength_display}")
        if d.dosage_form:
            parts.append(f"Form: {FORM_EN.get(d.dosage_form, d.dosage_form)}")
        facts = [Fact("name", ", ".join(parts) + "."), Fact("price", price_text(d, english=True) + ".")]
        if d.usage_ar:
            facts.append(Fact("usage", f"Arabic leaflet summary: {_trim(d.usage_ar, 400)}"))
        else:
            facts.append(Fact("usage", "Usage information is not currently available."))
        if d.unavailable:
            facts.append(Fact("unavailable", "This product is marked unavailable or discontinued in the catalog."))
        for i, flag in enumerate(get_flags(db, d)):
            facts.append(Fact(f"flag{i}", flag.message_en or flag.message_ar))
        return facts

    parts = [f"الاسم: {d.name_en}", f"المادة الفعالة: {ing}"]
    if d.strength_display:
        parts.append(f"التركيز: {d.strength_display}")
    if d.dosage_form:
        parts.append(f"الشكل: {FORM_AR.get(d.dosage_form, d.dosage_form)}")
    facts = [Fact("name", "، ".join(parts) + "."), Fact("price", price_text(d) + ".")]
    if d.usage_ar:
        facts.append(Fact("usage", f"الاستخدام: {_trim(d.usage_ar, 400)}"))
    else:
        facts.append(Fact("usage", "معلومات الاستخدام غير متاحة حاليا."))
    if d.unavailable:
        facts.append(Fact("unavailable", "المنتج ده متعلم إنه غير متاح أو ملغي في المصدر."))
    for i, flag in enumerate(get_flags(db, d)):
        facts.append(Fact(f"flag{i}", flag.message_ar))
    return facts


def alternatives_facts(d: Drug, res: AlternativesResult, *, english: bool = False) -> list[Fact]:
    if res.note == "INSUFFICIENT_DATA":
        if english:
            return [Fact(
                "insufficient",
                f"Insufficient catalog data to safely suggest equivalents for {d.name_en}. "
                "Please ask a pharmacist.",
            )]
        why = REASON_AR.get(res.reason or "", "البيانات ناقصة")
        return [Fact("insufficient", f"مفيش بيانات كفاية نقترح بها بديل آمن لـ{d.name_en} ({why}). اسأل الصيدلي.")]
    if res.note == "NONE_FOUND":
        if english:
            return [Fact(
                "none",
                "No exact equivalent with the same active ingredient, strength, "
                f"and dosage form was found for {d.name_en}.",
            )]
        return [Fact("none", f"ملقيناش بديل بنفس المادة والتركيز والشكل لـ{d.name_en}.")]
    if english:
        facts = [Fact("intro", f"Equivalents for {d.name_en} (same active ingredient, strength, and form):")]
        for i, alt in enumerate(res.equivalents[:4]):
            line = f"{alt.name_en}: {price_text_alt(alt, english=True)}"
            if alt.price_difference_egp is not None and alt.is_cheaper is not None:
                unit = UNIT_EN.get(alt.compare_basis or "", "unit")
                word = "cheaper" if alt.is_cheaper else "more expensive"
                line += f" ({_n(abs(alt.price_difference_egp))} EGP {word} per {unit})"
            facts.append(Fact(f"alt{i}", line + "."))
        return facts
    facts = [Fact("intro", f"بدائل {d.name_en} بنفس المادة الفعالة والتركيز والشكل:")]
    for i, alt in enumerate(res.equivalents[:4]):
        line = f"{alt.name_en}: {price_text_alt(alt)}"
        if alt.price_difference_egp is not None and alt.is_cheaper is not None:
            unit = UNIT_AR.get(alt.compare_basis or "", "وحدة")
            word = "أرخص" if alt.is_cheaper else "أغلى"
            line += f"، {word} بـ{_n(abs(alt.price_difference_egp))} جنيه لكل {unit}"
        else:
            line += "، قارن السعر في الصيدلية لأن المقارنة مش مضمونة"
        facts.append(Fact(f"alt{i}", line + "."))
    return facts


def price_text_alt(alt, *, english: bool = False) -> str:
    if alt.price_egp is None:
        return "Price unavailable" if english else "السعر غير متاح"
    if english:
        text = f"{_n(alt.price_egp)} EGP"
        if alt.price_updated_at:
            text += f" (updated {alt.price_updated_at})"
        return text
    text = f"السعر {_n(alt.price_egp)} جنيه"
    if alt.price_updated_at:
        text += f" (آخر تحديث {alt.price_updated_at})"
    return text


def interaction_facts(drug_a: Drug, drug_b: Drug, interactions: list, *, english: bool = False) -> list[Fact]:
    ing_a = " + ".join(drug_a.active_ingredients or []) or "غير محددة"
    ing_b = " + ".join(drug_b.active_ingredients or []) or "غير محددة"
    if english:
        facts = [
            Fact("pair", f"Interaction check between {drug_a.name_en} ({ing_a}) and {drug_b.name_en} ({ing_b}):")
        ]
        if not interactions:
            facts.append(Fact(
                "no_major",
                "No major or contraindicated interaction was found between these two drugs "
                "in Dawai's curated safety table. Moderate/minor interactions or patient-specific "
                "risks may still exist — always confirm with your doctor or pharmacist.",
            ))
            return facts
        for i, item in enumerate(interactions):
            msg = item.message_en or item.message_ar
            facts.append(Fact(f"inter{i}", f"[{item.severity}] ({item.ingredient_a} + {item.ingredient_b}): {msg}"))
        facts.append(Fact(
            "advice",
            "Do not combine or stop either medication without consulting your doctor or pharmacist.",
        ))
        return facts

    facts = [
        Fact("pair", f"فحص التداخل الدوائي بين {drug_a.name_en} ({ing_a}) و{drug_b.name_en} ({ing_b}):")
    ]
    if not interactions:
        facts.append(Fact(
            "no_major",
            "لم يُرصد تداخل دوائي عالي الخطورة أو ممنوع بين الدوائين في قاعدة التداخلات المراجَعة لدينا. "
            "لكن قد توجد تداخلات متوسطة أو اعتبارات حسب حالتك الصحية — استشر الطبيب أو الصيدلي قبل الجمع بينهما.",
        ))
        return facts
    for i, item in enumerate(interactions):
        sev = SEVERITY_AR.get(str(item.severity).upper(), str(item.severity))
        msg = item.message_ar or item.message_en
        facts.append(Fact(f"inter{i}", f"تحذير ({sev} — {item.ingredient_a} + {item.ingredient_b}): {msg}"))
    facts.append(Fact("advice", "لا تجمع بين الدوائين ولا توقف أياً منهما من تلقاء نفسك — راجع الطبيب أو الصيدلي فوراً."))
    return facts


def products_for_ingredient(db: Session, ingredient_key: str, limit: int = 3) -> list[Drug]:
    rows = db.scalars(
        select(Drug).where(
            Drug.active_ingredient_key == ingredient_key,
            Drug.in_core.is_(True),
            Drug.unavailable.is_(False),
            Drug.product_type == "MEDICINE",
            Drug.equivalence_status == "OK",
        )
    ).all()
    rows.sort(key=lambda d: (d.price_missing, d.compare_price_egp is None, d.compare_price_egp or 0))
    return rows[:limit]
