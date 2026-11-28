"""Format B (dwaprices.db) detector and refusal handler.

Always opens dwaprices.db read-only and never modifies source files.
"""

import sqlite3
from pathlib import Path
from typing import NoReturn
from urllib.parse import quote


def list_sqlite_tables_readonly(db_path: Path) -> list[str]:
    """Open a SQLite file strictly read-only and return its sorted table names."""
    encoded = quote(db_path.resolve().as_posix(), safe="/:")
    uri = f"file:{encoded}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        return [str(r[0]) for r in rows]
    finally:
        conn.close()


def refuse_dwaprices_db(input_dir: Path) -> NoReturn:
    """Detect Format B (dwaprices.db / dwaprices.db.gz) and refuse with an explicit message."""
    from .base import ImporterError

    db_path = input_dir / "dwaprices.db"
    gz_path = input_dir / "dwaprices.db.gz"

    base_msg = (
        "dwaprices.db detected. Its schema has no equivalence_key/release_type/strength_key. "
        "A field mapping must be approved by شكشك before import."
    )

    if db_path.is_file():
        try:
            tables = list_sqlite_tables_readonly(db_path)
            table_info = ", ".join(tables) if tables else "(none)"
        except sqlite3.Error:
            table_info = "(unreadable SQLite file)"
        raise ImporterError(f"{base_msg} Tables found: {table_info}")

    if gz_path.is_file():
        raise ImporterError(
            f"{base_msg} Found compressed archive: dwaprices.db.gz (not unpacked)."
        )

    raise ImporterError(base_msg)
