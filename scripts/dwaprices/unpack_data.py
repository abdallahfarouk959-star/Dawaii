"""
فك ضغط ملفات بيانات الأدوية المصرية الأساسية في data/processed/
يعمل بـ Python القياسية فقط (لا يحتاج تثبيت أي مكتبات).

الاستخدام:
    python scripts/dwaprices/unpack_data.py
    python scripts/dwaprices/unpack_data.py --force
"""

from __future__ import annotations

import argparse
import gzip
import shutil
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

ARCHIVES = [
    ("dwaprices.db.gz", "dwaprices.db"),
    ("rag_documents.jsonl.gz", "rag_documents.jsonl"),
]


def unpack(force: bool = False) -> None:
    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(f"Missing directory: {PROCESSED_DIR}")

    for src_name, dst_name in ARCHIVES:
        src = PROCESSED_DIR / src_name
        dst = PROCESSED_DIR / dst_name
        if not src.exists():
            print(f"[SKIP] {src_name} not found.")
            continue
        if dst.exists() and not force:
            print(f"[OK]   {dst_name} already exists ({dst.stat().st_size / 1024 / 1024:.2f} MB). Use --force to overwrite.")
            continue
        print(f"[UNPACK] {src_name} -> {dst_name} ...", end=" ", flush=True)
        with gzip.open(src, "rb") as f_in, dst.open("wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        print(f"done ({dst.stat().st_size / 1024 / 1024:.2f} MB)")

    db_path = PROCESSED_DIR / "dwaprices.db"
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        meds = conn.execute("SELECT COUNT(*) FROM medicines WHERE status = 'ok'").fetchone()[0]
        uses = conn.execute("SELECT COUNT(*) FROM therapeutic_uses").fetchone()[0]
        ings = conn.execute("SELECT COUNT(*) FROM active_ingredients").fetchone()[0]
        fts = conn.execute("SELECT COUNT(*) FROM medicines_fts").fetchone()[0]
        conn.close()
        print("\nDataset ready!")
        print(f"  SQLite DB         : {db_path}")
        print(f"  Valid medicines   : {meds:,}")
        print(f"  Active ingredients: {ings:,}")
        print(f"  ause.php uses     : {uses:,}")
        print(f"  FTS5 indexed docs : {fts:,}")
        print(f"  RAG JSONL         : {PROCESSED_DIR / 'rag_documents.jsonl'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Unpack essential DwaPrices dataset files.")
    p.add_argument("--force", action="store_true", help="Overwrite already unpacked files.")
    unpack(force=p.parse_args().force)
