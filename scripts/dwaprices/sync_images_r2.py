"""
Dawai Medicine Image Pipeline -> WebP Optimization -> Cloudflare R2 -> CSV Relinking

Stages (all 100% resumable via SQLite state DB):
  1. download : Concurrently downloads source images from dawai_core.csv & dawai_excluded.csv,
                converts/resizes them to WebP (max 500x500, quality 80, EXIF stripped),
                and saves as <images-dir>/drugs/<product_id>.webp.
  2. upload   : Concurrently uploads downloaded WebP files to Cloudflare R2 (S3-compatible API)
                with immutable CDN Cache-Control headers.
  3. link     : Backs up CSVs, then replaces `image_url` completely with your new Cloudflare R2 URL
                (<R2_PUBLIC_BASE_URL>/drugs/<product_id>.webp) and adds `image_key` + `image_status`.
                Guarantees ZERO dwaprices.com URLs remain in `image_url`.

Required environment variables (or .env file) for `upload` and `link`:
  R2_ACCOUNT_ID          = your Cloudflare Account ID
  R2_ACCESS_KEY_ID       = your R2 API Token Access Key ID
  R2_SECRET_ACCESS_KEY   = your R2 API Token Secret Access Key
  R2_BUCKET_NAME         = your R2 bucket name (e.g. dawai-images)
  R2_PUBLIC_BASE_URL     = your public R2 domain (e.g. https://pub-xxxx.r2.dev or https://cdn.dawai.eg)

Examples:
  # Test downloading & converting 50 images locally (no R2 keys needed yet)
  python scripts/dwaprices/sync_images_r2.py --stage download --limit 50

  # Download & convert ALL ~23,000 images locally
  python scripts/dwaprices/sync_images_r2.py --stage download

  # Upload all downloaded WebP images to Cloudflare R2
  python scripts/dwaprices/sync_images_r2.py --stage upload

  # Replace image_url in dawai_core.csv & dawai_excluded.csv with your R2 URLs
  python scripts/dwaprices/sync_images_r2.py --stage link

  # Or run everything end-to-end
  python scripts/dwaprices/sync_images_r2.py --stage all
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import io
import os
import re
import shutil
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
CSV_FILES = ["dawai_core.csv", "dawai_excluded.csv"]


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


def init_state_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS image_tasks (
            product_id TEXT PRIMARY KEY,
            csv_file TEXT NOT NULL,
            source_url TEXT NOT NULL,
            r2_key TEXT NOT NULL,
            local_path TEXT NOT NULL,
            download_status TEXT NOT NULL DEFAULT 'pending',
            upload_status TEXT NOT NULL DEFAULT 'pending',
            bytes_original INTEGER DEFAULT 0,
            bytes_webp INTEGER DEFAULT 0,
            width INTEGER DEFAULT 0,
            height INTEGER DEFAULT 0,
            error_message TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_dl_status ON image_tasks(download_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ul_status ON image_tasks(upload_status)")
    conn.commit()
    return conn


def slugify_drug_name(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:80].strip("-")


def seed_tasks_from_csvs(conn: sqlite3.Connection, processed_dir: Path, images_dir: Path) -> int:
    """Reads product_id + name_en + source image_url from dawai_core.csv & dawai_excluded.csv."""
    existing = {r[0] for r in conn.execute("SELECT product_id FROM image_tasks").fetchall()}
    existing_keys = {r[0] for r in conn.execute("SELECT r2_key FROM image_tasks").fetchall()}
    raw_items: list[tuple[str, str, str, str]] = []

    for fn in CSV_FILES:
        p = processed_dir / fn
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                pid = (row.get("product_id") or "").strip()
                src_url = (row.get("image_url") or "").strip()
                if not pid or not src_url or pid in existing:
                    continue
                if not src_url.startswith("http"):
                    continue
                slug = slugify_drug_name(row.get("name_en") or "")
                raw_items.append((pid, fn, src_url, slug))
                existing.add(pid)

    slug_counts = Counter(item[3] for item in raw_items)
    to_insert: list[tuple[str, str, str, str, str]] = []
    for pid, fn, src_url, slug in raw_items:
        if not slug:
            r2_key = f"drugs/{pid}.webp"
        elif slug_counts[slug] == 1 and f"drugs/{slug}.webp" not in existing_keys:
            r2_key = f"drugs/{slug}.webp"
        else:
            r2_key = f"drugs/{slug}-{pid[:6]}.webp"
            if r2_key in existing_keys:
                r2_key = f"drugs/{slug}-{pid}.webp"
        existing_keys.add(r2_key)
        local_path = str(images_dir / "drugs" / f"{pid}.webp")
        to_insert.append((pid, fn, src_url, r2_key, local_path))

    if to_insert:
        conn.executemany(
            """
            INSERT OR IGNORE INTO image_tasks (product_id, csv_file, source_url, r2_key, local_path)
            VALUES (?, ?, ?, ?, ?)
            """,
            to_insert,
        )
        conn.commit()
    return len(to_insert)


def convert_bytes_to_webp(raw_bytes: bytes, max_dim: int = 500, quality: int = 80) -> tuple[bytes, int, int]:
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            img = img.convert("RGBA")
        else:
            img = img.convert("RGB")
        if max_dim > 0 and (img.width > max_dim or img.height > max_dim):
            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        out_buf = io.BytesIO()
        img.save(out_buf, format="WEBP", quality=quality, method=4)
        return out_buf.getvalue(), img.width, img.height


async def stage_download(
    conn: sqlite3.Connection,
    images_dir: Path,
    limit: int,
    concurrency: int,
    delay: float,
    max_dim: int,
    quality: int,
    retry_failed: bool,
) -> None:
    from curl_cffi.requests import AsyncSession

    (images_dir / "drugs").mkdir(parents=True, exist_ok=True)

    if retry_failed:
        statuses = ("pending", "failed")
    else:
        statuses = ("pending",)

    placeholders = ",".join("?" for _ in statuses)
    rows = conn.execute(
        f"SELECT product_id, source_url, local_path FROM image_tasks WHERE download_status IN ({placeholders}) ORDER BY product_id ASC",
        statuses,
    ).fetchall()

    if limit and limit > 0:
        rows = rows[:limit]

    total = len(rows)
    print(f"[DOWNLOAD] Pending images to download & convert to WebP: {total:,} (concurrency={concurrency})", flush=True)
    if total == 0:
        return

    queue: asyncio.Queue[tuple[str, str, str]] = asyncio.Queue()
    for item in rows:
        queue.put_nowait(item)

    batch: list[tuple[Any, ...]] = []
    lock = asyncio.Lock()
    stats = {"done": 0, "ok": 0, "not_found": 0, "failed": 0, "orig_bytes": 0, "webp_bytes": 0}
    t0 = time.monotonic()
    log_every = 25 if total <= 250 else 200

    def flush_sync() -> None:
        if not batch:
            return
        conn.executemany(
            """
            UPDATE image_tasks
            SET download_status = ?,
                bytes_original = ?,
                bytes_webp = ?,
                width = ?,
                height = ?,
                error_message = ?,
                updated_at = ?
            WHERE product_id = ?
            """,
            batch,
        )
        conn.commit()
        batch.clear()

    async with AsyncSession(impersonate="chrome", timeout=25) as session:
        async def worker() -> None:
            while True:
                try:
                    pid, url, local_path = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

                now_iso = datetime.now(timezone.utc).isoformat()
                status = "failed"
                b_orig = 0
                b_webp = 0
                w = 0
                h = 0
                err_msg = ""

                for attempt in range(3):
                    try:
                        resp = await session.get(url, headers={"Referer": "https://dwaprices.com/"})
                        if resp.status_code == 200 and resp.content:
                            b_orig = len(resp.content)
                            webp_bytes, w, h = await asyncio.to_thread(
                                convert_bytes_to_webp, resp.content, max_dim, quality
                            )
                            b_webp = len(webp_bytes)
                            Path(local_path).write_bytes(webp_bytes)
                            status = "ok"
                            err_msg = ""
                            break
                        elif resp.status_code == 404:
                            status = "not_found"
                            err_msg = "HTTP 404"
                            break
                        else:
                            err_msg = f"HTTP {resp.status_code}"
                    except Exception as exc:
                        err_msg = f"{type(exc).__name__}: {exc}"[:240]
                    await asyncio.sleep(0.5 * (attempt + 1))

                async with lock:
                    batch.append((status, b_orig, b_webp, w, h, err_msg, now_iso, pid))
                    stats["done"] += 1
                    stats[status] = stats.get(status, 0) + 1
                    stats["orig_bytes"] += b_orig
                    stats["webp_bytes"] += b_webp
                    if len(batch) >= 25:
                        flush_sync()
                    if stats["done"] % log_every == 0 or stats["done"] == total:
                        elapsed = max(time.monotonic() - t0, 0.001)
                        rate = stats["done"] / elapsed
                        eta = (total - stats["done"]) / rate if rate > 0 else 0
                        orig_mb = stats["orig_bytes"] / 1024 / 1024
                        webp_mb = stats["webp_bytes"] / 1024 / 1024
                        saved_pct = (1 - webp_mb / orig_mb) * 100 if orig_mb > 0 else 0
                        print(
                            f"[{stats['done']:,}/{total:,}] ok={stats['ok']:,} 404={stats['not_found']:,} "
                            f"fail={stats['failed']:,} | {orig_mb:.1f}MB -> {webp_mb:.1f}MB (-{saved_pct:.0f}%) "
                            f"| {rate:.1f} img/s | ETA {eta:.0f}s",
                            flush=True,
                        )

                queue.task_done()
                if delay > 0:
                    await asyncio.sleep(delay)

        workers = [asyncio.create_task(worker()) for _ in range(min(concurrency, total))]
        try:
            await asyncio.gather(*workers)
        except (KeyboardInterrupt, asyncio.CancelledError):
            print("\nInterrupted! Saving download state...", flush=True)
            for wk in workers:
                wk.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        finally:
            async with lock:
                flush_sync()


def get_r2_config(require_creds: bool = True) -> dict[str, str]:
    cfg = {
        "account_id": os.environ.get("R2_ACCOUNT_ID", "").strip(),
        "access_key": os.environ.get("R2_ACCESS_KEY_ID", "").strip(),
        "secret_key": os.environ.get("R2_SECRET_ACCESS_KEY", "").strip(),
        "bucket": os.environ.get("R2_BUCKET_NAME", "").strip(),
        "public_base": os.environ.get("R2_PUBLIC_BASE_URL", "").strip().rstrip("/"),
    }
    missing = []
    if require_creds:
        for k, env_name in [
            ("account_id", "R2_ACCOUNT_ID"),
            ("access_key", "R2_ACCESS_KEY_ID"),
            ("secret_key", "R2_SECRET_ACCESS_KEY"),
            ("bucket", "R2_BUCKET_NAME"),
        ]:
            if not cfg[k]:
                missing.append(env_name)
    if not cfg["public_base"]:
        missing.append("R2_PUBLIC_BASE_URL")
    if missing:
        raise RuntimeError(
            "Missing Cloudflare R2 environment variables: "
            + ", ".join(missing)
            + "\nSet them in PowerShell or in .env before running upload/link."
        )
    return cfg


def stage_upload(conn: sqlite3.Connection, limit: int, workers: int, retry_failed: bool) -> None:
    import boto3
    from botocore.config import Config

    cfg = get_r2_config(require_creds=True)
    endpoint_url = f"https://{cfg['account_id']}.r2.cloudflarestorage.com"

    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=cfg["access_key"],
        aws_secret_access_key=cfg["secret_key"],
        region_name="auto",
        config=Config(max_pool_connections=max(workers + 5, 25), retries={"max_attempts": 3}),
    )

    statuses = ("pending", "failed") if retry_failed else ("pending",)
    placeholders = ",".join("?" for _ in statuses)
    rows = conn.execute(
        f"""
        SELECT product_id, r2_key, local_path
        FROM image_tasks
        WHERE download_status = 'ok' AND upload_status IN ({placeholders})
        ORDER BY product_id ASC
        """,
        statuses,
    ).fetchall()

    if limit and limit > 0:
        rows = rows[:limit]

    total = len(rows)
    print(f"[UPLOAD] Uploading {total:,} WebP images to R2 bucket '{cfg['bucket']}' (workers={workers})...", flush=True)
    if total == 0:
        return

    t0 = time.monotonic()
    done = 0
    ok = 0
    fail = 0
    batch: list[tuple[str, str, str, str]] = []
    log_every = 50 if total <= 500 else 250

    def _upload_one(item: tuple[str, str, str]) -> tuple[str, str, str]:
        pid, r2_key, local_path = item
        p = Path(local_path)
        if not p.exists():
            return pid, "failed", "Local WebP file missing"
        try:
            with p.open("rb") as fh:
                s3.put_object(
                    Bucket=cfg["bucket"],
                    Key=r2_key,
                    Body=fh,
                    ContentType="image/webp",
                    CacheControl="public, max-age=31536000, immutable",
                )
            return pid, "ok", ""
        except Exception as exc:
            return pid, "failed", f"{type(exc).__name__}: {exc}"[:240]

    def _flush() -> None:
        if not batch:
            return
        conn.executemany(
            "UPDATE image_tasks SET upload_status = ?, error_message = ?, updated_at = ? WHERE product_id = ?",
            batch,
        )
        conn.commit()
        batch.clear()

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(_upload_one, r) for r in rows]
        try:
            for fut in as_completed(futures):
                pid, st, err = fut.result()
                now_iso = datetime.now(timezone.utc).isoformat()
                batch.append((st, err, now_iso, pid))
                done += 1
                if st == "ok":
                    ok += 1
                else:
                    fail += 1
                if len(batch) >= 50:
                    _flush()
                if done % log_every == 0 or done == total:
                    elapsed = max(time.monotonic() - t0, 0.001)
                    rate = done / elapsed
                    eta = (total - done) / rate if rate > 0 else 0
                    print(
                        f"[UPLOAD {done:,}/{total:,}] ok={ok:,} fail={fail:,} | {rate:.1f} img/s | ETA {eta:.0f}s",
                        flush=True,
                    )
        except KeyboardInterrupt:
            print("\nInterrupted! Saving upload progress...", flush=True)
        finally:
            _flush()


def stage_link(conn: sqlite3.Connection, processed_dir: Path, backup_dir: Path, only_uploaded: bool = True) -> None:
    cfg = get_r2_config(require_creds=False)
    base_url = cfg["public_base"]

    state_map: dict[str, tuple[str, str, str]] = {}
    for pid, r2_key, dl_st, ul_st in conn.execute(
        "SELECT product_id, r2_key, download_status, upload_status FROM image_tasks"
    ).fetchall():
        state_map[pid] = (r2_key, dl_st, ul_st)

    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    for fn in CSV_FILES:
        csv_path = processed_dir / fn
        if not csv_path.exists():
            continue

        backup_path = backup_dir / f"{csv_path.stem}_{ts}.csv"
        shutil.copy2(csv_path, backup_path)

        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            orig_cols = list(reader.fieldnames or [])
            rows = list(reader)

        new_cols = list(orig_cols)
        for extra in ("image_key", "image_status"):
            if extra not in new_cols:
                idx = new_cols.index("image_url") + 1 if "image_url" in new_cols else len(new_cols)
                new_cols.insert(idx, extra)

        linked_ok = 0
        missing_cnt = 0
        leftover_source_urls = 0

        for row in rows:
            pid = (row.get("product_id") or "").strip()
            info = state_map.get(pid)
            if info:
                r2_key, dl_st, ul_st = info
                ready = (ul_st == "ok") if only_uploaded else (dl_st == "ok")
                if ready:
                    row["image_url"] = f"{base_url}/{r2_key}"
                    row["image_key"] = r2_key
                    row["image_status"] = "ok"
                    linked_ok += 1
                else:
                    row["image_url"] = ""
                    row["image_key"] = ""
                    row["image_status"] = ul_st if ul_st != "pending" else dl_st
                    missing_cnt += 1
            else:
                row["image_url"] = ""
                row["image_key"] = ""
                row["image_status"] = "missing"
                missing_cnt += 1

            if "dwaprices.com" in (row.get("image_url") or "").lower():
                leftover_source_urls += 1

        with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=new_cols)
            writer.writeheader()
            writer.writerows(rows)

        print(
            f"[LINK] {fn}: {linked_ok:,} linked to {base_url}/drugs/<id>.webp | "
            f"{missing_cnt:,} empty/missing | leftover dwaprices URLs={leftover_source_urls} "
            f"| backup -> {backup_path}",
            flush=True,
        )


def print_status(conn: sqlite3.Connection) -> None:
    dl = dict(conn.execute("SELECT download_status, COUNT(*) FROM image_tasks GROUP BY download_status").fetchall())
    ul = dict(conn.execute("SELECT upload_status, COUNT(*) FROM image_tasks GROUP BY upload_status").fetchall())
    orig_b, webp_b = conn.execute(
        "SELECT COALESCE(SUM(bytes_original),0), COALESCE(SUM(bytes_webp),0) FROM image_tasks WHERE download_status='ok'"
    ).fetchone()
    print(f"Download stats: {dl}")
    print(f"Upload stats  : {ul}")
    if orig_b > 0:
        print(
            f"Size reduction: {orig_b/1024/1024:.2f} MB -> {webp_b/1024/1024:.2f} MB "
            f"(-{(1 - webp_b/orig_b)*100:.1f}%)"
        )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Download, convert to WebP, upload to Cloudflare R2, and relink CSVs.")
    p.add_argument("--stage", choices=["download", "upload", "link", "all", "status"], required=True)
    p.add_argument("--processed-dir", type=str, default=str(PROCESSED_DIR))
    p.add_argument("--work-dir", type=str, default=str(DEFAULT_WORK_DIR))
    p.add_argument("--limit", type=int, default=0, help="Limit number of images for testing (0 = all).")
    p.add_argument("--concurrency", type=int, default=16, help="Download concurrency (default: 16).")
    p.add_argument("--upload-workers", type=int, default=20, help="R2 upload threads (default: 20).")
    p.add_argument("--delay", type=float, default=0.05, help="Per-worker download delay in seconds.")
    p.add_argument("--max-dim", type=int, default=500, help="Max width/height in pixels for WebP (default: 500).")
    p.add_argument("--quality", type=int, default=80, help="WebP quality 1-100 (default: 80).")
    p.add_argument("--retry-failed", action="store_true", help="Retry previously failed downloads/uploads.")
    p.add_argument("--env-file", type=str, default=str(REPO_ROOT / ".env"))
    return p.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv_file(Path(args.env_file))

    processed_dir = Path(args.processed_dir)
    work_dir = Path(args.work_dir)
    images_dir = work_dir / "images_webp"
    state_db = work_dir / "image_sync_state.db"
    backup_dir = work_dir / "csv_backups"

    conn = init_state_db(state_db)
    added = seed_tasks_from_csvs(conn, processed_dir, images_dir)
    if added:
        print(f"Indexed {added:,} product image tasks from CSVs into {state_db}", flush=True)

    if args.stage == "status":
        print_status(conn)
        conn.close()
        return

    if args.stage in ("download", "all"):
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(
            stage_download(
                conn,
                images_dir=images_dir,
                limit=args.limit,
                concurrency=args.concurrency,
                delay=args.delay,
                max_dim=args.max_dim,
                quality=args.quality,
                retry_failed=args.retry_failed,
            )
        )

    if args.stage in ("upload", "all"):
        stage_upload(conn, limit=args.limit, workers=args.upload_workers, retry_failed=args.retry_failed)

    if args.stage in ("link", "all"):
        stage_link(conn, processed_dir=processed_dir, backup_dir=backup_dir, only_uploaded=True)

    print_status(conn)
    conn.close()


if __name__ == "__main__":
    main()
