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
    if not settings.rag_enabled:
        log.info("RAG disabled by DAWAI_RAG_ENABLED=false.")
        return None
    if not path.is_file():
        log.error("RAG disabled: index file is missing at %s.", path)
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
        review_marker = store.meta("has_unreviewed")
        if review_marker not in {"0", "1"}:
            log.warning("RAG disabled: index review metadata is missing or invalid; rebuild the index.")
            store.conn.close()
            return None
        # Persisted flags alone cannot promote unsigned chunks to reviewed content.
        unsigned = store.conn.execute(
            "SELECT 1 FROM chunks WHERE reviewed_by IS NULL OR trim(reviewed_by) = '' "
            "OR upper(trim(reviewed_by)) = 'UNREVIEWED' "
            "OR reviewed_at IS NULL OR trim(reviewed_at) = '' LIMIT 1"
        ).fetchone() is not None
        unreviewed = review_marker == "1" or unsigned
        if settings.is_production and unreviewed:
            raise RuntimeError("The RAG index contains unreviewed cards; not allowed in production.")
        if unreviewed and not settings.allow_unreviewed_rules:
            log.warning("RAG disabled: draft preview index requires explicit development opt-in.")
            store.conn.close()
            return None
        retriever = HybridRetriever(
            store,
            embedder,
            RetrieverConfig(k=settings.rag_top_k, min_dense=settings.rag_min_dense),
        )
        log.info("RAG ready: %d reviewed chunks at %s using %s.", store.count(), path, embedder.name)
        return retriever
    except Exception:
        store.conn.close()
        raise
