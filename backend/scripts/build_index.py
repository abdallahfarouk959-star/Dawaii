"""Build the RAG index from reviewed knowledge cards.

  python -m scripts.build_index --cards ../data/knowledge_cards --out rag.db --embedder hash

Exit code 1 if any card is invalid (dose-like text, forbidden/unknown headings, missing source...),
so CI fails instead of silently indexing less. Unreviewed cards are skipped unless
--allow-unreviewed (development only; the index is then marked and refused in production)."""

import argparse
import sys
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

    embedder = make_embedder(args.embedder)
    store = SqliteStore(args.out)
    store.reset(embedder.name, embedder.dim)
    if loaded.chunks:
        store.add(loaded.chunks, embedder.embed([c.search_text for c in loaded.chunks]))
    unreviewed = args.allow_unreviewed and any(c.reviewed_by == "UNREVIEWED" for c in loaded.chunks)
    store.conn.execute("INSERT OR REPLACE INTO meta VALUES ('has_unreviewed', ?)", ("1" if unreviewed else "0",))
    store.conn.commit()
    print(f"indexed {store.count()} chunks for {len(store.ingredients())} ingredients "
          f"with {embedder.name} -> {args.out}")
    return 1 if loaded.errors else 0


if __name__ == "__main__":
    sys.exit(main())
