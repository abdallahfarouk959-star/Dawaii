"""Check the reviewed index and an optional draft preview without changing either.

These are scoped self-retrieval and integrity checks, not clinical validation or
an independent semantic-quality benchmark. A preview index must never be used
as the reviewed runtime index.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.rag.bootstrap import build_retriever
from app.rag.cards import load_cards
from app.rag.embedder import HashingEmbedder
from app.rag.retriever import HybridRetriever
from app.rag.store import SqliteStore

ROOT = Path(__file__).resolve().parents[2]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_index(path: Path, expected_keys: set[str], purpose: str) -> dict:
    before = digest(path)
    embedder = HashingEmbedder()
    # Use the existing query methods through an explicitly read-only connection.
    # Constructing the normal disk store would attempt CREATE TABLE statements.
    store = SqliteStore(":memory:")
    store.conn.close()
    store.conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    store.conn.row_factory = sqlite3.Row
    store.conn.execute("PRAGMA query_only=ON")
    try:
        keys = store.ingredients()
        assert keys == expected_keys, {
            "missing": sorted(expected_keys - keys), "extra": sorted(keys - expected_keys),
        }
        assert store.meta("embedder") == embedder.name
        assert store.meta("dim") == str(embedder.dim)
        assert store.meta("index_purpose") == purpose
        assert store.meta("has_unreviewed") == ("1" if purpose == "DRAFT_PREVIEW" else "0")
        assert store.conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        count = store.count()
        assert store.conn.execute("SELECT COUNT(*) FROM chunks_fts").fetchone()[0] == count
        assert store.conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE vector IS NULL OR length(vector) != ?",
            (embedder.dim * 4,)).fetchone()[0] == 0
        if purpose == "REVIEWED_CONTENT":
            assert store.conn.execute(
                "SELECT COUNT(*) FROM chunks WHERE reviewed_by IS NULL OR trim(reviewed_by) IN ('','UNREVIEWED') "
                "OR reviewed_at IS NULL OR trim(reviewed_at)=''",
            ).fetchone()[0] == 0
        retriever = HybridRetriever(store, embedder)
        checked = []
        for key in sorted(keys):
            row = store.conn.execute(
                "SELECT * FROM chunks WHERE ingredient_key=? ORDER BY rowid LIMIT 1", (key,)).fetchone()
            assert row is not None
            query, section = row["text"], row["section"]
            lexical = store.lexical(retriever._match_expr(query), [key], [section], 4)
            dense = store.dense(embedder.embed([query])[0], [key], [section], 4)
            hybrid = retriever.retrieve(query, [key], [section])
            deterministic = retriever.section_chunks([key], [section])
            assert lexical and dense and hybrid and deterministic, key
            for item in lexical:
                assert item["ingredient_key"] == key and item["section"] == section
            for item, _score in dense:
                assert item["ingredient_key"] == key and item["section"] == section
            assert all(hit.ingredient_key == key and hit.section == section for hit in hybrid + deterministic)
            checked.append(key)
        assert retriever.retrieve("استخدام", []) == []
        assert retriever.retrieve("استخدام", ["__unknown_ingredient__"]) == []
    finally:
        store.conn.close()
    assert digest(path) == before, f"Index changed during validation: {path}"
    return {"path": str(path.relative_to(ROOT)), "sha256": before, "chunks": count,
            "ingredient_keys": len(keys), "index_purpose": purpose,
            "self_retrieval_ingredients_passed": checked, "all_four_channels_passed": True,
            "no_scope_and_unknown_scope_empty": True, "integrity_check": "ok"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed", type=Path, default=ROOT / "backend/rag.db")
    parser.add_argument("--preview", type=Path)
    parser.add_argument("--out", type=Path,
                        default=ROOT / "data/safety/final_card_index_validation_20261201.json")
    args = parser.parse_args()
    if args.preview and args.reviewed.resolve() == args.preview.resolve():
        parser.error("Reviewed and preview paths must be distinct")
    index_paths = {args.reviewed.resolve()}
    if args.preview:
        index_paths.add(args.preview.resolve())
    if args.out.resolve() in index_paths:
        parser.error("--out must not overwrite an index")
    reviewed = load_cards(ROOT / "data/knowledge_cards")
    all_cards = load_cards(ROOT / "data/knowledge_cards", allow_unreviewed=True)
    assert not reviewed.errors and not all_cards.errors
    reviewed_keys = {chunk.ingredient_key for chunk in reviewed.chunks}
    all_keys = {chunk.ingredient_key for chunk in all_cards.chunks}
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "reviewed": inspect_index(args.reviewed.resolve(), reviewed_keys, "REVIEWED_CONTENT"),
        "draft_ingredient_keys": sorted(all_keys - reviewed_keys),
        "reviewed_loader_skipped_drafts": reviewed.skipped_unreviewed,
        "validation_limit": (
            "Self-retrieval and isolation smoke only; not clinical review or semantic-quality evaluation."
        ),
    }
    production_settings = Settings(
        _env_file=None, env="production", llm_enabled=False, llm_api_key=None,
        rag_db_path=str(args.reviewed.resolve()), rag_embedder="hash", allow_unreviewed_rules=False)
    retriever = build_retriever(production_settings)
    assert retriever is not None, "Reviewed index is unavailable in production"
    retriever.store.conn.close()
    report["reviewed_available_in_production"] = True
    if args.preview:
        assert all_keys - reviewed_keys, "No separate draft expansion to validate"
        report["draft_preview"] = inspect_index(args.preview.resolve(), all_keys, "DRAFT_PREVIEW")
        preview_settings = production_settings.model_copy(update={
            "env": "development", "rag_db_path": str(args.preview.resolve()),
        })
        assert build_retriever(preview_settings) is None
        try:
            build_retriever(preview_settings.model_copy(update={"env": "production", "allow_unreviewed_rules": True}))
        except RuntimeError:
            report["preview_rejected_in_production"] = True
        else:
            raise AssertionError("Draft index was not rejected in production")
        report["preview_disabled_without_explicit_development_opt_in"] = True
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    actual = json.loads(args.out.read_text(encoding="utf-8"))
    print(json.dumps({"reviewed_ingredients": actual["reviewed"]["ingredient_keys"],
                      "reviewed_chunks": actual["reviewed"]["chunks"],
                      "draft_ingredients": len(actual["draft_ingredient_keys"]),
                      "reviewed_available_in_production": actual["reviewed_available_in_production"],
                      **({"preview_ingredients": actual["draft_preview"]["ingredient_keys"],
                          "preview_chunks": actual["draft_preview"]["chunks"],
                          "production_rejects_drafts": actual["preview_rejected_in_production"]}
                         if args.preview else {})}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
