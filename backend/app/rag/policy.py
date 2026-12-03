"""RAG content policy: what may be indexed and answered. See docs/SAFETY.md.

Dosing, pregnancy, children, interactions and overdose are NEVER indexed: those questions are
refused at the input gate and the leaflet is the reference. Cards are linted so that no
dose-like text can enter the index even by accident."""

import re

# canonical section id -> accepted headings (normalized lower-case)
SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "uses": ("what it is used for", "uses", "الاستخدام", "بيستخدم في ايه", "بيستخدم في إيه"),
    "ask_first": ("who should ask a pharmacist first", "ask a pharmacist first",
                  "اسأل الصيدلي قبل", "مين يسأل الصيدلي الأول"),
    "side_effects": ("common side effects", "side effects", "الأعراض الجانبية",
                     "الاعراض الجانبية", "الأضرار الجانبية", "الاضرار الجانبية",
                     "أضرار", "اضرار"),
    "general_instructions": ("general instructions", "تعليمات عامة"),
}
ALLOWED_SECTIONS = frozenset(SECTION_ALIASES)

# Headings that are recognised only to be rejected with a clear message.
FORBIDDEN_HEADINGS = ("dose", "dosage", "pregnan", "breastfeed", "children", "pediatric",
                      "interaction", "overdose", "جرعة", "الجرعة", "حمل", "رضاعة", "أطفال",
                      "تفاعل", "جرعة زائدة")

_UNITS = r"(mg|mcg|µg|ug|g|gm|ml|iu|i\.u|units?|tablets?|caps?|capsules?|drops?|sachets?|puffs?|" \
         r"مجم|ملجم|مجم|جم|جرام|مل|وحدة|وحدات|قرص|أقراص|اقراص|كبسولة|كبسولات|نقطة|نقط|ملعقة|حبة|حبوب)"
DOSE_PATTERNS = [
    re.compile(rf"\d+(?:[.,]\d+)?\s*{_UNITS}\b", re.I),                       # 500 mg, 5 مل
    re.compile(r"\b(once|twice|three times|\d+\s*times)\s+(a\s+)?(day|daily)\b", re.I),
    re.compile(r"every\s+\d+\s*(hours?|hrs?)", re.I),
    re.compile(r"(مرة|مرتين|مرات|\d+\s*مرات?)\s*(في|ب)?\s*(ال)?يوم"),
    re.compile(r"كل\s*\d+\s*(ساعة|ساعات)"),
    re.compile(r"\d+\s*(–|-|to|الى|إلى)\s*\d+\s*" + _UNITS, re.I),
]


def canonical_section(heading: str) -> str | None:
    h = heading.strip().lower()
    for sid, aliases in SECTION_ALIASES.items():
        if h in (a.lower() for a in aliases):
            return sid
    return None


def is_forbidden_heading(heading: str) -> bool:
    h = heading.strip().lower()
    return any(f in h for f in FORBIDDEN_HEADINGS)


def lint_text(text: str) -> list[str]:
    """Return the dose-like fragments found in text (empty list = clean)."""
    found: list[str] = []
    found += [ch for ch in text if ch.isdigit()]
    # Standalone measurement tokens only: never match letters inside Arabic words.
    found += re.findall(r"(?<!\w)(?:mg|mcg|ug|µg|ml|iu|g|gm|kg|مجم|ملجم|جرام|مل)(?!\w)", text, re.I)
    restricted = (
        r"pregnan\w*|breastfeed\w*|pediatric\w*|paediatric\w*|children|overdose|dosage|"
        r"\bdoses?\b|\binteractions?\b|(?:ال|لل|بال|و|ل)?(?:جرع\w*|حوامل|حامل|حمل|"
        r"رضاع\w*|أطفال\w*|اطفال\w*|طفل\w*|تداخلات|تداخل|تفاعلات)|برضع|بترض\w*|حباي\w*|مميعات|وارفارين|"
        r"كلوبيدوجريل|ميثوتريكسات|سيكلوسبورين"
    )
    found += [m.group(0) for m in re.finditer(r"(?<!\w)(?:" + restricted + r")(?!\w)", text, re.I)]
    for pat in DOSE_PATTERNS:
        found += [m.group(0) for m in pat.finditer(text)]
    return found
