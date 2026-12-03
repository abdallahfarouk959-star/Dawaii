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
UNIT_AR = {"PER_UNIT": "وحدة", "PER_ML": "مل", "PER_G": "جرام"}
REASON_AR = {
    "STRENGTH_UNPARSED": "التركيز مش واضح في البيانات",
    "FORM_UNKNOWN": "الشكل الدوائي مش واضح",
    "ROUTE_UNKNOWN": "طريقة الاستخدام مش واضحة",
    "INGREDIENT_UNKNOWN": "المادة الفعالة مش واضحة",
    "PRODUCT_UNAVAILABLE": "المنتج متعلم إنه غير متاح",
}


def _n(x: float) -> str:
    return f"{x:g}"


def price_text(d: Drug) -> str:
    if d.price_missing or d.price_egp is None:
        return "السعر غير متاح"
    text = f"السعر {_n(d.price_egp)} جنيه"
    if d.price_updated_at:
        text += f" (آخر تحديث للسعر {d.price_updated_at.isoformat()})"
    if d.price_stale:
        text += "، والسعر ده قديم فتأكد منه في الصيدلية"
    return text


def drug_facts(db: Session, d: Drug) -> list[Fact]:
    ing = " + ".join(d.active_ingredients or []) or "غير محددة"
    parts = [f"الاسم: {d.name_en}", f"المادة الفعالة: {ing}"]
    if d.strength_display:
        parts.append(f"التركيز: {d.strength_display}")
    if d.dosage_form:
        parts.append(f"الشكل: {FORM_AR.get(d.dosage_form, d.dosage_form)}")
    facts = [Fact("name", "، ".join(parts) + "."), Fact("price", price_text(d) + ".")]
    if d.usage_ar:
        usage = d.usage_ar.strip()
        if len(usage) > 400:
            usage = usage[:400].rsplit(" ", 1)[0] + "…"
        facts.append(Fact("usage", f"الاستخدام: {usage}"))
    else:
        facts.append(Fact("usage", "معلومات الاستخدام غير متاحة حاليا."))
    if d.unavailable:
        facts.append(Fact("unavailable", "المنتج ده متعلم إنه غير متاح أو ملغي في المصدر."))
    for i, flag in enumerate(get_flags(db, d)):
        facts.append(Fact(f"flag{i}", flag.message_ar))
    return facts


def alternatives_facts(d: Drug, res: AlternativesResult) -> list[Fact]:
    if res.note == "INSUFFICIENT_DATA":
        why = REASON_AR.get(res.reason or "", "البيانات ناقصة")
        return [Fact("insufficient", f"مفيش بيانات كفاية نقترح بها بديل آمن لـ{d.name_en} ({why}). اسأل الصيدلي.")]
    if res.note == "NONE_FOUND":
        return [Fact("none", f"ملقيناش بديل بنفس المادة والتركيز والشكل لـ{d.name_en}.")]
    facts = [Fact("intro", f"بدائل {d.name_en} بنفس المادة الفعالة والتركيز والشكل:")]
    for i, alt in enumerate(res.equivalents[:3]):
        line = f"{alt.name_en}: {price_text_alt(alt)}"
        if alt.price_difference_egp is not None and alt.is_cheaper is not None:
            unit = UNIT_AR.get(alt.compare_basis or "", "وحدة")
            word = "أرخص" if alt.is_cheaper else "أغلى"
            line += f"، {word} بـ{_n(abs(alt.price_difference_egp))} جنيه لكل {unit}"
        else:
            line += "، قارن السعر في الصيدلية لأن المقارنة مش مضمونة"
        facts.append(Fact(f"alt{i}", line + "."))
    return facts


def price_text_alt(alt) -> str:
    if alt.price_egp is None:
        return "السعر غير متاح"
    text = f"السعر {_n(alt.price_egp)} جنيه"
    if alt.price_updated_at:
        text += f" (آخر تحديث {alt.price_updated_at})"
    return text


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
