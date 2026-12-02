"""Chat orchestration: gate -> router -> deterministic engines -> composer -> verifier."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..engines.matcher import Matcher
from ..engines.substitute import find_alternatives
from ..engines.text_norm import normalize
from ..errors import AppError
from ..models import Drug, DrugIngredient
from ..rag.retriever import HybridRetriever
from ..rag.service import NOT_AVAILABLE, detect_section, rag_facts
from ..schemas import ChatRequest, ChatResponse, ChatState, NextQuestion, QuestionOption
from . import messages
from .composer import build_answer
from .guardrails import Gate, check_input
from .intents import Intent, classify, requests_price
from .language import canonical_catalog_query, colloquial_drug_query
from .llm import grounded_answer
from .prescription_scope import PRESCRIPTION_ONLY_WARNING, prescription_information_only
from .profile import effective_gate_answers
from .tools import alternatives_facts, drug_facts, price_text
from .triage.fsm import VALID_ANSWERS, next_step
from .triage.kb import TriageKB
from .triage.products import approved_products
from .verifier import Fact

OPTIONS = [
    QuestionOption(value="yes", label_ar="نعم"),
    QuestionOption(value="no", label_ar="لا"),
    QuestionOption(value="unknown", label_ar="مش عارف"),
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


def handle_chat(
    db: Session, matcher: Matcher, kb: TriageKB, settings: Settings, req: ChatRequest,
    retriever: HybridRetriever | None = None,
) -> ChatResponse:
    gate = check_input(req.message, settings.emergency_number)
    if gate.action != Gate.ALLOW:
        return _refusal(gate.action.value, gate.reason or gate.action.value, gate.message or "")

    state = req.state
    if state is not None:
        _validate_state(kb, state)
    in_flow = state is not None and state.symptom_id is not None
    prior_products = _followup_products(db, req.recommended_drug_ids)
    last_mentioned_products = _followup_products(db, req.last_mentioned_drug_ids)

    symptom = kb.find_symptom(req.message) if kb.available else None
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
    intent = Intent.SYMPTOM_GUIDE if in_flow else classify(req.message, symptom_hit=symptom is not None)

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
        return ChatResponse(
            intent="SYMPTOM_GUIDE", answer=None, state=new_state,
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
        if not products:
            return _refusal("SYMPTOM_GUIDE", "NO_APPROVED_PRODUCT_FOR_THIS_CONTEXT", messages.HANDOFF)
        facts = [Fact("eligible", "منتجات متاحة بدون روشتة اجتازت التحقق للعرض ده:")]
        facts.extend(Fact(f"otc{i}", f"{product.name_en}: {price_text(product)}.")
                     for i, product in enumerate(products))
        if step.excluded:
            facts.append(Fact("excluded", "اتشال من الاقتراحات: " + "، ".join(
                f"{ing} ({reason})" for ing, reason in step.excluded) + "."))
        facts.append(Fact("handoff", "اسأل الصيدلي قبل ما تاخد أي دوا، وراجع النشرة الداخلية."))
        ids = [product.id for product in products]
        return ChatResponse(intent="SYMPTOM_GUIDE", answer=build_answer(facts),
                            drug_ids=ids, state=new_state)
    return _refusal("SYMPTOM_GUIDE", "SYMPTOM_UNAVAILABLE", messages.SYMPTOM_UNAVAILABLE)


def _clarify_drug() -> ChatResponse:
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


def _drug(db: Session, matcher: Matcher, req: ChatRequest, intent: Intent,
          retriever: HybridRetriever | None, settings: Settings,
          prior_products: list[Drug] | None = None,
          last_mentioned_products: list[Drug] | None = None) -> ChatResponse:
    query = canonical_catalog_query(colloquial_drug_query(req.message))
    section = detect_section(req.message)
    if not query:
        if section is not None and last_mentioned_products is not None:
            if len(last_mentioned_products) == 1:
                return _resolved_drug(db, last_mentioned_products[0], req, intent, retriever, settings)
            if len(last_mentioned_products) > 1:
                return _multi_product_ingredient_info(
                    last_mentioned_products, req, section, retriever, settings,
                )
        if prior_products is not None and len(prior_products) == 1:
            return _resolved_drug(db, prior_products[0], req, intent, retriever, settings)
        return _clarify_drug()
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
    result = matcher.search(query, limit=5)
    if not result.items:
        return ChatResponse(intent=Intent.SEARCH.value, answer=messages.DRUG_NOT_FOUND)
    tied_best = len(result.items) > 1 and result.items[1].score == result.items[0].score
    if not result.confident or tied_best:
        top = db.get(Drug, result.items[0].drug_id)
        return ChatResponse(
            intent=Intent.SEARCH.value,
            answer=f"تقصد {top.name_en if top else ''}؟ لو لأ، جرّب تكتب الاسم بشكل تاني.",
            drug_ids=[m.drug_id for m in result.items[:3]],
        )
    drug = db.get(Drug, result.items[0].drug_id)
    if drug is None:
        return ChatResponse(intent=Intent.SEARCH.value, answer=messages.DRUG_NOT_FOUND)
    return _resolved_drug(db, drug, req, intent, retriever, settings)


def _resolved_drug(db: Session, drug: Drug, req: ChatRequest, intent: Intent,
                   retriever: HybridRetriever | None, settings: Settings) -> ChatResponse:
    if intent == Intent.ALTERNATIVES:
        facts = alternatives_facts(drug, find_alternatives(db, drug))
        if prescription_information_only(drug.active_ingredients or [], drug.dispensing_status):
            facts.append(Fact("prescription_scope", PRESCRIPTION_ONLY_WARNING))
        if requests_price(req.message):
            facts.insert(0, Fact("original_price", f"{drug.name_en}: {price_text(drug)}."))
        return ChatResponse(intent=intent.value, answer=grounded_answer(facts, settings), drug_ids=[drug.id])
    # Catalog usage text has no knowledge-card review provenance.
    facts = [f for f in drug_facts(db, drug) if f.id != "usage"]
    sources = []
    section = detect_section(req.message)
    if section is not None:
        # A specific question: answer it from the reviewed cards, not with the whole drug sheet.
        keep = {"name", "unavailable"}
        facts = [f for f in facts if f.id in keep or f.id.startswith("flag")]
        rag = rag_facts(retriever, drug.active_ingredients or [], req.message, section)
        if rag.found:
            facts += rag.facts
            sources = rag.sources
        else:
            facts.append(Fact("rag_na", NOT_AVAILABLE))
    if not drug.in_core:
        facts.append(Fact("partial", "بيانات المنتج ده ناقصة، فمش بنقترح له بدائل."))
    if prescription_information_only(drug.active_ingredients or [], drug.dispensing_status):
        facts.append(Fact("prescription_scope", PRESCRIPTION_ONLY_WARNING))
    return ChatResponse(intent=Intent.DRUG_INFO.value, answer=grounded_answer(facts, settings),
                        drug_ids=[drug.id], sources=sources)
