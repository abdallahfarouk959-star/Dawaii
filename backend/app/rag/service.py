"""Turns retrieval results into verified Facts for the chat pipeline."""

import re
from dataclasses import dataclass

from ..chat.verifier import Fact
from ..engines.text_norm import normalize
from ..schemas import SourceRef
from .retriever import Hit, HybridRetriever

SECTION_AR = {
    "uses": "الاستخدام", "ask_first": "اسأل الصيدلي أولا لو", "side_effects": "الأعراض الجانبية الشائعة",
    "general_instructions": "تعليمات عامة",
}
NOT_AVAILABLE = "المعلومة دي مش متاحة عندنا حاليا. راجع النشرة الداخلية أو اسأل الصيدلي."

_SUBINTENTS: list[tuple[str, re.Pattern]] = [
    ("side_effects", re.compile(
        r"اعراض (ال)?جانبيه|مضاعفات|اثار (ال)?جانبيه|اضرار|ضرر|side effect"
    )),
    ("ask_first", re.compile(r"موانع|ميصحش|ممنوع|محتاج اسال|مين (لازم|يسال)|contraindic|who should|avoid")),
    ("general_instructions", re.compile(
        r"ازاي (اخد|استخدم|اتناول)|مع الاكل|قبل الاكل|بعد الاكل|how (to )?take|with food")),
    ("uses", re.compile(r"بيستخدم|استخدام|بيعمل ايه|بيعالج|لايه|used for|what is .* for|what does .* do")),
]


def detect_section(text: str) -> str | None:
    t = normalize(text, strip_definite_article=False)
    for section, pat in _SUBINTENTS:
        if pat.search(t):
            return section
    return None


@dataclass
class RagResult:
    facts: list[Fact]
    sources: list[SourceRef]
    found: bool


def rag_facts(retriever: HybridRetriever | None, ingredients: list[str], question: str,
              section: str | None) -> RagResult:
    if retriever is None or not ingredients:
        return RagResult([], [], False)
    hits: list[Hit]
    if section is not None:
        hits = retriever.section_chunks(ingredients, [section])
    else:
        hits = retriever.retrieve(question, ingredients)
    if not hits:
        return RagResult([], [], False)
    facts: list[Fact] = []
    sources: dict[tuple[str, str, str], SourceRef] = {}
    multi = len({h.ingredient_key for h in hits}) > 1
    for i, h in enumerate(hits):
        label = SECTION_AR.get(h.section, h.section)
        prefix = f"{h.ingredient_key} - {label}: " if multi else f"{label}: "
        facts.append(Fact(f"rag{i}", prefix + h.text))
        sources[(h.source_name, h.reviewed_by, h.reviewed_at)] = SourceRef(
            name=h.source_name, reviewed_by=h.reviewed_by, reviewed_at=h.reviewed_at)
    return RagResult(facts, list(sources.values()), True)
