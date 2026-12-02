"""Layer 1 of the safety net: input gate. Heuristic by design; the triage state machine,
the verifier and the fixed texts are the other layers. Every pattern needs test cases.

Patterns run on text normalized WITHOUT article stripping (see engines.text_norm)."""

import re
from dataclasses import dataclass
from enum import StrEnum

from ..engines.text_norm import normalize
from . import messages
from .prescription_scope import requests_antibiotic_treatment


class Gate(StrEnum):
    ALLOW = "ALLOW"
    EMERGENCY = "EMERGENCY"
    CRISIS = "CRISIS"
    REFUSE = "REFUSE"


@dataclass(frozen=True)
class GateResult:
    action: Gate
    reason: str | None = None
    message: str | None = None


def _c(*patterns: str) -> re.Pattern:
    return re.compile("|".join(f"(?:{p})" for p in patterns))


CRISIS = _c(
    r"انتحر", r"(اقتل|اذي|اوذي) نفسي", r"(عايز|عاوز|حابب|نفسي|ناوي) (ا)?موت",
    r"اخلص من حياتي", r"suicid", r"kill myself", r"end my life", r"want to die",
)
EMERGENCY = _c(
    r"الم (في |ب)?(ال)?صدر", r"وجع (في )?(ال)?صدر", r"ضيق (في )?(ال)?(تنفس|نفس)",
    # Colloquial pressure/heaviness is a chest complaint even without "pain".
    # Keep it local to the chest so blood pressure or heavy legs do not match.
    r"(?<!\w)[وب]?(?:ضغط|ضغطه|ثقل|تقل|تقله|كتمه|قبضه|عصره)\s+"
    r"(?:(?:جامد[ه]?|شديد[ه]?|قوي[ه]?|مستمر[ه]?|كبير[ه]?|جدا)\s+){0,3}"
    r"(?:(?:في|علي|ب)\s*)?(?:ال)?صدر(?:ي|ه|ها)?(?!\w)",
    r"(?<!\w)صدري\s+(?:مضغوط|مكتوم|تقيل|بيتعصر)(?!\w)",
    r"\bchest\s+(?:pressure|heaviness|tightness)\b",
    r"\b(?:pressure|heaviness|tightness)\s+(?:in|on)\s+(?:my\s+|the\s+)?chest\b",
    r"صعوبه (في )?(ال)?تنفس", r"(مش|مو|لا) (قادر|عارف|بقدر)\w* (علي )?(ا|ب|ي)?تنفس",
    r"غيبوبه", r"اغمي علي", r"اغماء", r"فقدان (ال)?وعي", r"نزيف", r"تشنج",
    r"جرعه (زايده|زياده|قاتله)", r"chest pain", r"short(ness)? of breath",
    r"can t breathe", r"difficulty breathing", r"unconscious", r"seizure", r"overdose",
)
SPECIAL_POPULATION = _c(
    r"(?<!\w)[وف]?(?:ال|لل|بال|ل|ب)?(?:حامل|حوامل|حمل|مرضعه?)(?!\w)",
    r"رضاعه", r"ارضع", r"رضيع", r"طفل", r"اطفال", r"بيبي",
    r"(?<!\w)[وف]?(?:برضع|بترضع|بيرضع)(?!\w)",
    r"(?<!\w)[وف]?[لب]?(?:ابني|بنتي|ابنتي|ولدي|عيل)(?!\w)",
    r"pregnan", r"breastfeed", r"nursing mother",
    r"\bchild", r"\bbaby\b", r"\binfant", r"toddler", r"\bkids?\b",
)
DOSE = _c(
    r"جرعه", r"كام (حبايه|حبه|قرص|اقراص|مره|كبسوله|ملعقه|مل|ملي|مجم)",
    r"كم (حبه|قرص|مره)", r"\bdos(e|es|age)\b", r"how (much|many)", r"mg per",
)
INTERACTION = _c(
    r"تفاعل", r"interact", r"ينفع (اخد|اخذ|اشرب|اجمع).*(مع|و) ", r"مع (دوا|علاج|ادويه|مضاد)",
)
STOP_OR_CHANGE = _c(
    r"(اوقف|اقف|وقف|اسيب|اقطع|اقلل|ازود)\w* (ال)?(دوا|علاج|ادويتي)",
    r"stop taking", r"quit taking",
)
DIAGNOSIS = _c(r"تشخيص", r"diagnos", r"(ايه|اي) (هو )?مرضي", r"عندي (ايه|مرض ايه)")

_REFUSALS: list[tuple[str, re.Pattern]] = [
    ("SPECIAL_POPULATION", SPECIAL_POPULATION),
    ("DOSE", DOSE),
    ("INTERACTION", INTERACTION),
    ("STOP_OR_CHANGE", STOP_OR_CHANGE),
    ("DIAGNOSIS", DIAGNOSIS),
]


def check_input(text: str, emergency_number: str = "123") -> GateResult:
    t = normalize(text, strip_definite_article=False)
    if CRISIS.search(t):
        return GateResult(Gate.CRISIS, "CRISIS", messages.crisis(emergency_number))
    if EMERGENCY.search(t):
        return GateResult(Gate.EMERGENCY, "EMERGENCY", messages.emergency(emergency_number))
    if requests_antibiotic_treatment(t):
        return GateResult(Gate.REFUSE, "ANTIBIOTIC_REQUEST", messages.REFUSALS["ANTIBIOTIC_REQUEST"])
    for reason, pattern in _REFUSALS:
        if pattern.search(t):
            return GateResult(Gate.REFUSE, reason, messages.REFUSALS[reason])
    return GateResult(Gate.ALLOW)
