"""Build the optional retriever only when its persisted index is compatible."""

import logging
from pathlib import Path

from ..config import Settings
from .embedder import make_embedder
from .retriever import HybridRetriever, RetrieverConfig
from .store import SqliteStore

log = logging.getLogger("Dawaii")


def build_retriever(settings: Settings) -> HybridRetriever | None:
    path = Path(settings.rag_db_path)
    if not settings.rag_enabled or not path.is_file():
        return None

    embedder = make_embedder(settings.rag_embedder)
    store = SqliteStore(path)
    try:
        if (
            store.meta("embedder") != embedder.name
            or store.meta("dim") != str(embedder.dim)
        ):
            log.warning("RAG disabled: index and configured embedder do not match; rebuild the index.")
            store.conn.close()
            return None
        if settings.is_production and store.meta("has_unreviewed") == "1":
            raise RuntimeError("The RAG index contains unreviewed cards; not allowed in production.")
        return HybridRetriever(
            store,
            embedder,
            RetrieverConfig(k=settings.rag_top_k, min_dense=settings.rag_min_dense),
        )
    except Exception:
        store.conn.close()
        raise
