from fastapi import Request

from ..chat.triage.kb import TriageKB
from ..database import get_db
from ..engines.matcher import Matcher
from ..errors import AppError
from ..rag.retriever import HybridRetriever


def get_matcher(request: Request) -> Matcher:
    matcher = getattr(request.app.state, "matcher", None)
    if matcher is None:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Search index is not ready.")
    return matcher


def get_triage_kb(request: Request) -> TriageKB:
    kb = getattr(request.app.state, "triage_kb", None)
    if kb is None:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Triage knowledge base is not ready.")
    return kb


def get_retriever(request: Request) -> HybridRetriever | None:
    return getattr(request.app.state, "retriever", None)


__all__ = ["get_db", "get_matcher", "get_triage_kb", "get_retriever"]
