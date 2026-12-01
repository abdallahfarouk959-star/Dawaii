"""Bounded local Egyptian-Arabic entity cleanup; never rewrites a clinical decision.

Only catalog-query filler is removed. The input gate and intent classifier must
always inspect the original incoming message before this function is called.
No question text is sent to an external model to extract an entity.
"""

from .intents import drug_query

_CATALOG_FILLER = {
    "بكام", "بكم", "دلوقتي", "النهارده", "ممكن", "تقوللي", "تقولي", "تقول", "يعني", "بتاع",
    "تعرفني", "اسمه", "اسم", "الدوا", "الدواء", "عندك", "عندكم", "دكتور", "يا", "باشا",
    "داكتور", "اعرفني", "احكيلي", "معلومات", "معلوماته", "الاعراض", "اعراض", "الجانبيه",
    "جانبيه", "اي", "للدواء", "للدوا", "السعر", "سعرها",
}


def colloquial_drug_query(text: str) -> str:
    return " ".join(token for token in drug_query(text).split() if token not in _CATALOG_FILLER)
