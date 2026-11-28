"""Optional LLM composer. The model only RE-PHRASES verified facts; the verifier (numbers and
Latin names must come from the cited facts) and the extractive fallback in
chat.composer.build_answer decide what the patient sees. The model never receives the user's
health profile. Choose a provider only after the legal review (docs/DECISIONS.md, ADR-3)."""

import json
import re
from typing import Protocol

from ..chat.verifier import Fact, Sentence

SYSTEM_PROMPT = (
    "You rewrite medicine facts in simple Egyptian Arabic. Rules: use ONLY the provided facts; "
    "never add, infer or change any number, drug name or claim; never give doses, diagnoses or "
    "advice to start/stop treatment; every sentence must cite the ids of the facts it uses. "
    'Return JSON only: {"sentences":[{"text":"...","fact_ids":["id"]}]}'
)


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class LLMComposer:
    def __init__(self, client: LLMClient, max_sentences: int = 8) -> None:
        self.client, self.max_sentences = client, max_sentences

    def compose(self, facts: list[Fact]) -> list[Sentence]:
        payload = json.dumps([{"id": f.id, "text": f.text} for f in facts], ensure_ascii=False)
        raw = self.client.complete(SYSTEM_PROMPT, payload)
        raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
        data = json.loads(raw)
        out = [Sentence(text=str(s["text"]), fact_ids=tuple(str(x) for x in s["fact_ids"]))
               for s in data["sentences"][: self.max_sentences]]
        if not out:
            raise ValueError("empty composition")
        return out
