"""Hybrid retrieval, always SCOPED to the ingredients of the resolved drug.

Scoping is the main anti-hallucination control: a question about drug A can never retrieve text
about drug B. Lexical (BM25) + dense results are fused with Reciprocal Rank Fusion, then an
optional reranker can reorder. No scope -> no results. Weak evidence -> no results."""

from dataclasses import dataclass

from ..engines.text_norm import normalize
from .embedder import Embedder
from .store import SqliteStore

_STOP = {
    "ما", "ماهو", "هو", "هي", "في", "من", "علي", "عن", "ده", "دا", "دي", "ايه", "اي", "هل", "لو",
    "مع", "او", "و", "ان", "كان", "الدوا", "دوا", "the", "a", "an", "is", "of", "to", "for", "and",
    "or", "what", "does", "do", "can", "i", "it", "this", "that", "with",
}


@dataclass
class Hit:
    id: str
    ingredient_key: str
    section: str
    text: str
    source_name: str
    reviewed_by: str
    reviewed_at: str
    score: float
    dense: float | None


@dataclass
class RetrieverConfig:
    k: int = 4
    candidates: int = 12
    rrf_k: int = 60
    min_dense: float = 0.35   # tune per embedder with the golden set (tests/fixtures/rag)


class HybridRetriever:
    def __init__(self, store: SqliteStore, embedder: Embedder, config: RetrieverConfig | None = None,
                 reranker=None) -> None:
        self.store, self.embedder, self.cfg, self.reranker = store, embedder, config or RetrieverConfig(), reranker

    @staticmethod
    def _match_expr(query: str) -> str:
        toks = [t for t in normalize(query).split() if t not in _STOP and len(t) > 1]
        return " OR ".join(f'"{t}"' for t in dict.fromkeys(toks))

    def scope_available(self, ingredients: list[str]) -> list[str]:
        have = self.store.ingredients()
        return [i for i in ingredients if i in have]

    def section_chunks(self, ingredients: list[str], sections: list[str], limit: int = 6) -> list[Hit]:
        """Deterministic fetch (no search) for a known section such as 'uses'."""
        ing = self.scope_available(ingredients)
        if not ing:
            return []
        return [self._hit(r, 1.0, None) for r in self.store.by_scope(ing, sections, limit)]

    def retrieve(self, query: str, ingredients: list[str], sections: list[str] | None = None) -> list[Hit]:
        ing = self.scope_available(ingredients)
        if not ing:
            return []
        cfg = self.cfg
        lex = self.store.lexical(self._match_expr(query), ing, sections, cfg.candidates)
        dense = self.store.dense(self.embedder.embed([query])[0], ing, sections, cfg.candidates)
        dense_ok = [(r, s) for r, s in dense if s >= cfg.min_dense]

        scores: dict[str, float] = {}
        rows: dict[str, object] = {}
        dsim: dict[str, float] = {}
        for rank, r in enumerate(lex):
            scores[r["id"]] = scores.get(r["id"], 0.0) + 1.0 / (cfg.rrf_k + rank + 1)
            rows[r["id"]] = r
        for rank, (r, s) in enumerate(dense_ok):
            scores[r["id"]] = scores.get(r["id"], 0.0) + 1.0 / (cfg.rrf_k + rank + 1)
            rows[r["id"]], dsim[r["id"]] = r, s
        ranked = sorted(scores, key=lambda i: -scores[i])
        hits = [self._hit(rows[i], scores[i], dsim.get(i)) for i in ranked]
        if self.reranker is not None and hits:
            hits = self.reranker.rerank(query, hits)
        return hits[: cfg.k]

    @staticmethod
    def _hit(r, score: float, dense: float | None) -> Hit:
        return Hit(r["id"], r["ingredient_key"], r["section"], r["text"], r["source_name"],
                   r["reviewed_by"], r["reviewed_at"], score, dense)
