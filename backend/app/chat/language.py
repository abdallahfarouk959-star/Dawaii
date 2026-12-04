"""Bounded local Egyptian-Arabic entity cleanup; never rewrites a clinical decision.

Only catalog-query filler is removed. The input gate and intent classifier must
always inspect the original incoming message before this function is called.
No question text is sent to an external model to extract an entity.
"""

import re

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
    "للبرد", "للصداع", "للمغص", "للكحه", "للحموضه", "للحراره", "للالتهاب",
    "موانع", "تحذيرات", "نشرته", "نشره", "مكونات", "مكوناته",
    "مين", "تاني", "غيره", "غيرها", "بداله", "بدالها", "ليه", "ليها", "فيها", "فيه",
    "تعرف", "يعرف", "بقولك", "انت", "انتي", "انا", "عاوزه", "عايزه", "محتاج", "محتاجه",
    "اعراضه", "اعراضها", "اضرارهم", "سعرهم", "وهو", "وهي", "بعد", "اذنك", "سمحتي",
    "active", "ingredient", "ingredients", "used", "uses", "info", "information",
}

_CATALOG_NAME_ALIASES: dict[str, str] = {
    **dict.fromkeys(
        (
            "بنادول", "للبنادول", "لبنادول", "للبانادول", "لبانادول",
            "باندول", "للباندول", "لباندول",
        ),
        "بانادول",
    ),
    **dict.fromkeys(("كنجستال", "للكنجستال", "لكنجستال", "لكونجستال", "للكونجستال"), "كونجستال"),
    **dict.fromkeys(("اوجمانتين", "لاوجمنتين", "للاوجمنتين", "اوجمنتن"), "اوجمنتين"),
    **dict.fromkeys(("لكتافلام", "للكتافلام", "كتفلام", "كاتافلام"), "كتافلام"),
    **dict.fromkeys(("لبروفين", "للبروفين", "بروفن"), "بروفين"),
    **dict.fromkeys(("لكونكور", "للكونكور", "كونكر"), "كونكور"),
    **dict.fromkeys(("لدافلون", "للدافلون", "دفلون"), "دافلون"),
    **dict.fromkeys(("لاوميبرازول", "للاوميبرازول"), "اوميبرازول"),
    **dict.fromkeys(("لانتينال", "للانتينال"), "انتينال"),
    **dict.fromkeys(("لفولتارين", "للفولتارين"), "فولتارين"),
    **dict.fromkeys(("لهايبيوتك", "للهايبيوتك", "هيبوتك"), "هايبيوتك"),
    **dict.fromkeys(("لاسبوسيد", "للاسبوسيد"), "اسبوسيد"),
    **dict.fromkeys(("لزيرتك", "للزيرتك"), "زيرتك"),
    **dict.fromkeys(("لكلاريتين", "للكلاريتين"), "كلاريتين"),
    **dict.fromkeys(("لسيتال", "للسيتال"), "سيتال"),
}

_AR_UNIT_JOIN = re.compile(r"(\d+)\s+(جم|مجم|ملجم|جرام|مل)\b")
_EN_GRAM_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*g\b")


def colloquial_drug_query(text: str) -> str:
    return " ".join(token for token in drug_query(text).split() if token not in _CATALOG_FILLER)


def canonical_catalog_query(query: str) -> str:
    """Expand only explicit, whole-token catalog spelling aliases.

    This is a name spelling correction, not a product, ingredient or clinical
    inference. The matcher must still resolve the resulting query normally.
    """
    return " ".join(_CATALOG_NAME_ALIASES.get(token, token) for token in query.split())


def catalog_query_variants(query: str) -> list[str]:
    """Generate spacing/unit variants (e.g. '1 جم' <-> '1جم', '1g' <-> '1 gm') for catalog lookup."""
    variants: list[str] = [query]
    if not query:
        return variants
    ar_joined = _AR_UNIT_JOIN.sub(r"\1\2", query)
    if ar_joined != query and ar_joined not in variants:
        variants.append(ar_joined)
    en_gm = _EN_GRAM_RE.sub(r"\1 gm", query)
    if en_gm != query and en_gm not in variants:
        variants.append(en_gm)
    # Also try stripping a trailing unit word when preceded by a digit (e.g. "اوجمنتين 1 جم" -> "اوجمنتين 1")
    ar_num_only = _AR_UNIT_JOIN.sub(r"\1", query)
    if ar_num_only != query and ar_num_only not in variants:
        variants.append(ar_num_only)
    return variants
