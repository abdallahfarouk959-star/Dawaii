import re
from enum import StrEnum

from ..engines.text_norm import normalize


class Intent(StrEnum):
    GREETING = "GREETING"
    CONVERSATION = "CONVERSATION"
    INTERACTION_CHECK = "INTERACTION_CHECK"
    DRUG_INFO = "DRUG_INFO"
    ALTERNATIVES = "ALTERNATIVES"
    SYMPTOM_GUIDE = "SYMPTOM_GUIDE"
    SEARCH = "SEARCH"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


_ARABIC_CHAR = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"[a-zA-Z]{2,}")
_ENGLISH_CUES = {
    "what", "how", "price", "cost", "cheaper", "alternative", "alternatives",
    "generic", "substitute", "used", "uses", "side", "effects", "effect",
    "active", "ingredient", "ingredients", "interaction", "interactions",
    "between", "hello", "hi", "hey", "thanks", "thank", "morning", "evening",
    "tell", "about", "does", "for", "with", "and",
}

_GREETING = re.compile(
    r"^(?:ازيك|ازيكم|ازاي الحال|عامل ايه|عامل اي|عامله ايه|عامله اي|اخبارك|اخبارك ايه|اخبارك اي|"
    r"ايه الاخبار|اي الاخبار|اهلا|اهلا بيك|اهلا وسهلا|السلام عليكم|سلام عليكم|وعليكم السلام|"
    r"مرحبا|مرحبا بك|صباح الخير|صباح الفل|مساء الخير|مساء الفل|هاي|هلو|الو|"
    r"يا دوايي|دوايي|يا دوائي|دوائي|شكرا|شكرا ليك|شكرا جزيلا|متشكر|تسلم|تمام|الحمد لله|"
    r"hello|hi|hey|how are you|good morning|good afternoon|good evening|thanks|thank you)"
    r"(?:\s+(?:يا|دوايي|دوائي|دكتور|باشا|فندم|عم|صاحبي|dawai|doc|there|bro|mate|friend|everyone))*$"
)
_CONVERSATION_META = re.compile(
    r"(?:انت\s+(?:مين|ايه|اي|نموذج|موديل|بوت|ذكاء|شات)|مين\s+انت|(?:^|\s)(?:ال)?(?:نموذج|موديل)(?:\s|$)|"
    r"متبقاش\s+حافظ|انت\s+حافظ|حافظ\s+مش\s+فاهم|بتفهم|بتشتغل\s+ازاي|تقدر\s+تعمل\s+(?:ايه|اي)|"
    r"(?:عملك|عاملك|برمجك|صممك|صنعك|مطورك)|who (?:are you|made you|built you|created you)|"
    r"what model(?: are you)?|what can you do)"
)
_GREETING_BLOCKERS = re.compile(
    r"(?<!\w)(?:سعر|بكام|بديل|بدايل|اعراض|عندي|صداع|برد|رشح|كحه|سخونه|مغص|حموضه|دوا|دواء|علاج|تداخل|"
    r"price|cost|alternative|side|symptom|drug|medicine|interaction)(?!\w)"
)

_INTERACTION_PAIR_AR = re.compile(
    r"(?:تداخل(?:\s+دوائي)?)\s+(?:بين|مع)\s+(.+?)\s+(?:و(?=\S)|مع\s+)(.+)"
)
_INTERACTION_PAIR_EN = re.compile(
    r"(?:drug\s+)?interactions?\s+between\s+(.+?)\s+and\s+(.+)"
)
_GENERIC_DRUG_NOUNS = {
    "دوا", "دواء", "الدوا", "الدواء", "ده", "دا", "دي", "التاني", "الثاني", "اخر", "تاني",
    "drug", "medicine", "medication", "this", "that", "other",
}

_ACTIVE_INGREDIENT_Q = re.compile(
    r"(?:ال)?ماده (?:ال)?فعاله|مكونات|بيحتوي علي ايه|تركيب(?:ه|ته)?|active ingredient|what is in"
)

_ALTERNATIVES = re.compile(
    r"بديل|بدايل|ارخص|مثيل|يشبه|generic|alternativ|cheaper|substitute|equivalent"
)
_ALTERNATIVE_QUERY_TOKEN = re.compile(r"و?(?:بدايل|بديل|مثيل)(?:ه|ها|هم)?")
_PHARMACY_CONCEPT = re.compile(
    r"(?:الفرق\s+بين.*(?:بديل|مثيل)|(?:^|\s)(?:ال)?(?:مثيل|بديل)\s+و(?:ال)?(?:بديل|مثيل)"
    r"|يعني\s+(?:ايه|اي)\s+(?:بديل|مثيل|ماده\s+فعاله))"
)
_PRICE_QUERY_TOKEN = re.compile(r"و?(?:ال)?سعر(?:ه|ها)?|بكام|بكم|price|cost")
_SYMPTOM = re.compile(
    r"(عايز|عاوز|محتاج|ادور علي|ايه) (دوا|علاج|حاجه) (ل|عشان|علشان|ضد)|دوا (ل|عشان|علشان)"
    r"|(?<!\w)(?:عايز|عاوز|محتاج)\s+مسكن(?!\w)"
    r"|عندي (صداع|سخونه|حراره|كحه|اسهال|امساك|مغص|حموضه|حرقان|برد|رشح|زكام|احتقان|الم|وجع|طفح|حساسيه)"
    r"|(?:معدتي|بطني|زوري|صدري|ضهري|مفاصلي)\s+(?:بتحرقني|بتوجعني|بيوجعني|وجعاني|وجعني)"
    r"|حرقان\s+(?:في\s+)?(?:المعده|الصدر|الزور)"
    r"|حاسس ب|تعبان"
    r"|i (have|ve got|need something for|need medicine for)|medicine for|what (should|can) i take for"
)
_STOP_WORDS = {
    "بديل", "بدايل", "ارخص", "مثيل", "ايه", "هو", "هي", "سعر", "سعره", "استخدام", "استخدامه",
    "ده", "دا", "دي", "عن", "اي", "ما", "ماهو", "مين", "لل", "ل", "اللي", "في", "من", "علي", "هل",
    "بيعمل", "بيستخدم", "وبيستخدم", "تستخدم", "يستخدم", "اعرف", "عايز", "عاوز", "قولي", "اشرح",
    "لو", "سمحت", "فضلك", "used", "does", "do", "how", "cost", "who",
    "for", "what", "is", "the", "of", "about", "price", "usage", "tell", "me", "alternatives",
    "alternative", "cheaper", "generic", "substitute", "equivalent", "a", "an", "to", "use", "and", "و",
}


def is_english_query(text: str) -> bool:
    """Return True when the user wrote a natural English question (not just a Latin brand name)."""
    if _ARABIC_CHAR.search(text):
        return False
    words = [w.lower() for w in _LATIN_WORD.findall(text)]
    if not words:
        return False
    if len(words) == 1:
        return words[0] in {"hello", "hi", "hey", "thanks"}
    return any(w in _ENGLISH_CUES for w in words)


def is_greeting(text: str) -> bool:
    t = normalize(text, strip_definite_article=False)
    if not t or _GREETING_BLOCKERS.search(t):
        return False
    if len(t.split()) > 6:
        return False
    return _GREETING.fullmatch(t) is not None


def _clean_pair_side(raw: str) -> str:
    cleaned = normalize(raw, strip_definite_article=False)
    tokens = [
        tok for tok in cleaned.split()
        if tok not in _GENERIC_DRUG_NOUNS and tok not in {"هل", "في", "يوجد", "بين", "مع", "و"}
    ]
    return " ".join(tokens).strip()


def extract_interaction_pair(text: str) -> tuple[str, str] | None:
    """Extract two named drugs from an explicit interaction query like 'تداخل بين كونكور وبروفين'."""
    t = normalize(text, strip_definite_article=False)
    m = _INTERACTION_PAIR_AR.search(t) or _INTERACTION_PAIR_EN.search(t)
    if not m:
        return None
    left = _clean_pair_side(m.group(1))
    right = _clean_pair_side(m.group(2))
    if len(left) < 2 or len(right) < 2 or left == right:
        return None
    return (left, right)


def asks_active_ingredient(text: str) -> bool:
    t = normalize(text, strip_definite_article=False)
    return _ACTIVE_INGREDIENT_Q.search(t) is not None


def is_conversation_meta(text: str) -> bool:
    t = normalize(text, strip_definite_article=False)
    return bool(t and _CONVERSATION_META.search(t) and not _GREETING_BLOCKERS.search(t))


def classify(text: str, symptom_hit: bool = False) -> Intent:
    t = normalize(text, strip_definite_article=False)
    if symptom_hit or _SYMPTOM.search(t):
        return Intent.SYMPTOM_GUIDE
    if extract_interaction_pair(text) is not None:
        return Intent.INTERACTION_CHECK
    if is_greeting(text):
        return Intent.GREETING
    if is_conversation_meta(text) or _PHARMACY_CONCEPT.search(t):
        return Intent.CONVERSATION
    if _ALTERNATIVES.search(t):
        return Intent.ALTERNATIVES
    return Intent.DRUG_INFO


def drug_query(text: str) -> str:
    """Remove intent words so the matcher sees (mostly) the drug name."""
    tokens = [tok for tok in normalize(text).split(" ")
              if tok and tok not in _STOP_WORDS and not _ALTERNATIVE_QUERY_TOKEN.fullmatch(tok)
              and not _PRICE_QUERY_TOKEN.fullmatch(tok)]
    return " ".join(tokens)


def requests_price(text: str) -> bool:
    return any(_PRICE_QUERY_TOKEN.fullmatch(tok) for tok in normalize(text, strip_definite_article=False).split())
