"""Download, deduplicate placeholders, convert to WebP, upload to Cloudflare R2, and link missing images.

Targets ONLY products in dawai_core.csv & dawai_excluded.csv that:
  - currently have NO Cloudflare R2 `image_url`, AND
  - have a candidate `scraped_image_url` (from egyptdwa.com or chefaa.com).

Guarantees:
  - Existing 23,015 Cloudflare R2 URLs are NEVER overwritten or touched.
  - Repeated placeholder images (same SHA-256 appearing >= placeholder-threshold times)
    are automatically detected and excluded so generic icons are NEVER uploaded to R2.
  - Converts all verified real photos to WebP (500x500 max, quality 80, EXIF stripped)
    and uploads them to the exact same Cloudflare R2 bucket configured in .env.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import io
import os
import re
import sqlite3
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
DEFAULT_WORK_DIR = Path(r"D:\scrapling\r2_images_work") if Path(r"D:\scrapling").exists() else (REPO_ROOT / ".r2_images_work")
CSV_FILES = ("dawai_core.csv", "dawai_excluded.csv")


def load_dotenv_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def slugify_drug_name(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:80].strip("-")


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS missing_image_tasks (
            product_id TEXT PRIMARY KEY,
            csv_file TEXT NOT NULL,
            source_url TEXT NOT NULL,
            r2_key TEXT NOT NULL,
            local_path TEXT NOT NULL,
            download_status TEXT NOT NULL DEFAULT 'pending',
            upload_status TEXT NOT NULL DEFAULT 'pending',
            img_sha256 TEXT DEFAULT '',
            bytes_original INTEGER DEFAULT 0,
            bytes_webp INTEGER DEFAULT 0,
            width INTEGER DEFAULT 0,
            height INTEGER DEFAULT 0,
            error_message TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mi_dl ON missing_image_tasks(download_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mi_ul ON missing_image_tasks(upload_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mi_sha ON missing_image_tasks(img_sha256)")
    conn.commit()
    return conn


def seed_tasks(conn: sqlite3.Connection, processed_dir: Path, images_dir: Path) -> int:
    existing = {r[0] for r in conn.execute("SELECT product_id FROM missing_image_tasks")}
    used_keys = {r[0] for r in conn.execute("SELECT r2_key FROM missing_image_tasks")}
    # Also avoid colliding with already-uploaded keys in image_sync_state.db
    orig_state = images_dir.parent / "image_sync_state.db"
    if orig_state.is_file():
        oc = sqlite3.connect(str(orig_state))
        try:
            used_keys.update(r[0] for r in oc.execute("SELECT r2_key FROM image_tasks"))
        except sqlite3.Error:
            pass
        finally:
            oc.close()

    to_insert: list[tuple[str, str, str, str, str]] = []
    for fn in CSV_FILES:
        p = processed_dir / fn
        if not p.is_file():
            continue
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                pid = (row.get("product_id") or "").strip()
                cur_img = (row.get("image_url") or "").strip()
                cand = (row.get("scraped_image_url") or "").strip()
                if not pid or pid in existing:
                    continue
                if ".r2.dev/" in cur_img.lower():
                    continue
                if not cand.startswith("http"):
                    continue
                slug = slugify_drug_name(row.get("name_en") or "")
                r2_key = f"drugs/{slug}.webp" if slug and f"drugs/{slug}.webp" not in used_keys else f"drugs/{slug or 'drug'}-{pid[:6]}.webp"
                if r2_key in used_keys:
                    r2_key = f"drugs/{pid}.webp"
                used_keys.add(r2_key)
                local_path = str(images_dir / "drugs_new" / f"{pid}.webp")
                to_insert.append((pid, fn, cand, r2_key, local_path))
                existing.add(pid)

    if to_insert:
        conn.executemany(
            "INSERT OR IGNORE INTO missing_image_tasks (product_id, csv_file, source_url, r2_key, local_path) VALUES (?, ?, ?, ?, ?)",
            to_insert,
        )
        conn.commit()
    return len(to_insert)


def convert_to_webp(raw_bytes: bytes, max_dim: int = 500, quality: int = 80) -> tuple[bytes, int, int, str]:
    sha = hashlib.sha256(raw_bytes).hexdigest()
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.width < 60 or img.height < 60:
            raise ValueError(f"Image too small ({img.width}x{img.height})")
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            img = img.convert("RGBA")
        else:
            img = img.convert("RGB")
        if max_dim > 0 and (img.width > max_dim or img.height > max_dim):
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="WEBP", quality=quality, method=4)
        return buf.getvalue(), img.width, img.height, sha


def stage_download_threaded(conn: sqlite3.Connection, images_dir: Path, *, limit: int, concurrency: int) -> None:
    import threading
    from curl_cffi.requests import Session

    (images_dir / "drugs_new").mkdir(parents=True, exist_ok=True)
    rows = conn.execute(
        "SELECT product_id, source_url, local_path FROM missing_image_tasks WHERE download_status = 'pending' ORDER BY product_id"
    ).fetchall()
    if limit > 0:
        rows = rows[:limit]
    total = len(rows)
    print(f"[IMG-DL] Downloading {total:,} candidate missing images (threads={concurrency})...", flush=True)
    if total == 0:
        return

    tls = threading.local()

    def _get_session() -> Session:
        s = getattr(tls, "session", None)
        if s is None:
            s = Session(impersonate="chrome", timeout=15)
            tls.session = s
        return s

    def _dl_one(item: tuple[str, str, str]) -> tuple[Any, ...]:
        pid, url, local_path = item
        now_iso = datetime.now(timezone.utc).isoformat()
        status = "failed"
        sha = ""
        b_orig = b_webp = w = h = 0
        err = ""
        referer = "https://egyptdwa.com/" if "egyptdwa.com" in url else "https://chefaa.com/"
        sess = _get_session()

        for attempt in range(2):
            try:
                resp = sess.get(url, headers={"Referer": referer}, timeout=15)
                if resp.status_code == 200 and resp.content and len(resp.content) > 500:
                    b_orig = len(resp.content)
                    webp_b, w, h, sha = convert_to_webp(resp.content)
                    b_webp = len(webp_b)
                    Path(local_path).write_bytes(webp_b)
                    status = "ok"
                    err = ""
                    break
                elif resp.status_code in (404, 410):
                    status = "not_found"
                    err = f"HTTP {resp.status_code}"
                    break
                else:
                    err = f"HTTP {resp.status_code}"
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"[:200]
            time.sleep(0.3 * (attempt + 1))

        return (status, sha, b_orig, b_webp, w, h, err, now_iso, pid)

    batch: list[tuple[Any, ...]] = []
    stats = Counter()
    t0 = time.monotonic()

    def flush_sync() -> None:
        if not batch:
            return
        conn.executemany(
            """
            UPDATE missing_image_tasks
            SET download_status=?, img_sha256=?, bytes_original=?, bytes_webp=?, width=?, height=?, error_message=?, updated_at=?
            WHERE product_id=?
            """,
            batch,
        )
        conn.commit()
        batch.clear()

    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        futures = [ex.submit(_dl_one, r) for r in rows]
        try:
            for fut in as_completed(futures):
                res = fut.result()
                batch.append(res)
                stats["done"] += 1
                stats[res[0]] += 1
                if len(batch) >= 25:
                    flush_sync()
                if stats["done"] % 150 == 0 or stats["done"] == total:
                    elapsed = max(time.monotonic() - t0, 0.001)
                    rate = stats["done"] / elapsed
                    eta = (total - stats["done"]) / rate if rate > 0 else 0
                    print(
                        f"[IMG-DL {stats['done']:,}/{total:,}] ok={stats['ok']:,} 404={stats['not_found']:,} "
                        f"fail={stats['failed']:,} | {rate:.1f} img/s | ETA {eta:.0f}s",
                        flush=True,
                    )
        finally:
            flush_sync()


def filter_placeholders(conn: sqlite3.Connection, threshold: int = 8) -> int:
    """Mark any downloaded image whose SHA-256 repeats >= threshold times as placeholder."""
    dups = conn.execute(
        "SELECT img_sha256, COUNT(*) as c FROM missing_image_tasks WHERE download_status='ok' AND img_sha256 != '' GROUP BY img_sha256 HAVING c >= ?",
        (threshold,),
    ).fetchall()
    marked = 0
    for sha, cnt in dups:
        conn.execute(
            "UPDATE missing_image_tasks SET download_status='placeholder', error_message=? WHERE img_sha256=? AND download_status='ok'",
            (f"Repeated placeholder hash ({cnt}x)", sha),
        )
        marked += cnt
    conn.commit()
    print(f"[DEDUP] Marked {marked:,} repeated placeholder images ({len(dups)} distinct hashes >= {threshold}x)", flush=True)
    return marked


def stage_upload_and_link(conn: sqlite3.Connection, processed_dir: Path, *, workers: int, upload: bool) -> None:
    base_url = os.environ.get("R2_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if upload:
        import boto3
        from botocore.config import Config

        acc = os.environ.get("R2_ACCOUNT_ID", "").strip()
        ak = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
        sk = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
        bucket = os.environ.get("R2_BUCKET_NAME", "").strip()
        if not all((acc, ak, sk, bucket, base_url)):
            raise RuntimeError("Missing Cloudflare R2 credentials in .env")

        s3 = boto3.client(
            "s3",
            endpoint_url=f"https://{acc}.r2.cloudflarestorage.com",
            aws_access_key_id=ak,
            aws_secret_access_key=sk,
            region_name="auto",
            config=Config(max_pool_connections=max(workers + 5, 25), retries={"max_attempts": 3}),
        )
        rows = conn.execute(
            "SELECT product_id, r2_key, local_path FROM missing_image_tasks WHERE download_status='ok' AND upload_status='pending' ORDER BY product_id"
        ).fetchall()
        total = len(rows)
        print(f"[IMG-R2] Uploading {total:,} verified WebP images to bucket '{bucket}'...", flush=True)
        batch: list[tuple[str, str, str, str]] = []
        done = ok = fail = 0
        t0 = time.monotonic()

        def _up(item: tuple[str, str, str]) -> tuple[str, str, str]:
            pid, key, lp = item
            p = Path(lp)
            if not p.is_file():
                return pid, "failed", "missing local file"
            try:
                with p.open("rb") as fh:
                    s3.put_object(
                        Bucket=bucket,
                        Key=key,
                        Body=fh,
                        ContentType="image/webp",
                        CacheControl="public, max-age=31536000, immutable",
                    )
                return pid, "ok", ""
            except Exception as exc:
                return pid, "failed", f"{type(exc).__name__}: {exc}"[:200]

        with ThreadPoolExecutor(max_workers=workers) as ex:
            for fut in as_completed([ex.submit(_up, r) for r in rows]):
                pid, st, err = fut.result()
                batch.append((st, err, datetime.now(timezone.utc).isoformat(), pid))
                done += 1
                ok += st == "ok"
                fail += st != "ok"
                if len(batch) >= 50:
                    conn.executemany("UPDATE missing_image_tasks SET upload_status=?, error_message=?, updated_at=? WHERE product_id=?", batch)
                    conn.commit()
                    batch.clear()
                if done % 200 == 0 or done == total:
                    print(f"[IMG-R2 {done:,}/{total:,}] ok={ok:,} fail={fail:,} | {done/max(time.monotonic()-t0,0.01):.1f}/s", flush=True)
            if batch:
                conn.executemany("UPDATE missing_image_tasks SET upload_status=?, error_message=?, updated_at=? WHERE product_id=?", batch)
                conn.commit()

    if not base_url:
        print("[LINK] Skipping CSV link because R2_PUBLIC_BASE_URL is not set.")
        return

    uploaded_map = {
        pid: r2_key
        for pid, r2_key in conn.execute("SELECT product_id, r2_key FROM missing_image_tasks WHERE upload_status='ok'")
    }
    if not uploaded_map:
        print("[LINK] No newly uploaded images to link.")
        return

    for fn in CSV_FILES:
        p = processed_dir / fn
        if not p.is_file():
            continue
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            cols = list(reader.fieldnames or [])
            rows_csv = list(reader)
        linked = 0
        for row in rows_csv:
            pid = (row.get("product_id") or "").strip()
            if ".r2.dev/" in (row.get("image_url") or "").lower():
                continue
            key = uploaded_map.get(pid)
            if key:
                row["image_url"] = f"{base_url}/{key}"
                if "image_key" in cols:
                    row["image_key"] = key
                if "image_status" in cols:
                    row["image_status"] = "ok"
                linked += 1
        with p.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows_csv)
        print(f"[LINK] {fn}: linked +{linked:,} new Cloudflare R2 images", flush=True)


def main() -> int:
    p = argparse.ArgumentParser(description="Download, dedup placeholders, upload to Cloudflare R2, and link missing images.")
    p.add_argument("--stage", choices=["download", "upload", "all", "status"], required=True)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=20)
    p.add_argument("--upload-workers", type=int, default=20)
    p.add_argument("--placeholder-threshold", type=int, default=8)
    args = p.parse_args()

    load_dotenv_file(REPO_ROOT / ".env")
    conn = init_db(DEFAULT_WORK_DIR / "missing_images_state.db")
    added = seed_tasks(conn, PROCESSED_DIR, DEFAULT_WORK_DIR / "images_webp")
    if added:
        print(f"[SEED] Indexed {added:,} missing-image tasks", flush=True)

    if args.stage == "status":
        print("Download:", dict(conn.execute("SELECT download_status, COUNT(*) FROM missing_image_tasks GROUP BY download_status").fetchall()))
        print("Upload:  ", dict(conn.execute("SELECT upload_status, COUNT(*) FROM missing_image_tasks GROUP BY upload_status").fetchall()))
        conn.close()
        return 0

    if args.stage in ("download", "all"):
        stage_download_threaded(conn, DEFAULT_WORK_DIR / "images_webp", limit=args.limit, concurrency=args.concurrency)
        filter_placeholders(conn, threshold=args.placeholder_threshold)

    if args.stage in ("upload", "all"):
        stage_upload_and_link(conn, PROCESSED_DIR, workers=args.upload_workers, upload=True)

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
