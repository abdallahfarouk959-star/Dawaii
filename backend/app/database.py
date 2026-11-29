"""Database engines and session lifecycle.

Runtime connections are strictly read-only:
- SQLite: URI mode=ro plus PRAGMA query_only=ON on every connection.
- PostgreSQL: pool_pre_ping=True plus default_transaction_read_only=on.

Write engines (make_write_engine) are used ONLY by offline builder scripts and tests.
"""

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, unquote

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import REPO_ROOT, get_settings


class Base(DeclarativeBase):
    pass


def _is_memory_sqlite(url: str) -> bool:
    return url in ("sqlite://", "sqlite:///:memory:") or ":memory:" in url


def to_readonly_sqlite_url(url: str) -> str:
    """Convert a file-backed SQLite URL to a read-only URI (`sqlite:///file:<abs>?mode=ro&uri=true`)."""
    if _is_memory_sqlite(url):
        return url
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        raise ValueError("SQLite database URL must start with 'sqlite:///'.")
    remainder = url[len(prefix) :]
    if remainder.startswith("file:"):
        raw_path = remainder[len("file:") :].split("?", 1)[0]
        raw_path = unquote(raw_path)
    else:
        raw_path = remainder.split("?", 1)[0]
    path = Path(raw_path)
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    else:
        path = path.resolve()
    encoded = quote(path.as_posix(), safe="/:")
    return f"sqlite:///file:{encoded}?mode=ro&uri=true"


def _enable_sqlite_query_only(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA query_only=ON")
        cursor.execute("PRAGMA cache_size=-16000")
        cursor.execute("PRAGMA temp_store=MEMORY")
    finally:
        cursor.close()


def make_runtime_engine(url: str) -> Engine:
    """Create a strictly read-only SQLAlchemy Engine for the API runtime."""
    if url.startswith("sqlite"):
        if _is_memory_sqlite(url):
            engine = create_engine(
                url,
                pool_pre_ping=True,
                connect_args={"check_same_thread": False},
            )
        else:
            ro_url = to_readonly_sqlite_url(url)
            engine = create_engine(
                ro_url,
                pool_pre_ping=True,
                connect_args={"check_same_thread": False, "uri": True},
            )
        event.listen(engine, "connect", _enable_sqlite_query_only)
        return engine

    if url.startswith(("postgresql", "postgres")):
        return create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"options": "-c default_transaction_read_only=on"},
        )

    raise ValueError("Unsupported database URL scheme.")


def make_write_engine(url: str) -> Engine:
    """Create a read-write SQLAlchemy Engine. Used ONLY by builder scripts and tests."""
    if url.startswith("sqlite"):
        return create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"check_same_thread": False},
        )
    if url.startswith(("postgresql", "postgres")):
        return create_engine(url, pool_pre_ping=True)
    raise ValueError("Unsupported database URL scheme.")


@lru_cache
def get_engine() -> Engine:
    """Lazily create and cache the runtime read-only engine."""
    return make_runtime_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Lazily create and cache the runtime read-only session factory."""
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def reset_db_caches() -> None:
    """Dispose cached runtime engine and clear engine/session caches (for tests)."""
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_session_factory.cache_clear()
    get_engine.cache_clear()


def get_db() -> Iterator[Session]:
    """FastAPI dependency that yields a read-only DB session and always closes it."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
