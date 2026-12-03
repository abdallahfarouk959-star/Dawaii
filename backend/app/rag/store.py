"""SQLite hybrid store (FTS5 for lexical + float32 vectors for dense). Fine for thousands of
chunks (knowledge cards). For a larger corpus swap in a pgvector implementation behind the
same methods."""

import sqlite3
from pathlib import Path

import numpy as np

from .cards import Chunk

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS chunks (
  rowid INTEGER PRIMARY KEY, id TEXT UNIQUE, ingredient_key TEXT, section TEXT, text TEXT,
  source_name TEXT, reviewed_by TEXT, reviewed_at TEXT, vector BLOB);
CREATE INDEX IF NOT EXISTS chunks_ing ON chunks(ingredient_key);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  search_text, tokenize='unicode61 remove_diacritics 2');
"""


def _in_clause(values: list[str] | None, col: str) -> tuple[str, list[str]]:
    if not values:
        return "", []
    return f" AND {col} IN ({','.join('?' * len(values))})", list(values)


class SqliteStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)

    def reset(self, embedder_name: str, dim: int) -> None:
        self.conn.executescript("DELETE FROM chunks; DELETE FROM chunks_fts; DELETE FROM meta;")
        self.conn.executemany("INSERT INTO meta VALUES (?, ?)",
                              [("embedder", embedder_name), ("dim", str(dim))])
        self.conn.commit()

    def meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        for ch, vec in zip(chunks, vectors, strict=True):
            cur = self.conn.execute(
                "INSERT INTO chunks (id, ingredient_key, section, text, source_name, reviewed_by,"
                " reviewed_at, vector) VALUES (?,?,?,?,?,?,?,?)",
                (ch.id, ch.ingredient_key, ch.section, ch.text, ch.source_name, ch.reviewed_by,
                 ch.reviewed_at, np.asarray(vec, dtype=np.float32).tobytes()))
            self.conn.execute("INSERT INTO chunks_fts(rowid, search_text) VALUES (?, ?)",
                              (cur.lastrowid, ch.search_text))
        self.conn.commit()

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def ingredients(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT DISTINCT ingredient_key FROM chunks")}

    def by_scope(self, ingredients: list[str], sections: list[str] | None, limit: int) -> list[sqlite3.Row]:
        sec_sql, sec_args = _in_clause(sections, "section")
        ing_sql, ing_args = _in_clause(ingredients, "ingredient_key")
        sql = f"SELECT * FROM chunks WHERE 1=1{ing_sql}{sec_sql} ORDER BY ingredient_key, section, rowid LIMIT ?"
        return self.conn.execute(sql, [*ing_args, *sec_args, limit]).fetchall()

    def lexical(self, match: str, ingredients: list[str], sections: list[str] | None,
                limit: int) -> list[sqlite3.Row]:
        if not match:
            return []
        sec_sql, sec_args = _in_clause(sections, "c.section")
        ing_sql, ing_args = _in_clause(ingredients, "c.ingredient_key")
        sql = ("SELECT c.* FROM chunks_fts f JOIN chunks c ON c.rowid = f.rowid "
               f"WHERE chunks_fts MATCH ?{ing_sql}{sec_sql} ORDER BY bm25(chunks_fts) LIMIT ?")
        return self.conn.execute(sql, [match, *ing_args, *sec_args, limit]).fetchall()

    def dense(self, query_vec: np.ndarray, ingredients: list[str], sections: list[str] | None,
              limit: int) -> list[tuple[sqlite3.Row, float]]:
        rows = self.by_scope(ingredients, sections, 100000)
        if not rows:
            return []
        mat = np.vstack([np.frombuffer(r["vector"], dtype=np.float32) for r in rows])
        sims = mat @ np.asarray(query_vec, dtype=np.float32)
        order = np.argsort(-sims)[:limit]
        return [(rows[i], float(sims[i])) for i in order]
