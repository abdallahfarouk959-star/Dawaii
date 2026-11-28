from fastapi import Request

from ..chat.triage.kb import TriageKB
from ..engines.matcher import Matcher
from ..errors import AppError
from ..rag.retriever import HybridRetriever


def get_matcher(request: Request) -> Matcher:
    matcher = getattr(request.app.state, "matcher", None)
    if matcher is None:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Search is not ready yet.")
    return matcher


def get_kb(request: Request) -> TriageKB:
    return getattr(request.app.state, "triage_kb", None) or TriageKB()


def get_retriever(request: Request) -> HybridRetriever | None:
    return getattr(request.app.state, "retriever", None)
