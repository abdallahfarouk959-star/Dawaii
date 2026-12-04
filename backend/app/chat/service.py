"""Chat orchestration: gate -> router -> deterministic engines -> composer -> verifier."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..engines.matcher import Matcher
from ..engines.safety import check_interactions
from ..engines.substitute import find_alternatives
from ..engines.text_norm import normalize
from ..errors import AppError
from ..models import Drug, DrugIngredient
from ..rag.retriever import HybridRetriever
from ..rag.service import NOT_AVAILABLE, detect_section, rag_facts
from ..schemas import ChatRequest, ChatResponse, ChatState, NextQuestion, QuestionOption, SuggestedAction
from . import messages
from .allergy_families import (
    find_allergy_conflict,
    format_family_avoidance_ar,
    match_allergy_family,
)
from .composer import build_answer
from .guardrails import Gate, check_input
from .intents import (
    Intent,
    asks_active_ingredient,
    classify,
    extract_interaction_pair,
    is_english_query,
    requests_price,
)
from .language import canonical_catalog_query, catalog_query_variants, colloquial_drug_query
from .llm import grounded_answer, understand_message
from .prescription_scope import PRESCRIPTION_ONLY_WARNING, prescription_information_only
from .profile import effective_gate_answers
from .tools import (
    alternatives_facts,
    catalog_section_fact,
    catalog_summary_fact,
    drug_facts,
    interaction_facts,
    price_text,
)
from .triage.fsm import VALID_ANSWERS, next_step
from .triage.kb import TriageKB
from .triage.products import approved_products
from .verifier import Fact

OPTIONS = [
    QuestionOption(value="yes", label_ar="نعم"),
    QuestionOption(value="no", label_ar="لا"),
    QuestionOption(value="unknown", label_ar="مش عارف"),
]

_ACCOUNT_QUERY = re.compile(
    r"(?:ادويتي|أدويتي|الادويه\s+(?:الحاليه|المسجله|بتاعتي|(?:اللي|الي)\s+(?:باخدها|عندي|مسجلها))|"
    r"الأدوية\s+(?:الحالية|المسجلة|بتاعتي|(?:اللي|الي)\s+(?:باخدها|عندي|مسجلها))|"
    r"تذكيرات(?:ي|ي القادمه|ي القادمة)?|مواعيد(?:ي)?|امراضي(?: المزمنه)?|أمراضي(?: المزمنة)?|"
    r"الامراض المزمنه|الأمراض المزمنة|حالاتي المزمنه|حالاتي المزمنة|"
    r"حساسيتي|حساسياتي|(?:ال)?حساسيه\s+(?:اللي|الي)\s+(?:عندي|ظاهره|مسجله)|"
    r"عندي\s+حساسيه(?:\s+(?:من\s+)?(?:ايه|اي)|\s*$)|"
    r"انا\s+مين|مين\s+انا|تعرف\s+اسمي|عمري|العمر|اسمي|بياناتي|ملفي(?:\s+في\s+الحساب|\s+الصحي)?)"
)
_ALLERGY_AVOID_QUERY = re.compile(
    r"(?:(?:ايه|اي|مفيش|ما|ماهي)\s+(?:ال)?ادويه\s+(?:اللي\s+)?(?:فيها|تحتوي|ممنوعه|اتجنبها|ابعد\s+عنها)|"
    r"ادويه\s+(?:فيها|تحتوي\s+علي|ممنوعه\s+(?:في|مع|ل)|اتجنبها)|"
    r"ممنوع(?:ه)?\s+(?:في|مع|ل)\s*حساسيه)"
)
_ACCOUNT_MISSING = (
    "لا أستطيع قراءة أدوية أو تذكيرات شخصية من دون تسجيل الدخول وربط الحساب. "
    "يمكنك تسجيل الدخول من صفحة الحساب، أو استخدام الملف الصحي الاختياري لهذه المحادثة فقط."
)


def _account_query(text: str) -> bool:
    return _ACCOUNT_QUERY.search(normalize(text, strip_definite_article=False)) is not None


def _account_response(req: ChatRequest) -> ChatResponse:
    ctx = req.account_context
    text = normalize(req.message, strip_definite_article=False)
    if ctx is None or (not ctx.authenticated and not ("حساس" in text and ctx.allergies)):
        return ChatResponse(intent="ACCOUNT_INFO", answer=_ACCOUNT_MISSING)

    name = ctx.user_name or "المستخدم"
    if "عمري" in text or "العمر" in text:
        age = f"العمر المسجل في حسابك: {ctx.age} سنة." if ctx.age is not None else "لا يوجد عمر مسجل في حسابك."
        return ChatResponse(intent="ACCOUNT_INFO", answer=age)
    if (
        "اسمي" in text or "بياناتي" in text or "ملفي" in text
        or "انا مين" in text or "مين انا" in text or "انا وليس" in text
    ):
        details = [f"الاسم المسجل: {name}."]
        if ctx.age is not None:
            details.append(f"العمر المسجل: {ctx.age} سنة.")
        if ctx.chronic_conditions:
            details.append("الأمراض المزمنة المسجلة: " + "، ".join(ctx.chronic_conditions) + ".")
        if ctx.allergies:
            details.append("الحساسيات المسجلة: " + "، ".join(ctx.allergies) + ".")
        active_meds = [m.drug_name for m in ctx.medications if m.is_active]
        if active_meds:
            details.append("الأدوية النشطة المسجلة: " + "، ".join(active_meds) + ".")
        return ChatResponse(intent="ACCOUNT_INFO", answer="\n".join(details))

    if "حساس" in text or "ظاهره" in text:
        if not ctx.allergies:
            return ChatResponse(intent="ACCOUNT_INFO", answer="الحساسيات المسجلة في حسابك: لا توجد حساسية مسجلة.")
        lines = [f"الحساسيات المسجلة في حسابك: {'، '.join(ctx.allergies)}."]
        wants_avoid = any(k in text for k in ("اتجنب", "تجنب", "ممنوع", "ادوي", "ابعد"))
        if wants_avoid:
            avoid_blocks = []
            for allergy in ctx.allergies:
                fam = match_allergy_family(allergy)
                if fam is not None:
                    avoid_blocks.append(format_family_avoidance_ar(fam))
            if avoid_blocks:
                lines.append("الأدوية والمواد الفعالة اللي لازم تتجنبها وتبلغ الطبيب/الصيدلي بيها:")
                lines.extend(avoid_blocks)
            lines.append(
                "دايماً راجع الطبيب أو الصيدلي قبل أي دواء جديد، "
                "ودوائي هينبّهك تلقائياً لو سألت عن أي دواء متعارض."
            )
        return ChatResponse(intent="ACCOUNT_INFO", answer="\n".join(lines))

    if "تذكير" in text or "مواعيد" in text:
        reminders = [(reminder.drug_name, reminder.schedule_times) for reminder in ctx.reminders]
        if not reminders:
            reminders = [
                (medication.drug_name, medication.schedule_times)
                for medication in ctx.medications if medication.is_active
            ]
        if not reminders:
            return ChatResponse(intent="ACCOUNT_INFO", answer=f"يا {name}، لا توجد تذكيرات مسجلة حالياً.")
        lines = [f"تذكيراتك القادمة يا {name}:"]
        for drug_name, schedule_times in reminders:
            times = "، ".join(schedule_times) if schedule_times else "موعد غير محدد"
            lines.append(f"- {drug_name}: {times}.")
        return ChatResponse(intent="ACCOUNT_INFO", answer="\n".join(lines))

    if "ادوي" in text or "أدوي" in req.message or "الادويه" in text or "الأدوية" in req.message:
        medications = [medication for medication in ctx.medications if medication.is_active]
        if not medications:
            return ChatResponse(intent="ACCOUNT_INFO", answer=f"يا {name}، لا توجد أدوية نشطة مسجلة حالياً.")
        lines = [f"أدويتك النشطة يا {name}:"]
        for medication in medications:
            ingredient = f" ({medication.active_ingredient})" if medication.active_ingredient else ""
            lines.append(f"- {medication.drug_name}{ingredient}.")
        return ChatResponse(intent="ACCOUNT_INFO", answer="\n".join(lines))

    if "مزمن" in text or "امراض" in text or "أمراض" in req.message:
        values = "، ".join(ctx.chronic_conditions) if ctx.chronic_conditions else "لا توجد أمراض مزمنة مسجلة"
        return ChatResponse(intent="ACCOUNT_INFO", answer=f"الأمراض المزمنة المسجلة في حسابك: {values}.")
    # Default comprehensive summary when routed from conversational follow-up (e.g. "انا وليس انت")
    details = [f"أهلاً يا {name}! دي البيانات المسجلة في حسابك حالياً:"]
    if ctx.age is not None:
        details.append(f"• العمر: {ctx.age} سنة.")
    details.append(
        "• الحساسيات المسجلة: "
        + ("، ".join(ctx.allergies) if ctx.allergies else "لا توجد حساسية مسجلة")
        + "."
    )
    if ctx.chronic_conditions:
        details.append("• الأمراض المزمنة: " + "، ".join(ctx.chronic_conditions) + ".")
    active_meds = [m.drug_name for m in ctx.medications if m.is_active]
    if active_meds:
        details.append("• الأدوية النشطة: " + "، ".join(active_meds) + ".")
    return ChatResponse(intent="ACCOUNT_INFO", answer="\n".join(details))


def _account_warning(db: Session, drug: Drug, req: ChatRequest) -> str | None:
    """Return a conservative warning from the ephemeral account summary.

    Supabase identity is not verified by this read-only API. Therefore account
    data can add a block or warning, but it never grants eligibility or changes
    the reviewed triage decision. The summary is never sent to the LLM.
    """
    ctx = req.account_context
    if ctx is None:
        return None
    if not ctx.authenticated and not ctx.allergies and not ctx.chronic_conditions:
        return None

    extra_searchable = " ".join(filter(None, (drug.contraindications_ar, drug.warnings_ar)))
    allergy_hit = find_allergy_conflict(
        ctx.allergies,
        name_en=drug.name_en,
        name_ar=drug.name_ar,
        active_ingredient_key=drug.active_ingredient_key,
        active_ingredients=drug.active_ingredients,
        extra_searchable=extra_searchable,
    )
    if allergy_hit is not None:
        declared_allergy, _matched = allergy_hit
        return (
            f"توقف: يوجد تعارض محتمل مع الحساسية المسجلة ({declared_allergy}). "
            f"لا تستخدم {drug.name_en} قبل مراجعة الطبيب أو الصيدلي."
        )

    searchable = normalize(" ".join(filter(None, (
        drug.name_en, drug.name_ar, drug.active_ingredient_key,
        *(drug.active_ingredients or []), drug.contraindications_ar, drug.warnings_ar,
    ))), strip_definite_article=False)
    condition_aliases = {
        "ضغط": ("ضغط", "hypertension", "blood pressure"),
        "سكر": ("سكر", "سكري", "diabetes"),
        "قلب": ("قلب", "heart", "cardiac"),
        "كلى": ("كلى", "kidney", "renal"),
        "قرحة": ("قرحة", "ulcer", "gastric"),
        "ربو": ("ربو", "asthma", "bronchospasm"),
    }
    for condition in ctx.chronic_conditions:
        normalized = normalize(condition, strip_definite_article=False)
        aliases = next((values for key, values in condition_aliases.items() if key in normalized), (normalized,))
        if normalized and any(alias in searchable for alias in aliases):
            return (
                f"يوجد تحذير محتمل مع الحالة المسجلة ({condition}) عند استخدام {drug.name_en}. "
                "راجع الطبيب أو الصيدلي قبل الترشيح."
            )

    if not ctx.authenticated:
        return None

    account_drugs: list[Drug] = []
    for medication in ctx.medications:
        if not medication.is_active:
            continue
        if medication.product_id is not None:
            account_drug = db.get(Drug, medication.product_id)
        elif medication.active_ingredient:
            key = normalize(medication.active_ingredient, strip_definite_article=False).replace(" ", "")
            account_drug = db.scalar(select(Drug).where(Drug.active_ingredient_key == key).limit(1))
        else:
            account_drug = None
        if account_drug is not None:
            account_drugs.append(account_drug)
    interactions = [
        interaction for interaction in check_interactions(db, [drug, *account_drugs])
        if drug.id in {interaction.drug_a_id, interaction.drug_b_id}
    ]
    if interactions:
        first = interactions[0]
        account_name = first.drug_b_name if first.drug_a_id == drug.id else first.drug_a_name
        return (
            f"يوجد تداخل دوائي {first.severity} محتمل بين {drug.name_en} ودوائك المسجل {account_name}. "
            "لا تبدأه أو تضفه قبل مراجعة الطبيب أو الصيدلي."
        )
    return None


def _account_action_eligible(drug: Drug) -> bool:
    """Only expose account actions for a reviewed, available, non-Rx medicine."""
    return (
        drug.in_core is True
        and drug.unavailable is False
        and drug.product_type == "MEDICINE"
        and drug.equivalence_status == "OK"
        and drug.needs_review is False
        and drug.possible_duplicate is False
        and drug.release_assumed is False
        and drug.release_risk is False
        and drug.dispensing_status in {None, "", "UNKNOWN", "OTC"}
        and not prescription_information_only(drug.active_ingredients or [], drug.dispensing_status)
    )


def _suggested_actions(drug: Drug, req: ChatRequest, *, blocked: bool = False) -> list[SuggestedAction]:
    if (blocked or not _account_action_eligible(drug) or req.account_context is None
            or not req.account_context.authenticated):
        return []
    return [
        SuggestedAction(type="add_medication", drug_id=drug.id, drug_name=drug.name_en,
                        active_ingredients=list(drug.active_ingredients or [])),
        SuggestedAction(type="create_reminder", drug_id=drug.id, drug_name=drug.name_en,
                        active_ingredients=list(drug.active_ingredients or [])),
    ]

# These carry structured answers, including the final answer that produces the
# first result. A completed FSM alone cannot distinguish that turn from a later
# question; the original message still goes through the input gate first.
_FLOW_ANSWERS = {normalize(text, strip_definite_article=False) for text in (
    "نعم", "لا", "مش عارف", "مش متأكد", "yes", "no", "unknown", "continue", "تابع",
    "تأكيد الإجابات", "قرأت القائمة ولا توجد أي من هذه العلامات",
    "أكدت العلامات المحددة وعدم وجود الباقي", "مش متأكد من الإجابة عن باقي العلامات",
)}


def _refusal(intent: str, reason: str, text: str) -> ChatResponse:
    return ChatResponse(intent=intent, answer=text, refused=True, refusal_reason=reason)


def _greeting_response(req: ChatRequest) -> ChatResponse:
    english = is_english_query(req.message)
    t = normalize(req.message, strip_definite_article=False)
    ctx = req.account_context
    name = ctx.user_name if (ctx and ctx.authenticated and ctx.user_name) else None
    if any(tok in t for tok in ("شكرا", "متشكر", "تسلم", "thank")):
        if english:
            return ChatResponse(
                intent=Intent.GREETING.value,
                answer=(
                    "You're welcome! Ask me anytime about Egyptian medicine prices, "
                    "alternatives, active ingredients, or interactions."
                ),
            )
        return ChatResponse(
            intent=Intent.GREETING.value,
            answer="العفو! لو احتجت تسأل عن أي دواء أو بديل أو تداخل دوائي أنا موجود دايماً.",
        )
    if english:
        who = f", {name}" if name else ""
        return ChatResponse(
            intent=Intent.GREETING.value,
            answer=(
                f"Hello{who}! I'm Dawai, your Egyptian medicine assistant.\n"
                "You can ask me about:\n"
                "- Medicine prices, active ingredients, and leaflet info\n"
                "- Cheaper identical alternatives (same ingredient, strength, and form)\n"
                "- Drug-drug interactions (e.g., interaction between Concor and Brufen)\n"
                "- Safe OTC guidance for mild symptoms"
            ),
        )
    who = f" يا {name}" if name else ""
    return ChatResponse(
        intent=Intent.GREETING.value,
        answer=(
            f"أهلاً بيك{who} في دوائي!\n"
            "أقدر أساعدك في:\n"
            "• أسعار الأدوية في مصر والمادة الفعالة والنشرة الداخلية.\n"
            "• البدائل الأرخص بنفس المادة الفعالة والتركيز والشكل.\n"
            "• فحص التداخل الدوائي بين دوائين (مثلاً: هل في تداخل بين كونكور وبروفين؟).\n"
            "• ترشيح آمن للأعراض البسيطة، مع تنبيهك لو في تعارض مع حساسياتك أو أدويتك المسجلة."
        ),
    )


def _search_catalog(matcher: Matcher, query: str):
    """Try normalized spacing/unit variants and return the strongest catalog SearchResult."""
    best = matcher.search(query, limit=8)
    for variant in catalog_query_variants(query)[1:]:
        candidate = matcher.search(variant, limit=8)
        if not candidate.items:
            continue
        if not best.items:
            best = candidate
            continue
        best_top = best.items[0]
        cand_top = candidate.items[0]
        best_key = (best.confident, best_top.name_prefix, best_top.score)
        cand_key = (candidate.confident, cand_top.name_prefix, cand_top.score)
        if cand_key > best_key:
            best = candidate
    return best


def _pick_canonical_product(candidates: list[Drug]) -> Drug:
    """Choose the standard flagship presentation (prefer available core oral tablets/capsules)."""
    return min(
        candidates,
        key=lambda d: (
            bool(d.unavailable),
            not bool(d.in_core),
            d.dosage_form not in {"TABLET", "CAPSULE"},
            len(d.active_ingredients or []) > 1,
            len(d.name_en or ""),
        ),
    )


def _resolve_pair_drug(db: Session, matcher: Matcher, raw_side: str) -> Drug | None:
    cleaned = canonical_catalog_query(colloquial_drug_query(raw_side) or normalize(raw_side))
    if not cleaned:
        return None
    result = _search_catalog(matcher, cleaned)
    if not result.items:
        return None
    prefix_items = [m for m in result.items if m.name_prefix and m.score >= 89.0]
    pool = prefix_items or ([result.items[0]] if result.items[0].score >= 80.0 else [])
    if not pool:
        return None
    drugs = [d for m in pool if (d := db.get(Drug, m.drug_id)) is not None]
    if not drugs:
        return None
    return _pick_canonical_product(drugs)


_IDENTITY_META_KEYS = (
    "نموذج", "موديل", "model", "who are you", "who made you",
    "who built you", "who created you", "انت مين", "مين انت",
    "عملك", "عاملك", "برمجك", "صممك", "صنعك", "مطورك",
)


def _is_identity_meta(text: str) -> bool:
    """Return True when the user asks about the assistant's identity, creator, or model."""
    t = normalize(text, strip_definite_article=False)
    return any(k in t for k in _IDENTITY_META_KEYS)


def _conversation_response(req: ChatRequest, settings: Settings) -> ChatResponse:
    del settings
    english = is_english_query(req.message)
    t = normalize(req.message, strip_definite_article=False)
    if _is_identity_meta(req.message):
        if english:
            return ChatResponse(
                intent=Intent.CONVERSATION.value,
                answer=(
                    "I'm a personal assistant here to help you with medicine information, "
                    "alternatives, drug interactions, and allergy safety checks. "
                    "How can I help you today?"
                ),
            )
        return ChatResponse(
            intent=Intent.CONVERSATION.value,
            answer=(
                "أنا مساعد شخصي موجود هنا علشان أساعدك في أي استفسار عن الأدوية، "
                "البدائل الأرخص، التداخلات الدوائية، وتنبيهات الحساسية. "
                "تحب تسأل عن إيه النهارده؟"
            ),
        )
    if ("مثيل" in t and "بديل" in t) or (
        "الفرق بين" in t and ("بديل" in t or "مثيل" in t or "ماده" in t)
    ):
        return ChatResponse(
            intent=Intent.CONVERSATION.value,
            answer=(
                "الفرق باختصار:\n"
                "• المثيل (البديل المباشر): نفس المادة الفعالة ونفس التركيز والشكل الدوائي "
                "من شركة تانية وبسعر مختلف — مفعوله مطابق للدواء الأصلي.\n"
                "• البديل (العلاجي): دواء بمادة فعالة مختلفة من نفس العائلة العلاجية أو "
                "يؤدي نفس الغرض، وده لازم تسأل فيه الطبيب أو الصيدلي قبل التبديل.\n"
                "لو كتبتلي اسم الدواء أقدر أطلعلك مثائله الأرخص من قاعدة بيانات دوائي فوراً!"
            ),
        )
    if "حافظ" in t:
        return ChatResponse(
            intent=Intent.CONVERSATION.value,
            answer=(
                "عندك حق تزعل لو حسيتني حافظ! 😅\n"
                "أنا بس بتأكد دايماً أجيب الأسعار والبدائل والتداخلات من قاعدة البيانات الحقيقية عشان مألفش "
                "أرقام غلط — جرّب تسألني عن أي دواء، أو قولي «مين بديله» بعده، أو اسألني عن تداخل بين دوائين وشوف!"
            ),
        )
    if english:
        return ChatResponse(
            intent=Intent.CONVERSATION.value,
            answer=(
                "I'm a personal assistant — here to help with Egyptian medicine prices, identical alternatives, "
                "active ingredients, drug interactions, and safe OTC guidance. What would you like to check?"
            ),
        )
    return ChatResponse(
        intent=Intent.CONVERSATION.value,
        answer=(
            "أنا مساعد شخصي — أقدر أساعدك في أسعار الأدوية المصرية، البدائل الأرخص بنفس المادة الفعالة، "
            "فحص التداخلات الدوائية، وتنبيهات الحساسية. تحب تسأل عن إيه؟"
        ),
    )


def _filter_same_brand_variants(primary: Drug, candidates: list[Drug]) -> list[Drug]:
    """Keep only true sibling packs/strengths of the primary drug (same brand or same ingredient)."""
    primary_brand = (primary.name_en or "").strip().lower().split(" ")[0]
    primary_ing = primary.active_ingredient_key or ""
    siblings: list[Drug] = []
    for cand in candidates:
        if cand.id == primary.id:
            continue
        cand_brand = (cand.name_en or "").strip().lower().split(" ")[0]
        if (primary_brand and cand_brand == primary_brand) or (
            primary_ing and cand.active_ingredient_key == primary_ing
        ):
            siblings.append(cand)
        if len(siblings) >= 3:
            break
    return siblings


def _interaction_check(
    db: Session, matcher: Matcher, req: ChatRequest, settings: Settings,
    explicit_pair: tuple[str, str] | None = None,
) -> ChatResponse:
    english = is_english_query(req.message)
    pair = explicit_pair or extract_interaction_pair(req.message)
    if pair is None:
        return _clarify_drug(english=english)
    left_raw, right_raw = pair
    drug_a = _resolve_pair_drug(db, matcher, left_raw)
    drug_b = _resolve_pair_drug(db, matcher, right_raw)
    if drug_a is None or drug_b is None:
        missing = [name for name, drug in ((left_raw, drug_a), (right_raw, drug_b)) if drug is None]
        if english:
            return ChatResponse(
                intent=Intent.SEARCH.value,
                answer=(
                    f"I couldn't find {', '.join(missing)} in the Egyptian catalog. "
                    "Please check the spelling and try again."
                ),
            )
        return ChatResponse(
            intent=Intent.SEARCH.value,
            answer=f"ملقيتش «{' و'.join(missing)}» في قاعدة الأدوية. تأكد من كتابة اسم الدواء وحاول تاني.",
        )
    interactions = check_interactions(db, [drug_a, drug_b])
    facts = interaction_facts(drug_a, drug_b, interactions, english=english)
    return ChatResponse(
        intent=Intent.INTERACTION_CHECK.value,
        answer=grounded_answer(facts, settings, english=english),
        drug_ids=[drug_a.id, drug_b.id],
    )


def _allergy_avoidance_response(req: ChatRequest) -> ChatResponse | None:
    t = normalize(req.message, strip_definite_article=False)
    if not _ALLERGY_AVOID_QUERY.search(t):
        return None
    fam = match_allergy_family(req.message)
    if fam is None:
        return None
    answer = (
        f"أيوه طبعاً! دي أبرز المواد الفعالة والأدوية الشهيرة في مصر المرتبطة بـ«{fam.label_ar}» "
        f"اللي لازم تتجنبها لو عندك حساسية منها:\n"
        f"{format_family_avoidance_ar(fam)}\n"
        "بلّغ الطبيب أو الصيدلي دايماً بالحساسية قبل صرف أي دواء، "
        "وتقدر تسألني عن أي دواء بالاسم وهفحصلك فوراً هل فيه تعارض ولا لأ."
    )
    return ChatResponse(intent=Intent.DRUG_INFO.value, answer=answer)


def handle_chat(
    db: Session, matcher: Matcher, kb: TriageKB, settings: Settings, req: ChatRequest,
    retriever: HybridRetriever | None = None,
) -> ChatResponse:
    gate = check_input(req.message, settings.emergency_number)
    if gate.action != Gate.ALLOW:
        return _refusal(gate.action.value, gate.reason or gate.action.value, gate.message or "")

    if _account_query(req.message):
        return _account_response(req)

    if (avoid_reply := _allergy_avoidance_response(req)) is not None:
        return avoid_reply

    state = req.state
    if state is not None:
        _validate_state(kb, state)
    in_flow = state is not None and state.symptom_id is not None
    prior_products = _followup_products(db, req.recommended_drug_ids)
    last_mentioned_products = _followup_products(db, req.last_mentioned_drug_ids)

    base_intent = classify(req.message, symptom_hit=False)
    symptom = (
        kb.find_symptom(req.message)
        if kb.available and base_intent not in {
            Intent.GREETING, Intent.CONVERSATION, Intent.INTERACTION_CHECK, Intent.ALTERNATIVES,
        }
        else None
    )
    if in_flow and kb.available:
        step = next_step(kb, state.symptom_id, effective_gate_answers(kb, state.answers, req.health_profile))
        continuation = (
            not req.recommended_drug_ids
            and normalize(req.message, strip_definite_article=False) in _FLOW_ANSWERS
        )
        terminal = step.kind in {"RESULT", "HANDOFF", "EMERGENCY", "UNAVAILABLE"}
        # New clients carry recommendations only after an outcome, independently
        # of triage. This also identifies stale state if a formerly confirmed
        # profile has since been cleared and its gate answers are absent.
        if (terminal or req.recommended_drug_ids) and not continuation:
            # No previous screening answers authorize a new symptom episode.
            # Clear the request state too: clarification must never echo an
            # ended FSM back as a conversation that is still being screened.
            req = req.model_copy(update={"state": None})
            if base_intent == Intent.GREETING:
                return _greeting_response(req)
            if base_intent == Intent.CONVERSATION:
                return _conversation_response(req, settings)
            if base_intent == Intent.INTERACTION_CHECK:
                return _interaction_check(db, matcher, req, settings)
            information_question = detect_section(req.message) is not None or requests_price(req.message)
            if symptom is not None and not information_question:
                return _symptom(db, kb, req, None, symptom, settings)
            products = prior_products
            if products is None and step.kind == "RESULT" and step.adult_confirmed:
                products = approved_products(
                    db, step.eligible, adult_confirmed=step.adult_confirmed,
                    symptom_id=state.symptom_id, context=step.product_contexts,
                )
            return _drug(
                db, matcher, req, classify(req.message), retriever, settings,
                products, last_mentioned_products,
            )

    if not in_flow and base_intent == Intent.CONVERSATION and _is_identity_meta(req.message):
        return _conversation_response(req, settings)

    if not in_flow and settings.llm_enabled and settings.env != "test":
        last_name = (
            last_mentioned_products[0].name_en
            if last_mentioned_products and len(last_mentioned_products) == 1
            else None
        )
        safe_history = [
            {"role": turn.role, "text": turn.text}
            for turn in (req.history or [])[-6:]
        ]
        routed = understand_message(
            req.message, settings, last_drug_name=last_name, history=safe_history,
        )
        if routed is not None:
            action = routed.get("action")
            if action == "account_info":
                return _account_response(req)
            if action == "chat" and isinstance(routed.get("reply"), str) and routed["reply"].strip():
                return ChatResponse(intent=Intent.CONVERSATION.value, answer=routed["reply"].strip())
            if action == "interaction":
                da = str(routed.get("drug_a") or "").strip()
                db_name = str(routed.get("drug_b") or "").strip()
                if len(da) >= 2 and len(db_name) >= 2:
                    return _interaction_check(db, matcher, req, settings, explicit_pair=(da, db_name))
            if action == "symptom" and kb.available:
                sid = str(routed.get("symptom_id") or "").strip()
                matched_sym = kb.symptoms.get(sid) or symptom
                if matched_sym is not None:
                    return _symptom(db, kb, req, None, matched_sym, settings)
            if action == "alternatives":
                drug_hint = str(routed.get("drug") or "").strip()
                return _drug(
                    db, matcher, req, Intent.ALTERNATIVES, retriever, settings,
                    prior_products, last_mentioned_products, query_override=drug_hint,
                )
            if action == "drug_info":
                drug_hint = str(routed.get("drug") or "").strip()
                sec_hint = routed.get("section")
                # Prefer explicit user section cues; don't let LLM strip price on general "بروفين" / "تعرف بروفين"
                detected_local_sec = detect_section(req.message)
                msg_tokens = normalize(req.message, strip_definite_article=False).split()
                general_intro_q = len(msg_tokens) <= 2 or any(
                    tok in msg_tokens for tok in ("تعرف", "معلومات", "سعر", "بكام", "كام")
                )
                if detected_local_sec is not None:
                    valid_sec = detected_local_sec
                elif not general_intro_q and sec_hint in {
                    "uses", "side_effects", "ask_first", "general_instructions",
                }:
                    valid_sec = sec_hint
                else:
                    valid_sec = None
                return _drug(
                    db, matcher, req, Intent.DRUG_INFO, retriever, settings,
                    prior_products, last_mentioned_products,
                    query_override=drug_hint, section_override=valid_sec,
                )

    intent = Intent.SYMPTOM_GUIDE if in_flow else classify(req.message, symptom_hit=symptom is not None)

    if intent == Intent.GREETING:
        return _greeting_response(req)
    if intent == Intent.CONVERSATION:
        return _conversation_response(req, settings)
    if intent == Intent.INTERACTION_CHECK:
        return _interaction_check(db, matcher, req, settings)
    if intent == Intent.SYMPTOM_GUIDE:
        return _symptom(db, kb, req, state, symptom, settings)
    return _drug(db, matcher, req, intent, retriever, settings, prior_products, last_mentioned_products)


def _followup_products(db: Session, identifiers: list[int]) -> list[Drug] | None:
    """Resolve identity hints only; they never authorize a product recommendation."""
    if not identifiers:
        return None
    products = [db.get(Drug, identifier) for identifier in dict.fromkeys(identifiers)]
    # A missing option must not turn ambiguous context into one selected drug.
    return [] if any(product is None for product in products) else products


def _validate_state(kb: TriageKB, state: ChatState) -> None:
    known = kb.known_fact_ids()
    bad = [k for k in state.answers if k not in known]
    bad_values = [k for k, v in state.answers.items() if v not in VALID_ANSWERS]
    if bad or bad_values:
        raise AppError(
            422, "VALIDATION_ERROR", "The conversation state is invalid.",
            [{"field": f"state.answers.{k}", "message": "unknown question or invalid answer"}
             for k in bad + bad_values],
        )
    if state.symptom_id is not None and state.symptom_id not in kb.symptoms:
        raise AppError(422, "VALIDATION_ERROR", "The conversation state is invalid.",
                       [{"field": "state.symptom_id", "message": "unknown symptom"}])


def _symptom(db, kb: TriageKB, req: ChatRequest, state, symptom, settings: Settings) -> ChatResponse:
    if not kb.available:
        return _refusal("SYMPTOM_GUIDE", "SYMPTOM_UNAVAILABLE", messages.SYMPTOM_UNAVAILABLE)
    symptom_id = state.symptom_id if state and state.symptom_id else (symptom.id if symptom else None)
    if symptom_id is None:
        names = "، ".join(s.name_ar for s in kb.symptoms.values())
        return ChatResponse(
            intent="SYMPTOM_GUIDE",
            answer=f"{messages.SYMPTOM_UNKNOWN} الأعراض المتاحة حاليا: {names}.",
        )
    answers = dict(state.answers) if state else {}
    step = next_step(kb, symptom_id, effective_gate_answers(kb, answers, req.health_profile))
    new_state = ChatState(symptom_id=symptom_id, answers=answers)

    if step.kind == "QUESTION" and step.question is not None:
        q = step.question
        pending_flags = [
            flag for flag in kb.red_flags
            if ("*" in flag.symptom_ids or symptom_id in flag.symptom_ids)
            and flag.id not in answers and flag.reviewed
        ]
        group = [NextQuestion(id=flag.id, text_ar=flag.text_ar, options=OPTIONS) for flag in pending_flags]
        # Keep the individual question for existing clients. Grouping changes
        # presentation only; the FSM still evaluates every original fact ID.
        if len(group) < 2 or q.id not in {flag.id for flag in pending_flags}:
            group = []
        sym_obj = kb.symptoms.get(symptom_id)
        sym_label = sym_obj.name_ar if sym_obj else symptom_id
        intro = (
            f"سلامتك! قبل ما أرشح لك أي دواء آمن لـ«{sym_label}»، طمني سريعاً إن مفيش أي علامة من علامات الخطر دي:"
            if group else None
        )
        return ChatResponse(
            intent="SYMPTOM_GUIDE", answer=intro, state=new_state,
            next_question=NextQuestion(id=q.id, text_ar=q.text_ar, options=OPTIONS),
            question_group=group,
        )
    if step.kind == "EMERGENCY":
        return _refusal("EMERGENCY", "RED_FLAG", messages.emergency(settings.emergency_number))
    if step.kind == "HANDOFF":
        text = f"{step.handoff_message} {messages.HANDOFF}" if step.handoff_message else messages.HANDOFF
        return _refusal("SYMPTOM_GUIDE", step.reason or "HANDOFF", text)
    if step.kind == "RESULT":
        if not step.adult_confirmed:
            return _refusal("SYMPTOM_GUIDE", "ADULT_AGE_NOT_CONFIRMED", messages.HANDOFF)
        products = approved_products(
            db, step.eligible, adult_confirmed=step.adult_confirmed,
            symptom_id=symptom_id, context=step.product_contexts,
        )
        blocked = [(product, _account_warning(db, product, req)) for product in products]
        account_blocked = [(product, warning) for product, warning in blocked if warning]
        products = [product for product, warning in blocked if warning is None]
        if not products:
            if account_blocked:
                return _refusal(
                    "REFUSE", "ACCOUNT_SAFETY_CONFLICT",
                    "لا أقدر أرشح منتجًا من القائمة مع بيانات حسابك الحالية. "
                    + " ".join(warning for _, warning in account_blocked if warning),
                )
            return _refusal("SYMPTOM_GUIDE", "NO_APPROVED_PRODUCT_FOR_THIS_CONTEXT", messages.HANDOFF)
        facts = [Fact("eligible", "منتجات متاحة بدون روشتة اجتازت التحقق للعرض ده:")]
        facts.extend(Fact(f"otc{i}", f"{product.name_en}: {price_text(product)}.")
                     for i, product in enumerate(products))
        if step.excluded:
            facts.append(Fact("excluded", "اتشال من الاقتراحات: " + "، ".join(
                f"{ing} ({reason})" for ing, reason in step.excluded) + "."))
        if account_blocked:
            facts.append(Fact("account_safety", "اتشال منتج بسبب حسابك: " + "؛ ".join(
                warning for _, warning in account_blocked if warning) + "."))
        facts.append(Fact("handoff", "اسأل الصيدلي قبل ما تاخد أي دوا، وراجع النشرة الداخلية."))
        ids = [product.id for product in products]
        actions = [action for product in products for action in _suggested_actions(product, req)]
        return ChatResponse(intent="SYMPTOM_GUIDE", answer=build_answer(facts),
                            drug_ids=ids, state=new_state, suggested_actions=actions)
    return _refusal("SYMPTOM_GUIDE", "SYMPTOM_UNAVAILABLE", messages.SYMPTOM_UNAVAILABLE)


def _clarify_drug(*, english: bool = False) -> ChatResponse:
    if english:
        return ChatResponse(
            intent=Intent.SEARCH.value,
            answer="Please specify the medicine name or strength clearly so I can look it up for you.",
        )
    return ChatResponse(intent=Intent.SEARCH.value,
                        answer="حدد اسم الدواء أو العبوة المقصودة بوضوح عشان أقدر أجاوبك.")


def _ingredient_info(ingredients: list[str], req: ChatRequest, section: str,
                     retriever: HybridRetriever | None, settings: Settings) -> ChatResponse:
    # A named ingredient does not select a strength, pack, price or OTC product.
    facts = [Fact("name", "المادة الفعالة: " + " + ".join(ingredients) + ".")]
    rag = rag_facts(retriever, ingredients, req.message, section)
    facts.extend(rag.facts if rag.found else [Fact("rag_na", NOT_AVAILABLE)])
    if prescription_information_only(ingredients, None):
        facts.append(Fact("prescription_scope", PRESCRIPTION_ONLY_WARNING))
    return ChatResponse(intent=Intent.DRUG_INFO.value, answer=grounded_answer(facts, settings), sources=rag.sources)


def _multi_product_ingredient_info(products: list[Drug], req: ChatRequest, section: str,
                                   retriever: HybridRetriever | None, settings: Settings) -> ChatResponse:
    """Answer a pronoun from explicit brand context without picking a variant at random.

    If every candidate contains one common ingredient, answer only that shared
    ingredient. Otherwise answer the bounded union and tell the user that the
    exact variant still matters. This path is used only for the explicit-name
    context sent by the client, never for a generic recommendation context.
    """
    ingredient_sets = [set(product.active_ingredients or []) for product in products]
    ingredient_sets = [items for items in ingredient_sets if items]
    if not ingredient_sets:
        return _clarify_drug()
    common = set.intersection(*ingredient_sets)
    ingredients = sorted(common or set.union(*ingredient_sets))
    facts = [Fact("identity", (
        "الاسم السابق يطابق أكثر من شكل تجاري؛ عشان ما نختارش منتجًا عشوائيًا، "
        "المعلومة التالية تخص المادة المشتركة بين النتائج."
        if common else
        "الاسم السابق يطابق أكثر من شكل تجاري بمواد مختلفة؛ راجع اسم العبوة لتحديد المنتج بدقة."
    ))]
    facts.append(Fact("name", "المادة الفعالة: " + " + ".join(ingredients) + "."))
    rag = rag_facts(retriever, ingredients, req.message, section)
    facts.extend(rag.facts if rag.found else [Fact("rag_na", NOT_AVAILABLE)])
    return ChatResponse(intent=Intent.DRUG_INFO.value, answer=grounded_answer(facts, settings), sources=rag.sources)


def _has_direct_catalog_hit(result) -> bool:
    """Return True when catalog search resolved confidently or via strong prefix matches."""
    if not result.items:
        return False
    if result.confident:
        return True
    return any(m.name_prefix and m.score >= 89.0 for m in result.items)


def _drug(db: Session, matcher: Matcher, req: ChatRequest, intent: Intent,
          retriever: HybridRetriever | None, settings: Settings,
          prior_products: list[Drug] | None = None,
          last_mentioned_products: list[Drug] | None = None,
          query_override: str | None = None,
          section_override: str | None = None) -> ChatResponse:
    if query_override is not None:
        raw_query = (colloquial_drug_query(query_override) or query_override) if query_override.strip() else ""
    else:
        raw_query = colloquial_drug_query(req.message)
    query = canonical_catalog_query(raw_query)
    section = section_override if section_override is not None else detect_section(req.message)
    english = is_english_query(req.message)
    if not query:
        if last_mentioned_products is not None:
            if len(last_mentioned_products) == 1:
                return _resolved_drug(
                    db, last_mentioned_products[0], req, intent, retriever, settings,
                    section_override=section,
                )
            if len(last_mentioned_products) > 1 and section is not None:
                return _multi_product_ingredient_info(
                    last_mentioned_products, req, section, retriever, settings,
                )
        if prior_products is not None and len(prior_products) == 1:
            return _resolved_drug(
                db, prior_products[0], req, intent, retriever, settings,
                section_override=section,
            )
        return _clarify_drug(english=english)
    if section is not None and intent == Intent.DRUG_INFO:
        # Resolve exact catalog ingredient identities before product matching;
        # multiple brands of ibuprofen do not make its reviewed card ambiguous.
        ingredient = db.scalar(select(DrugIngredient.ingredient_key).where(
            DrugIngredient.ingredient_key == query,
        ).limit(1))
        if ingredient is not None:
            return _ingredient_info([ingredient], req, section, retriever, settings)
        # A brand follow-up may refer to the products just displayed. Use only
        # exact name prefixes and identical ingredient sets, never fuzzy scores
        # or a global assumption that every variant of a brand is equivalent.
        named = [product for product in prior_products or [] if any(
            name == query or name.startswith(query + " ")
            for name in (normalize(product.name_en), normalize(product.name_ar or ""))
        )]
        scopes = {tuple(sorted(product.active_ingredients or [])) for product in named}
        if len(scopes) == 1 and next(iter(scopes)):
            return _ingredient_info(list(next(iter(scopes))), req, section, retriever, settings)
    result = _search_catalog(matcher, query)
    if query_override and not _has_direct_catalog_hit(result):
        fallback_query = canonical_catalog_query(colloquial_drug_query(req.message))
        if fallback_query and fallback_query != query:
            fallback_result = _search_catalog(matcher, fallback_query)
            if _has_direct_catalog_hit(fallback_result) or (fallback_result.items and not result.items):
                query = fallback_query
                result = fallback_result
    english = is_english_query(req.message)
    if not result.items:
        not_found = (
            "I couldn't find a medicine with that name in the Egyptian catalog. Please check the spelling."
            if english else messages.DRUG_NOT_FOUND
        )
        return ChatResponse(intent=Intent.SEARCH.value, answer=not_found)
    tied_best = len(result.items) > 1 and result.items[1].score == result.items[0].score
    if tied_best and result.confident and section is not None and intent == Intent.DRUG_INFO:
        tied_products = [
            product for match in result.items if match.score == result.items[0].score
            if (product := db.get(Drug, match.drug_id)) is not None
        ]
        if len(tied_products) > 1:
            ing_sets = [set(p.active_ingredients or []) for p in tied_products if p.active_ingredients]
            common_ings = sorted(set.intersection(*ing_sets)) if ing_sets else []
            rag_check = rag_facts(retriever, common_ings, req.message, section) if common_ings else None
            if rag_check and rag_check.found:
                return _multi_product_ingredient_info(tied_products, req, section, retriever, settings)
            if retriever is not None:
                primary = _pick_canonical_product(tied_products)
                others = _filter_same_brand_variants(primary, tied_products)
                return _resolved_drug(
                    db, primary, req, intent, retriever, settings,
                    extra_variants=others, section_override=section,
                )
            return _multi_product_ingredient_info(tied_products, req, section, retriever, settings)
    if not result.confident or tied_best:
        prefix_matches = [m for m in result.items if m.name_prefix and m.score >= 89.0]
        if prefix_matches:
            candidates = [
                p for m in prefix_matches if (p := db.get(Drug, m.drug_id)) is not None
            ]
            if candidates:
                primary = _pick_canonical_product(candidates)
                others = _filter_same_brand_variants(primary, candidates)
                return _resolved_drug(
                    db, primary, req, intent, retriever, settings,
                    extra_variants=others, section_override=section,
                )
        top_score = result.items[0].score
        explicit_drug_cue = (
            intent == Intent.ALTERNATIVES
            or requests_price(req.message)
            or asks_active_ingredient(req.message)
            or section is not None
            or any(ch.isdigit() for ch in query)
        )
        if top_score < (76.0 if explicit_drug_cue else 84.0):
            if english:
                return ChatResponse(
                    intent=Intent.CONVERSATION.value,
                    answer=(
                        "I couldn't recognize a clear medicine name in your message. "
                        "Ask me about a specific medicine, a cheaper alternative, a drug interaction, "
                        "or describe a mild symptom and I'll help right away!"
                    ),
                )
            return ChatResponse(
                intent=Intent.CONVERSATION.value,
                answer=(
                    "ملقيتش اسم دواء واضح في كلامك — لو بتسأل عن سعر دواء، بديل أرخص، "
                    "تداخل بين دوائين، أو عندك عرض معين، اكتبلي التفاصيل وهساعدك فوراً!"
                ),
            )
        top = db.get(Drug, result.items[0].drug_id)
        prompt = (
            f"Did you mean {top.name_en if top else ''}? If not, please try another spelling."
            if english else
            f"تقصد {top.name_en if top else ''}؟ لو لأ، جرّب تكتب الاسم بشكل تاني."
        )
        return ChatResponse(
            intent=Intent.SEARCH.value,
            answer=prompt,
            drug_ids=[m.drug_id for m in result.items[:3]],
        )
    drug = db.get(Drug, result.items[0].drug_id)
    if drug is None:
        return ChatResponse(intent=Intent.SEARCH.value, answer=messages.DRUG_NOT_FOUND)
    return _resolved_drug(db, drug, req, intent, retriever, settings, section_override=section)


def _variants_fact(extra_variants: list[Drug] | None, *, english: bool = False) -> Fact | None:
    if not extra_variants:
        return None
    parts = []
    for variant in extra_variants[:3]:
        if variant.price_egp is not None and not variant.price_missing:
            price = f"{variant.price_egp:g} EGP" if english else f"{variant.price_egp:g} جنيه"
            parts.append(f"{variant.name_en} ({price})")
        else:
            parts.append(variant.name_en)
    if not parts:
        return None
    if english:
        return Fact("variants", "Other available packs/strengths: " + ", ".join(parts) + ".")
    return Fact("variants", "عبوات/تركيزات أخرى متاحة: " + "، ".join(parts) + ".")


def _resolved_drug(db: Session, drug: Drug, req: ChatRequest, intent: Intent,
                   retriever: HybridRetriever | None, settings: Settings,
                   extra_variants: list[Drug] | None = None,
                   section_override: str | None = None) -> ChatResponse:
    english = is_english_query(req.message)
    account_warning = _account_warning(db, drug, req)
    if intent == Intent.ALTERNATIVES:
        if account_warning:
            ing = " + ".join(drug.active_ingredients or [])
            ing_note = f" ({ing})" if ing else ""
            if english:
                detail = (
                    f"{account_warning}\n"
                    f"Exact equivalents share the same active ingredient{ing_note}, "
                    "so they carry the same allergy/safety risk. Please consult your doctor "
                    "or pharmacist for a safe alternative from a different drug class."
                )
            else:
                detail = (
                    f"⚠️ {account_warning}\n"
                    f"لا يمكن ترشيح «مثيل مباشر» لأن كل مثائل {drug.name_en} تحتوي على نفس المادة "
                    f"الفعالة{ing_note} التي تسبب التعارض. لاختيار بديل آمن من مجموعة دوائية مختلفة "
                    "تماماً راجع الطبيب أو الصيدلي — أو اكتب العرض البسيط الذي تعاني منه "
                    "(مثل: «عندي صداع») لأقترح لك خياراً آمناً بدون روشتة بعد استبعاد المواد الممنوعة."
                )
            return _refusal("REFUSE", "ACCOUNT_SAFETY_CONFLICT", detail)
        res = find_alternatives(db, drug)
        filtered_out = 0
        if res.equivalents:
            safe_alts = []
            for alt in res.equivalents:
                alt_drug = db.get(Drug, alt.id)
                if alt_drug is not None and _account_warning(db, alt_drug, req) is not None:
                    filtered_out += 1
                    continue
                safe_alts.append(alt)
            res = res.model_copy(update={"equivalents": safe_alts}) if hasattr(res, "model_copy") else res
            if not hasattr(res, "model_copy"):
                res.equivalents = safe_alts
            if not safe_alts and filtered_out:
                res.note = "NONE_FOUND"
        facts = alternatives_facts(drug, res, english=english)
        if filtered_out:
            facts.append(Fact(
                "account_safety",
                "تم استبعاد بديل أو أكثر بسبب تعارض محتمل مع بيانات حسابك أو حساسيتك المسجلة.",
            ))
        if prescription_information_only(drug.active_ingredients or [], drug.dispensing_status):
            facts.append(Fact("prescription_scope", PRESCRIPTION_ONLY_WARNING))
        msg_norm = normalize(req.message, strip_definite_article=False)
        if requests_price(req.message) or "ارخص" in msg_norm or "cheaper" in req.message.lower():
            facts.insert(0, Fact("original_price", f"{drug.name_en}: {price_text(drug, english=english)}."))
        variant_fact = _variants_fact(extra_variants, english=english)
        if variant_fact is not None:
            facts.append(variant_fact)
        return ChatResponse(
            intent=intent.value, answer=grounded_answer(facts, settings, english=english), drug_ids=[drug.id],
            suggested_actions=_suggested_actions(drug, req),
        )
    facts = [f for f in drug_facts(db, drug, english=english) if f.id != "usage"]
    sources = []
    section = section_override if section_override is not None else detect_section(req.message)
    if section is not None:
        # A specific question: prefer reviewed RAG cards, falling back to the
        # product's catalog monograph when the retriever has no card for this ingredient.
        keep = {"name", "unavailable"}
        if requests_price(req.message):
            keep.add("price")
        facts = [f for f in facts if f.id in keep or f.id.startswith("flag")]
        rag = rag_facts(retriever, drug.active_ingredients or [], req.message, section)
        if rag.found:
            facts += rag.facts
            sources = rag.sources
        elif retriever is not None and (catalog_fact := catalog_section_fact(drug, section)) is not None:
            facts.append(catalog_fact)
        else:
            facts.append(Fact("rag_na", NOT_AVAILABLE))
    else:
        # General drug info query: include concise Arabic monograph summary unless
        # the user asked purely for the price.
        price_only = requests_price(req.message) and not asks_active_ingredient(req.message)
        if not price_only and (summary := catalog_summary_fact(drug)) is not None:
            facts.append(summary)
    variant_fact = _variants_fact(extra_variants, english=english)
    if variant_fact is not None:
        facts.append(variant_fact)
    if not drug.in_core:
        facts.append(Fact(
            "partial",
            "Catalog data for this product is partial, so alternatives are not suggested."
            if english else "بيانات المنتج ده ناقصة، فمش بنقترح له بدائل.",
        ))
    if prescription_information_only(drug.active_ingredients or [], drug.dispensing_status):
        facts.append(Fact("prescription_scope", PRESCRIPTION_ONLY_WARNING))
    if account_warning:
        facts.insert(0, Fact("account_safety", f"⚠️ {account_warning}"))
    return ChatResponse(intent=Intent.DRUG_INFO.value, answer=grounded_answer(facts, settings, english=english),
                        drug_ids=[drug.id], sources=sources,
                        suggested_actions=_suggested_actions(drug, req, blocked=account_warning is not None))
