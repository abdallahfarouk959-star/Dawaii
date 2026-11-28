import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from . import models
from .api.routes import router
from .config import Settings, get_settings
from .database import get_session_factory, make_runtime_engine
from .engines.matcher import Matcher
from .errors import error_response, install_error_handlers

log = logging.getLogger("Dawaii")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = getattr(app.state, "settings", None) or get_settings()
    custom_engine = None
    if getattr(app.state, "has_custom_settings", False):
        custom_engine = make_runtime_engine(settings.database_url)
        factory = sessionmaker(bind=custom_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    else:
        factory = get_session_factory()

    expected_schema_version = getattr(models, "SCHEMA_VERSION", None)
    db_reachable = False
    schema_version: int | None = None
    matcher: Matcher | None = None

    try:
        with factory() as db:
            db.execute(text("SELECT 1"))
            db_reachable = True
            meta = db.get(models.DatasetMeta, 1)
            if meta is not None:
                schema_version = getattr(meta, "schema_version", None)
            if expected_schema_version is None or schema_version == expected_schema_version:
                matcher = Matcher.from_session(db)
    except (SQLAlchemyError, OSError):
        db_reachable = False

    schema_ok = expected_schema_version is None or schema_version == expected_schema_version
    docs_enabled = bool(app.docs_url or app.redoc_url or app.openapi_url)

    try:
        settings.validate_for_production(
            docs_enabled=docs_enabled,
            db_reachable=db_reachable,
            schema_version=schema_version,
            expected_schema_version=expected_schema_version,
        )
    except Exception:
        if custom_engine is not None:
            custom_engine.dispose()
        raise

    if not db_reachable or not schema_ok or matcher is None:
        app.state.db_ready = False
        app.state.matcher = None
        if not db_reachable:
            log.error("Database is missing or unreachable in read-only mode; starting degraded.")
        else:
            log.error(
                "Database schema_version mismatch (found=%s, expected=%s); starting degraded.",
                schema_version,
                expected_schema_version,
            )
    else:
        app.state.db_ready = True
        app.state.matcher = matcher
        log.info("ready: %d drugs", len(app.state.matcher))

    try:
        yield
    finally:
        if custom_engine is not None:
            custom_engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    has_custom_settings = settings is not None
    resolved_settings = settings or get_settings()
    docs_url = None if resolved_settings.is_production else "/docs"
    openapi_url = None if resolved_settings.is_production else "/openapi.json"
    resolved_settings.validate_for_production(docs_enabled=bool(docs_url or openapi_url))
    app = FastAPI(
        title="Dawai API",
        version="0.3.0",
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=openapi_url,
        debug=False,
    )
    app.state.settings = resolved_settings
    app.state.has_custom_settings = has_custom_settings
    settings = resolved_settings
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
