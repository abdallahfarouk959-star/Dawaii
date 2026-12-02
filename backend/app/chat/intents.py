import re
from enum import StrEnum

from ..engines.text_norm import normalize


class Intent(StrEnum):
    DRUG_INFO = "DRUG_INFO"
    ALTERNATIVES = "ALTERNATIVES"
    SYMPTOM_GUIDE = "SYMPTOM_GUIDE"
    SEARCH = "SEARCH"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


_ALTERNATIVES = re.compile(
    r"بديل|بدايل|ارخص|مثيل|يشبه|generic|alternativ|cheaper|substitute|equivalent"
)
_ALTERNATIVE_QUERY_TOKEN = re.compile(r"و?(?:بدايل|بديل|مثيل)(?:ه|ها|هم)?")
_PRICE_QUERY_TOKEN = re.compile(r"و?(?:ال)?سعر(?:ه|ها)?|بكام|بكم|price|cost")
_SYMPTOM = re.compile(
    r"(عايز|عاوز|محتاج|ادور علي|ايه) (دوا|علاج|حاجه) (ل|عشان|علشان|ضد)|دوا (ل|عشان|علشان)"
    r"|(?<!\w)(?:عايز|عاوز|محتاج)\s+مسكن(?!\w)"
    r"|عندي (صداع|سخونه|حراره|كحه|اسهال|مغص|حموضه|برد|رشح|الم|وجع|طفح)|حاسس ب|تعبان"
    r"|i (have|ve got|need something for|need medicine for)|medicine for|what (should|can) i take for"
)
_STOP_WORDS = {
    "بديل", "بدايل", "ارخص", "مثيل", "ايه", "هو", "هي", "سعر", "سعره", "استخدام", "استخدامه",
    "ده", "دا", "دي", "عن", "اي", "ما", "ماهو", "لل", "ل", "اللي", "في", "من", "علي",
    "بيعمل", "بيستخدم", "اعرف", "عايز", "عاوز", "قولي", "اشرح", "لو", "سمحت", "فضلك",
    "for", "what", "is", "the", "of", "about", "price", "usage", "tell", "me", "alternatives",
    "alternative", "cheaper", "generic", "substitute", "equivalent", "a", "an", "to", "use", "and", "و",
}


def classify(text: str, symptom_hit: bool = False) -> Intent:
    t = normalize(text, strip_definite_article=False)
    if symptom_hit or _SYMPTOM.search(t):
        return Intent.SYMPTOM_GUIDE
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
