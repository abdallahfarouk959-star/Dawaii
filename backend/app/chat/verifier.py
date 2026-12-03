"""Answer verification: every number and every Latin token in a sentence must appear in
one of the facts it cites (PRD 8.5). On failure the caller falls back to the extractive
answer built directly from the facts."""

import re
from dataclasses import dataclass

from ..engines.text_norm import normalize

_NUM = re.compile(r"\d+(?:\.\d+)?")
_LATIN = re.compile(r"[a-z][a-z\-]{2,}")


@dataclass(frozen=True)
class Fact:
    id: str
    text: str


@dataclass(frozen=True)
class Sentence:
    text: str
    fact_ids: tuple[str, ...]


def _numbers(text: str) -> set[str]:
    return set(_NUM.findall(normalize(text, strip_definite_article=False)))


def _latin(text: str) -> set[str]:
    return set(_LATIN.findall(text.lower()))


def verify(sentences: list[Sentence], facts: list[Fact]) -> tuple[bool, list[str]]:
    by_id = {f.id: f for f in facts}
    errors: list[str] = []
    for i, s in enumerate(sentences):
        if not s.fact_ids:
            errors.append(f"sentence {i}: no fact cited")
            continue
        missing = [fid for fid in s.fact_ids if fid not in by_id]
        if missing:
            errors.append(f"sentence {i}: unknown fact ids {missing}")
            continue
        cited = " ".join(by_id[fid].text for fid in s.fact_ids)
        extra_nums = _numbers(s.text) - _numbers(cited)
        if extra_nums:
            errors.append(f"sentence {i}: ungrounded numbers {sorted(extra_nums)}")
        extra_words = _latin(s.text) - _latin(cited)
        if extra_words:
            errors.append(f"sentence {i}: ungrounded words {sorted(extra_words)}")
    return (not errors, errors)
