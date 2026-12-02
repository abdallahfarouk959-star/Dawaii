"""One-command Single-Source-of-Truth (SSOT) rebuild pipeline for Dawai.

Whenever you edit data/processed/manual_overrides.csv, update safety CSVs in data/raw/,
or refresh Scrapling 2026 data, run this single command:

  python scripts/dwaprices/rebuild_dawai_all.py

Steps executed atomically & deterministically:
  1. Enrich & normalize data/processed/dawai_core.csv + dawai_excluded.csv with:
     - Scrapling 2026 cache (D:\\scrapling\\scrape_2026_cache.db if present)
     - data/processed/manual_overrides.csv (your manual UPSERT / DELETE edits)
     -> Rewrites dawai_core.csv, dawai_excluded.csv, missing_data_remaining.csv, DATA_COMPLETENESS_REPORT.md
  2. Build data/dawai.db atomically via backend/scripts/normalize_db.py
     including all 5 clinical/safety CSVs in data/raw/
     (NTI, Do-Not-Crush, Egypt EDA Controlled, Pregnancy Risk, and Drug-Drug Interactions)
     plus drug_ingredients, drug_therapeutic_uses, and drugs_fts (FTS5).
  3. Package compressed data/processed/dawai.db.gz for fast 2-second team unpack
     (via scripts/dwaprices/unpack_data.py) and sync D:\\scrapling\\compination\\dawai.db.
  4. Regenerate data/processed/rag_documents.jsonl (+ .gz) and data/samples/rag_sample_50.jsonl
     from the updated data/dawai.db.
"""

from __future__ import annotations

import argparse
import gzip
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
RAW_DIR = REPO_ROOT / "data" / "raw"
DEFAULT_OUT_DB = REPO_ROOT / "data" / "dawai.db"
DEFAULT_COMPINATION_DB = Path(r"D:\scrapling\compination\dawai.db")
DEFAULT_SCRAPED_DB = Path(r"D:\scrapling\scrape_2026_cache.db")
DEFAULT_LIVE_PHARM_DB = Path(r"D:\scrapling\live_pharmacies_2026.db")
BACKEND_DIR = REPO_ROOT / "backend"
BACKEND_VENV_PY = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"


def regenerate_rag_jsonl(db_path: Path, out_jsonl: Path, write_gz: bool = True) -> int:
    """Export unified RAG JSONL directly from data/dawai.db with 2026 prices, R2 images, and safety flags."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        # Load safety flags indexed by ingredient key
        flags_by_key: dict[str, list[dict]] = {}
        for r in conn.execute("SELECT * FROM patient_safety_flags"):
            flags_by_key.setdefault(r["match_ingredient_key"], []).append(dict(r))

        count = 0
        with out_jsonl.open("w", encoding="utf-8") as fh:
            for r in conn.execute(
                "SELECT * FROM drugs_normalized "
                "WHERE id NOT IN (SELECT duplicate_drug_id FROM drug_duplicate_aliases) "
                "ORDER BY in_core DESC, id ASC"
            ):
                ings = json.loads(r["active_ingredients"] or "[]")
                tuses = json.loads(r["therapeutic_uses"] or "[]")
                raw_price = r["price_egp"]
                price_num = float(raw_price) if isinstance(raw_price, (int, float)) else None
                raw_old = r["old_price_egp"]
                old_num = float(raw_old) if isinstance(raw_old, (int, float)) else None
                raw_upd = r["price_updated_at"]
                upd_iso = raw_upd if (isinstance(raw_upd, str) and len(raw_upd) == 10 and raw_upd[:4].isdigit()) else None
                raw_bc = r["barcode"]
                bc_real = raw_bc if (isinstance(raw_bc, str) and raw_bc.isdigit()) else None
                raw_img = r["image_url"]
                img_real = raw_img if (isinstance(raw_img, str) and raw_img.startswith("https://")) else None
                raw_ak = r["active_ingredient_key"]
                ak_real = raw_ak if (isinstance(raw_ak, str) and raw_ak.isascii()) else None

                price_txt = f"{price_num} ج.م" if price_num is not None else str(raw_price or "غير متوفر")
                if old_num is not None:
                    price_txt += f" (السعر السابق: {old_num} ج.م)"
                if upd_iso:
                    price_txt += f" | آخر تحديث: {upd_iso}"

                parts = [
                    f"الدواء: {r['name_ar'] or r['name_en']} | Trade Name: {r['name_en']} (ID: {r['id']})",
                    f"المادة الفعالة: {r['active_ingredient_key'] or 'غير محددة'} | التركيز: {r['strength_display'] or 'غير محدد'}",
                    f"التصنيف: {r['category'] or 'غير محدد'} | الشكل الصيدلي: {r['dosage_form'] or 'غير محدد'} | الشركة: {r['manufacturer'] or 'غير محددة'}",
                    f"السعر الحالي: {price_txt}",
                ]
                if bc_real:
                    parts.append(f"الباركود: {bc_real}")
                if r["dispensing_status"]:
                    parts.append(f"حالة الصرف: {r['dispensing_status']}")
                if tuses:
                    parts.append(f"تصنيفات الاستعمال: {'، '.join(tuses)}")
                if r["overview_ar"]:
                    parts.append(f"نبذة عن الدواء: {r['overview_ar']}")
                if r["ingredients_ar"]:
                    parts.append(f"المكونات: {r['ingredients_ar']}")
                if r["usage_ar"]:
                    parts.append(f"دواعي الاستعمال ({r['usage_source'] or 'direct'}): {r['usage_ar']}")
                if r["dosage_ar"]:
                    parts.append(f"الجرعة وطريقة الاستخدام: {r['dosage_ar']}")
                if r["side_effects_ar"]:
                    parts.append(f"الأعراض الجانبية المحتملة: {r['side_effects_ar']}")
                if r["contraindications_ar"]:
                    parts.append(f"موانع الاستعمال: {r['contraindications_ar']}")
                if r["warnings_ar"]:
                    parts.append(f"التحذيرات والاحتياطات: {r['warnings_ar']}")
                if r["pharmacology_en"]:
                    parts.append(f"Pharmacology ({r['pharmacology_source'] or 'direct'}): {r['pharmacology_en']}")

                matched_flag_types: list[str] = []
                seen_ft: set[str] = set()
                for ing in ings:
                    for fl in flags_by_key.get(ing, ()):
                        if fl["flag_type"] not in seen_ft:
                            seen_ft.add(fl["flag_type"])
                            matched_flag_types.append(fl["flag_type"])

                doc = {
                    "id": f"drug_{r['id']}",
                    "text": "\n".join(parts),
                    "metadata": {
                        "drug_id": r["id"],
                        "product_id": r["product_id"],
                        "name_ar": r["name_ar"],
                        "name_en": r["name_en"],
                        "active_ingredient_key": ak_real,
                        "ingredients": ings,
                        "strength_display": r["strength_display"],
                        "dosage_form": r["dosage_form"],
                        "release_type": r["release_type"],
                        "route": r["route"],
                        "category": r["category"],
                        "manufacturer": r["manufacturer"],
                        "price_egp": price_num,
                        "old_price_egp": old_num,
                        "price_updated_at": upd_iso,
                        "price_stale": bool(r["price_stale"]),
                        "price_status_ar": r["price_status_ar"],
                        "barcode": bc_real,
                        "dispensing_status": r["dispensing_status"],
                        "safety_flag_types": matched_flag_types,
                        "in_core": bool(r["in_core"]),
                        "image_url": img_real,
                        "therapeutic_uses": tuses,
                        "usage_source": r["usage_source"],
                        "pharmacology_source": r["pharmacology_source"],
                    },
                }
                fh.write(json.dumps(doc, ensure_ascii=False) + "\n")
                count += 1

        if write_gz:
            gz_path = out_jsonl.with_suffix(".jsonl.gz")
            with out_jsonl.open("rb") as src, gzip.open(gz_path, "wb", compresslevel=6) as dst:
                shutil.copyfileobj(src, dst)

        sample_path = REPO_ROOT / "data" / "samples" / "rag_sample_50.jsonl"
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        with out_jsonl.open("r", encoding="utf-8") as src_txt, sample_path.open(
            "w", encoding="utf-8"
        ) as dst_sample:
            for idx, line in enumerate(src_txt):
                if idx >= 50:
                    break
                dst_sample.write(line)
        return count
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Rebuild unified Dawai CSVs, SQLite DB, compination copy, and RAG JSONL.")
    parser.add_argument("--scraped-db", type=Path, default=DEFAULT_SCRAPED_DB)
    parser.add_argument("--live-pharmacies-db", type=Path, default=DEFAULT_LIVE_PHARM_DB)
    parser.add_argument("--skip-enrich", action="store_true")
    parser.add_argument("--no-sync-compination", action="store_true")
    parser.add_argument("--skip-rag", action="store_true")
    parser.add_argument("--version", default=date.today().isoformat())
    parser.add_argument("--stale-before", default="2024-06-01")
    args = parser.parse_args()

    # 1. Enrich & unify CSVs + apply manual_overrides.csv
    if not args.skip_enrich:
        enrich_cmd = [
            sys.executable,
            str(REPO_ROOT / "scripts" / "dwaprices" / "enrich_and_unify_data.py"),
            "--processed-dir",
            str(PROCESSED_DIR),
            "--stale-before",
            args.stale_before,
        ]
        if args.scraped_db and args.scraped_db.is_file():
            enrich_cmd.extend(["--scraped-db", str(args.scraped_db)])
        if args.live_pharmacies_db and args.live_pharmacies_db.is_file():
            enrich_cmd.extend(["--live-pharmacies-db", str(args.live_pharmacies_db)])
        print("[1/5] Running enrich_and_unify_data.py ...", flush=True)
        res = subprocess.run(enrich_cmd, check=False)
        if res.returncode != 0:
            print(f"ERROR: enrich_and_unify_data.py failed with code {res.returncode}", file=sys.stderr)
            return res.returncode

    # 2. Build data/dawai.db atomically via backend/scripts/normalize_db.py
    py_exe = str(BACKEND_VENV_PY) if BACKEND_VENV_PY.is_file() else sys.executable
    norm_cmd = [
        py_exe,
        "-m",
        "scripts.normalize_db",
        "--input",
        str(PROCESSED_DIR),
        "--out",
        str(DEFAULT_OUT_DB),
        "--safety-dir",
        str(RAW_DIR),
        "--version",
        args.version,
        "--data-updated-at",
        args.version,
        "--source-name",
        "dwaprices + egyptian_drugs + egyptdwa/chefaa 2026 (unified)",
    ]
    print(
        "[2/5] Building unified data/dawai.db "
        "(Schema v3 + confirmed duplicate aliases + clinical/safety indexes + FTS5) ...",
        flush=True,
    )
    res2 = subprocess.run(norm_cmd, cwd=str(BACKEND_DIR), check=False)
    if res2.returncode != 0:
        print(f"ERROR: normalize_db.py failed with code {res2.returncode}", file=sys.stderr)
        return res2.returncode

    # 3. Package compressed data/processed/dawai.db.gz for instant team onboarding
    gz_db_out = PROCESSED_DIR / "dawai.db.gz"
    print(f"[3/5] Compressing data/dawai.db -> {gz_db_out.relative_to(REPO_ROOT)} ...", flush=True)
    with DEFAULT_OUT_DB.open("rb") as src_fh, gzip.open(gz_db_out, "wb", compresslevel=6) as dst_fh:
        shutil.copyfileobj(src_fh, dst_fh)
    print(
        f"      Packaged {gz_db_out.name} ({gz_db_out.stat().st_size / 1024 / 1024:.2f} MB).",
        flush=True,
    )

    # 4. Sync clean copy to D:\scrapling\compination\dawai.db
    if not args.no_sync_compination and DEFAULT_COMPINATION_DB.parent.is_dir():
        print(f"[4/5] Syncing unified DB -> {DEFAULT_COMPINATION_DB} ...", flush=True)
        shutil.copy2(DEFAULT_OUT_DB, DEFAULT_COMPINATION_DB)
    else:
        print("[4/5] Skipping compination sync.", flush=True)

    # 5. Regenerate rag_documents.jsonl (+ .gz)
    if not args.skip_rag:
        rag_out = PROCESSED_DIR / "rag_documents.jsonl"
        print(f"[5/5] Regenerating {rag_out.name} (+ .gz) from unified dawai.db ...", flush=True)
        cnt = regenerate_rag_jsonl(DEFAULT_OUT_DB, rag_out, write_gz=True)
        print(f"      Exported {cnt:,} unified RAG documents.", flush=True)
    else:
        print("[5/5] Skipping RAG export.", flush=True)

    print("\nALL DONE! Single Source of Truth is fully rebuilt and synced.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
