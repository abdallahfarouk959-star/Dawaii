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
    "جانبيه", "اضرار", "الاضرار", "ضرر", "اضراره", "اضرارها", "اي", "للدواء", "للدوا", "السعر", "سعرها",
    "طيب", "طب", "هيا", "بتاعت", "بتاعته", "بتاعتها", "بتاعهم", "بتاعتهم", "كام",
    "دوا", "دواء", "are", "side", "effect", "effects",
    "ماده", "فعاله", "استخدامات", "استخداماته", "واستخداماته",
    "استخدامها", "واستخدامها", "استخدامهم", "واستخدامهم",
}

_CATALOG_NAME_ALIASES = dict.fromkeys(
    (
        "بنادول", "للبنادول", "لبنادول", "للبانادول", "لبانادول",
        "باندول", "للباندول", "لباندول",
    ),
    "بانادول",
)


def colloquial_drug_query(text: str) -> str:
    return " ".join(token for token in drug_query(text).split() if token not in _CATALOG_FILLER)


def canonical_catalog_query(query: str) -> str:
    """Expand only explicit, whole-token catalog spelling aliases.

    This is a name spelling correction, not a product, ingredient or clinical
    inference. The matcher must still resolve the resulting query normally.
    """
    return " ".join(_CATALOG_NAME_ALIASES.get(token, token) for token in query.split())
