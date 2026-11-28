"""Composer turns verified facts into the answer text.

Default is extractive (facts are already fully formed sentences). To add an LLM later,
implement Composer, return Sentences that cite fact ids, and keep build_answer: it verifies
and falls back to the extractive text on any failure. The LLM must never receive the
user's health profile (docs/DECISIONS.md, ADR-2)."""

from typing import Protocol

from .verifier import Fact, Sentence, verify


class Composer(Protocol):
    def compose(self, facts: list[Fact]) -> list[Sentence]: ...


class ExtractiveComposer:
    def compose(self, facts: list[Fact]) -> list[Sentence]:
        return [Sentence(text=f.text, fact_ids=(f.id,)) for f in facts]


def build_answer(facts: list[Fact], composer: Composer | None = None) -> str:
    composer = composer or ExtractiveComposer()
    try:
        sentences = composer.compose(facts)
        ok, _errors = verify(sentences, facts)
    except Exception:  # noqa: BLE001 - any composer failure must fall back, never propagate
        ok, sentences = False, []
    if not ok:
        sentences = ExtractiveComposer().compose(facts)
    return "\n".join(s.text for s in sentences)
