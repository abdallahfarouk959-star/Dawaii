"""Chat orchestration: gate -> router -> deterministic engines -> composer -> verifier."""

from sqlalchemy.orm import Session

from ..config import Settings
from ..engines.matcher import Matcher
from ..engines.substitute import find_alternatives
from ..errors import AppError
from ..models import Drug
from ..rag.retriever import HybridRetriever
from ..rag.service import NOT_AVAILABLE, detect_section, rag_facts
from ..schemas import ChatRequest, ChatResponse, ChatState, NextQuestion, QuestionOption
from . import messages
from .composer import build_answer
from .guardrails import Gate, check_input
from .intents import Intent, classify, requests_price
from .language import colloquial_drug_query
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

    symptom = kb.find_symptom(req.message) if kb.available else None
    intent = Intent.SYMPTOM_GUIDE if in_flow else classify(req.message, symptom_hit=symptom is not None)

    if intent == Intent.SYMPTOM_GUIDE:
        return _symptom(db, kb, req, state, symptom, settings)
    return _drug(db, matcher, req, intent, retriever, settings)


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


def _drug(db: Session, matcher: Matcher, req: ChatRequest, intent: Intent,
          retriever: HybridRetriever | None, settings: Settings) -> ChatResponse:
    result = matcher.search(colloquial_drug_query(req.message), limit=5)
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
