from fastapi import Request

from ..database import get_db
from ..engines.matcher import Matcher
from ..errors import AppError

__all__ = ["get_db", "get_matcher"]


def get_matcher(request: Request) -> Matcher:
    matcher = getattr(request.app.state, "matcher", None)
    if matcher is None:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Search is not ready yet.")
    return matcher
