import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .chat.triage.kb import load_kb
from .config import get_settings
from .database import Base, SessionLocal, engine
from .engines.matcher import Matcher
from .errors import error_response, install_error_handlers
from .rag.embedder import make_embedder
from .rag.retriever import HybridRetriever, RetrieverConfig
from .rag.store import SqliteStore

log = logging.getLogger("Dawaii")


def build_retriever(settings) -> HybridRetriever | None:
    path = Path(settings.rag_db_path)
    if not settings.rag_enabled or not path.exists():
        return None
    embedder = make_embedder(settings.rag_embedder)
    store = SqliteStore(path)
    if store.meta("embedder") != embedder.name:
        log.warning("rag disabled: index built with %s but configured %s (rebuild the index)",
                    store.meta("embedder"), embedder.name)
        return None
    if settings.is_production and store.meta("has_unreviewed") == "1":
        raise RuntimeError("The RAG index contains unreviewed cards; not allowed in production.")
    return HybridRetriever(store, embedder, RetrieverConfig(min_dense=settings.rag_min_dense))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.is_production:
        Base.metadata.create_all(engine)  # production: use migrations (docs/DECISIONS.md)
    with SessionLocal() as db:
        app.state.matcher = Matcher.from_session(db)
    kb = load_kb(settings.triage_dir, settings.otc_whitelist_path, settings.allow_unreviewed_rules)
    if settings.is_production and kb.has_unreviewed:
        raise RuntimeError("Unreviewed triage content must not load in production.")
    for w in kb.warnings:
        log.warning("triage kb: %s", w)
    app.state.triage_kb = kb
    app.state.retriever = build_retriever(settings)
    log.info("ready: %d drugs, %d symptoms", len(app.state.matcher), len(kb.symptoms))
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Dawai API", version="0.3.0", lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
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
