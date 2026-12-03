"""Build the RAG index from reviewed knowledge cards.

  python -m scripts.build_index --cards ../data/knowledge_cards --out rag.db --embedder hash

Exit code 1 if any card is invalid (dose-like text, forbidden/unknown headings, missing source...),
so CI fails instead of silently indexing less. Unreviewed cards are skipped unless
--allow-unreviewed (development only; the index is then marked and refused in production)."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

from app.rag.cards import load_cards
from app.rag.embedder import make_embedder
from app.rag.store import SqliteStore


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", type=Path, default=Path("../data/knowledge_cards"))
    ap.add_argument("--out", type=Path, default=Path("rag.db"))
    ap.add_argument("--embedder", default="hash", help='"hash" (dev) or a model name, e.g. BAAI/bge-m3')
    ap.add_argument("--allow-unreviewed", action="store_true")
    args = ap.parse_args()

    loaded = load_cards(args.cards, allow_unreviewed=args.allow_unreviewed)
    for e in loaded.errors:
        print("ERROR:", e)
    for n in loaded.skipped_unreviewed:
        print("skipped (not reviewed):", n)

    if loaded.errors:
        return 1  # Never replace a working index with a partial or invalid build.
    if not loaded.chunks:
        print("ERROR: no approved content (or explicit draft preview); index not replaced")
        return 1
    ids = [chunk.id for chunk in loaded.chunks]
    if len(ids) != len(set(ids)):
        print("ERROR: duplicate chunk identifiers; index not replaced")
        return 1
    embedder = make_embedder(args.embedder)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{args.out.name}.tmp-", dir=args.out.parent)
    os.close(descriptor)
    path = Path(temporary)
    store = None
    try:
        store = SqliteStore(path)
        store.reset(embedder.name, embedder.dim)
        if loaded.chunks:
            store.add(loaded.chunks, embedder.embed([c.search_text for c in loaded.chunks]))
        unreviewed = any(c.reviewed_by == "UNREVIEWED" for c in loaded.chunks)
        store.conn.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", [
            ("has_unreviewed", "1" if unreviewed else "0"),
            ("index_purpose", "DRAFT_PREVIEW" if unreviewed else "REVIEWED_CONTENT"),
        ])
        store.conn.commit()
        if store.conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Index integrity check failed")
        count, ingredients = store.count(), len(store.ingredients())
        store.conn.close()
        store = None
        os.replace(path, args.out)
    finally:
        if store is not None:
            store.conn.close()
        path.unlink(missing_ok=True)
    print(f"indexed {count} chunks for {ingredients} ingredients with {embedder.name} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
