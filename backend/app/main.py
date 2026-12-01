"""Dawai FastAPI application factory, lifespan verification, and ASGI middleware stack."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from . import models
from .api.routes import router
from .chat.triage.kb import load_kb
from .config import Settings, get_settings
from .database import get_session_factory, make_runtime_engine
from .engines.matcher import Matcher
from .errors import install_error_handlers
from .rag.bootstrap import build_retriever
from .security import (
    AccessLogMiddleware,
    BodySizeLimitMiddleware,
    InternalErrorMiddleware,
    RateLimitMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
    SlidingWindowRateLimiter,
)

log = logging.getLogger("Dawaii")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = getattr(app.state, "settings", None) or get_settings()
    custom_engine = None
    if getattr(app.state, "has_custom_settings", False):
        custom_engine = make_runtime_engine(settings.database_url)
        factory = sessionmaker(
            bind=custom_engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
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

    app.state.retriever = None
    try:
        kb = load_kb(settings.triage_dir, settings.otc_whitelist_path, settings.allow_unreviewed_rules)
        if settings.is_production and kb.has_unreviewed:
            raise RuntimeError("Unreviewed triage content must not load in production.")
        app.state.triage_kb = kb
        app.state.retriever = build_retriever(settings)
        yield
    finally:
        if app.state.retriever is not None:
            app.state.retriever.store.conn.close()
        if custom_engine is not None:
            custom_engine.dispose()


def create_app(
    settings: Settings | None = None,
    *,
    rate_limiter: SlidingWindowRateLimiter | None = None,
) -> FastAPI:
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

    install_error_handlers(app)
    app.include_router(router, prefix=resolved_settings.api_prefix)

    # Starlette applies add_middleware inside-out (last added is outermost).
    # Effective outermost-first order:
    #   SecurityHeaders -> RequestId -> AccessLog -> CORS -> BodySizeLimit -> RateLimit -> InternalError
    limiter = rate_limiter or SlidingWindowRateLimiter()
    app.state.rate_limiter = limiter

    app.add_middleware(InternalErrorMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        api_prefix=resolved_settings.api_prefix,
        default_limit=resolved_settings.rate_limit_per_minute,
        expensive_limit=resolved_settings.rate_limit_expensive_per_minute,
        trusted_proxy_ips=resolved_settings.trusted_proxy_set,
        limiter=limiter,
    )
    app.add_middleware(
        BodySizeLimitMiddleware,
        api_prefix=resolved_settings.api_prefix,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_list,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    app.add_middleware(AccessLogMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, is_production=resolved_settings.is_production)

    return app


app = create_app()
