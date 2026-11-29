"""Query/name normalization. Applied identically to stored names and to queries."""

import re

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_PUNCT = re.compile(r"[^\w\s]|_", re.UNICODE)
_SPACES = re.compile(r"\s+")
_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)
_LETTERS = str.maketrans(
    {
        "\u0623": "\u0627",  # alef with hamza above -> alef
        "\u0625": "\u0627",  # alef with hamza below -> alef
        "\u0622": "\u0627",  # alef with madda -> alef
        "\u0671": "\u0627",  # alef wasla -> alef
        "\u0649": "\u064a",  # alef maqsura -> ya
        "\u0629": "\u0647",  # ta marbuta -> ha
        "\u0624": "\u0648",  # waw with hamza -> waw
        "\u0626": "\u064a",  # ya with hamza -> ya
    }
)
_ARABIC_DECIMAL = str.maketrans({"\u066b": ".", "\u066c": ","})


def normalize(text: str | None, strip_definite_article: bool = True) -> str:
    """Lower-case, strip diacritics/tatweel, unify Arabic letters and digits.

    strip_definite_article trims a leading Arabic definite article per token when at least
    three characters remain (proposed rule; applied to names AND queries). Guardrails use
    strip_definite_article=False so their patterns stay simple.
    """
    if not text:
        return ""
    t = text.lower().translate(_ARABIC_DECIMAL)
    t = _DIACRITICS.sub("", t).replace("\u0640", "")
    t = t.translate(_LETTERS).translate(_DIGITS)
    t = _PUNCT.sub(" ", t)
    t = _SPACES.sub(" ", t).strip()
    if strip_definite_article:
        tokens = [
            tok[2:] if tok.startswith("\u0627\u0644") and len(tok) - 2 >= 3 else tok
            for tok in t.split(" ")
        ]
        t = " ".join(tokens)
    return t
