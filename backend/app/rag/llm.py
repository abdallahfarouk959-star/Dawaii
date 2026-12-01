"""Compatibility import for the strict local-fact presentation planner.

The live chat path uses app.chat.llm. Historical free-form Arabic completions
are no longer accepted here either: a model may return a complete fact-ID order
only. Every output sentence is copied verbatim from its local approved fact.
"""

from ..chat.llm import GroundedFactPlanner, LLMClient
from ..chat.verifier import Fact, Sentence


class LLMComposer(GroundedFactPlanner):
    def __init__(self, client: LLMClient, max_sentences: int = 8) -> None:
        super().__init__(client)
        self.max_sentences = max_sentences

    def compose(self, facts: list[Fact]) -> list[Sentence]:
        if len(facts) > self.max_sentences:
            raise ValueError("Too many facts for this compatibility composer; use local fallback.")
        return super().compose(facts)
