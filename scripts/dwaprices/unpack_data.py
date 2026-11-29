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
DATA_DIR = REPO_ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"

ARCHIVES: list[tuple[Path, Path]] = [
    (PROCESSED_DIR / "dawai.db.gz", DATA_DIR / "dawai.db"),
    (PROCESSED_DIR / "rag_documents.jsonl.gz", PROCESSED_DIR / "rag_documents.jsonl"),
    (PROCESSED_DIR / "dwaprices.db.gz", PROCESSED_DIR / "dwaprices.db"),
]


def unpack(force: bool = False) -> None:
    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(f"Missing directory: {PROCESSED_DIR}")

    for src, dst in ARCHIVES:
        src_rel = src.relative_to(REPO_ROOT)
        dst_rel = dst.relative_to(REPO_ROOT)
        if not src.exists():
            print(f"[SKIP] {src_rel} not found.")
            continue
        if dst.exists() and not force:
            print(
                f"[OK]   {dst_rel} already exists "
                f"({dst.stat().st_size / 1024 / 1024:.2f} MB). Use --force to overwrite."
            )
            continue
        print(f"[UNPACK] {src_rel} -> {dst_rel} ...", end=" ", flush=True)
        with gzip.open(src, "rb") as f_in, dst.open("wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        print(f"done ({dst.stat().st_size / 1024 / 1024:.2f} MB)")

    unified_db = DATA_DIR / "dawai.db"
    if unified_db.exists():
        conn = sqlite3.connect(unified_db)
        try:
            total = conn.execute("SELECT COUNT(*) FROM drugs_normalized").fetchone()[0]
            core = conn.execute("SELECT COUNT(*) FROM drugs_normalized WHERE in_core = 1").fetchone()[0]
            flags = conn.execute("SELECT COUNT(*) FROM patient_safety_flags").fetchone()[0]
            inter = conn.execute("SELECT COUNT(*) FROM drug_interactions").fetchone()[0]
            fts = conn.execute("SELECT COUNT(*) FROM drugs_fts").fetchone()[0]
            meta = conn.execute("SELECT version, data_updated_at FROM dataset_meta WHERE id = 1").fetchone()
        finally:
            conn.close()
        print("\nUnified Dawai DB ready (Single Source of Truth)!")
        print(f"  SQLite DB        : {unified_db}")
        print(f"  Version / Date   : {meta[0] if meta else 'N/A'} ({meta[1] if meta else 'N/A'})")
        print(f"  Total products   : {total:,} ({core:,} core)")
        print(f"  Safety flags     : {flags:,} (NTI / Do-Not-Crush / Controlled / Pregnancy)")
        print(f"  Interactions     : {inter:,} curated major/contraindicated pairs")
        print(f"  FTS5 indexed     : {fts:,}")
        print(f"  RAG JSONL        : {PROCESSED_DIR / 'rag_documents.jsonl'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Unpack essential DwaPrices dataset files.")
    p.add_argument("--force", action="store_true", help="Overwrite already unpacked files.")
    unpack(force=p.parse_args().force)
