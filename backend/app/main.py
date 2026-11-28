import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .config import Settings, get_settings
from .database import Base, SessionLocal, engine
from .engines.matcher import Matcher
from .errors import error_response, install_error_handlers

log = logging.getLogger("Dawaii")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.is_production:
        Base.metadata.create_all(engine)  # production: use migrations (docs/DECISIONS.md)
    with SessionLocal() as db:
        app.state.matcher = Matcher.from_session(db)
    log.info("ready: %d drugs", len(app.state.matcher))
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    docs_url = None if settings.is_production else "/docs"
    openapi_url = None if settings.is_production else "/openapi.json"
    settings.validate_for_production(docs_enabled=bool(docs_url or openapi_url))
    app = FastAPI(
        title="Dawai API",
        version="0.3.0",
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=openapi_url,
        debug=False,
    )
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    hits: dict[str, deque] = defaultdict(deque)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        path = request.url.path
        if not path.endswith("/health"):
            # In-memory limiter: fine for one instance. Use the gateway/Redis in production.
            ip = request.client.host if request.client else "unknown"
            window = hits[ip]
            now = time.monotonic()
            while window and now - window[0] > 60:
                window.popleft()
            if len(window) >= settings.rate_limit_per_minute:
                return error_response(429, "RATE_LIMITED", "Too many requests. Please slow down.")
            window.append(now)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(router, prefix=settings.api_prefix)
    return app


app = create_app()
