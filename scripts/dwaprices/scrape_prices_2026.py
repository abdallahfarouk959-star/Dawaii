"""Scrapling 2026 Egyptian Medicine Price, Barcode, Usage & Missing-Image Scraper.

Multi-source, 100% resumable (SQLite WAL) pipeline powered by Scrapling + curl_cffi:
  Source 1: egyptdwa.com/m/{med_id}
    - Same numeric ID namespace as dwaprices.com (always cross-verified by name/barcode!)
    - Extracts JSON-LD Drug metadata, ISO data-price-date (2026), old price, GTIN barcode,
      per-ingredient strengths, Arabic usage summary, and product image URL.
  Source 2: chefaa.com/eg-ar/store_sitemap.xml
    - Matches sitemap slugs locally against products STILL missing 2026 price or R2 image,
      then fetches ONLY matched product pages (JSON-LD Product: 2026 EGP price + WebP image).

Usage:
  # Quick probe of 25 items on egyptdwa.com to verify speed & 2026 price hit-rate
  python scripts/dwaprices/scrape_prices_2026.py --source egyptdwa --limit 25

  # Full egyptdwa.com run (prioritizes MEDICINE pre-2026 first, 100% resumable)
  python scripts/dwaprices/scrape_prices_2026.py --source egyptdwa --concurrency 24

  # Supplement remaining gaps & missing images from chefaa.com
  python scripts/dwaprices/scrape_prices_2026.py --source chefaa --concurrency 16

  # Print cache stats
  python scripts/dwaprices/scrape_prices_2026.py --source status
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import html
import json
import re
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin

from scrapling.parser import Selector

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
DEFAULT_CACHE_DB = Path(r"D:\scrapling\scrape_2026_cache.db") if Path(r"D:\scrapling").exists() else (REPO_ROOT / ".scrape_2026_cache.db")

MED_ID_RE = re.compile(r"med\.php\?id=(\d+)")
PRICE_RE = re.compile(r"(\d+(?:[.,]\d+)?)")
OLD_PRICE_RE = re.compile(r"كان\s*(\d+(?:[.,]\d+)?)")
DDMMYYYY_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
AR_LETTERS = str.maketrans("أإآىةؤئ٠١٢٣٤٥٦٧٨٩", "ااايهوي0123456789")

PLACEHOLDER_IMG_HINTS = ("default", "noimage", "no-image", "placeholder", "logo", "icon", "medefault", "avatar")


def clean_ws(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def norm_text(s: str | None) -> str:
    t = clean_ws(s).lower().translate(AR_LETTERS)
    t = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", t)
    t = re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def to_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).replace(",", "").strip()
    m = PRICE_RE.search(s)
    if not m:
        return None
    try:
        v = float(m.group(1))
        return v if v > 0 else None
    except ValueError:
        return None


def parse_ddmmyyyy(text: str | None) -> str:
    if not text:
        return ""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m2 = DDMMYYYY_RE.search(text)
    if m2:
        return f"{m2.group(3)}-{m2.group(2)}-{m2.group(1)}"
    return ""


def _is_seo_boilerplate(text: str) -> bool:
    t = clean_ws(text)
    if not t:
        return True
    if t.startswith("سعر ") or "حسب آخر تحديث" in t or "السعر الجديد" in t:
        return True
    if "في مصر" in t and "جنيه" in t and len(t) < 220:
        return True
    return False


def is_real_image_url(url: str | None) -> bool:
    u = clean_ws(url)
    if not u.startswith("http"):
        return False
    low = u.lower()
    if any(h in low for h in PLACEHOLDER_IMG_HINTS):
        return False
    if low.endswith(".svg"):
        return False
    return True


def init_cache_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS egyptdwa_drugs (
            med_id INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            http_status INTEGER DEFAULT 0,
            name_ar TEXT DEFAULT '',
            name_en TEXT DEFAULT '',
            scientific_name TEXT DEFAULT '',
            active_ingredient_full TEXT DEFAULT '',
            dosage_form_ar TEXT DEFAULT '',
            category_ar TEXT DEFAULT '',
            manufacturer TEXT DEFAULT '',
            barcode TEXT DEFAULT '',
            price_egp REAL,
            old_price_egp REAL,
            price_updated_at TEXT DEFAULT '',
            data_updated_at TEXT DEFAULT '',
            usage_ar TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            error_message TEXT DEFAULT '',
            scraped_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_eg_status ON egyptdwa_drugs(status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_eg_date ON egyptdwa_drugs(price_updated_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_eg_bc ON egyptdwa_drugs(barcode)")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chefaa_matches (
            product_id TEXT PRIMARY KEY,
            chefaa_url TEXT NOT NULL,
            lastmod TEXT DEFAULT '',
            match_score REAL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            http_status INTEGER DEFAULT 0,
            name TEXT DEFAULT '',
            price_egp REAL,
            price_updated_at TEXT DEFAULT '',
            availability TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            error_message TEXT DEFAULT '',
            scraped_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ch_status ON chefaa_matches(status)")
    conn.commit()
    return conn


def parse_egyptdwa_html(med_id: int, raw_html: str) -> dict[str, Any]:
    page = Selector(raw_html)
    res: dict[str, Any] = {
        "med_id": med_id,
        "name_ar": "",
        "name_en": "",
        "scientific_name": "",
        "active_ingredient_full": "",
        "dosage_form_ar": "",
        "category_ar": "",
        "manufacturer": "",
        "barcode": "",
        "price_egp": None,
        "old_price_egp": None,
        "price_updated_at": "",
        "data_updated_at": "",
        "usage_ar": "",
        "image_url": "",
    }

    # 1. JSON-LD MedicalWebPage / Drug
    for script in page.css('script[type="application/ld+json"]'):
        txt = script.text or ""
        if not txt.strip():
            continue
        try:
            obj = json.loads(txt)
        except Exception:
            continue
        if isinstance(obj, dict) and obj.get("@type") == "MedicalWebPage":
            ent = obj.get("mainEntity") or {}
            if isinstance(ent, dict):
                res["name_ar"] = clean_ws(ent.get("name"))
                res["name_en"] = clean_ws(ent.get("alternateName"))
                res["active_ingredient_full"] = clean_ws(ent.get("activeIngredient"))
                res["dosage_form_ar"] = clean_ws(ent.get("dosageForm"))
                mfr = ent.get("manufacturer")
                if isinstance(mfr, dict):
                    res["manufacturer"] = clean_ws(mfr.get("name"))
                res["barcode"] = re.sub(r"\D+", "", str(ent.get("gtin") or ""))
                img = clean_ws(ent.get("image"))
                if is_real_image_url(img):
                    res["image_url"] = img
            desc = clean_ws(obj.get("description"))
            if desc and len(desc) >= 25 and not _is_seo_boilerplate(desc):
                res["usage_ar"] = desc

    # 2. Price & ISO data-price-date
    price_el = page.css("span.fs-2.fw-bold")
    if price_el:
        res["price_egp"] = to_float(price_el[0].text)

    date_el = page.css("[data-price-date]")
    if date_el:
        d_attr = date_el[0].attrib.get("data-price-date", "")
        res["price_updated_at"] = parse_ddmmyyyy(d_attr)
        date_txt = clean_ws(date_el[0].get_all_text())
        m_old = OLD_PRICE_RE.search(date_txt)
        if m_old:
            res["old_price_egp"] = to_float(m_old.group(1))

    # 3. Details table (table.table-ios)
    for tr in page.css("table.table-ios tr"):
        th = clean_ws(tr.css("th")[0].get_all_text()) if tr.css("th") else ""
        td = clean_ws(tr.css("td")[0].get_all_text()) if tr.css("td") else ""
        if not th or not td:
            continue
        if "الاسم الإنجليزي" in th and not res["name_en"]:
            res["name_en"] = td
        elif "الاسم العربي" in th and not res["name_ar"]:
            res["name_ar"] = td
        elif "الاسم العلمي" in th:
            res["scientific_name"] = td
        elif "الباركود" in th and not res["barcode"]:
            res["barcode"] = re.sub(r"\D+", "", td)
        elif "التصنيف" in th and not res["category_ar"]:
            res["category_ar"] = td
        elif "الشركة" in th and not res["manufacturer"]:
            res["manufacturer"] = td
        elif "السعر الحالي" in th and res["price_egp"] is None:
            res["price_egp"] = to_float(td)
        elif "السعر السابق" in th and res["old_price_egp"] is None:
            res["old_price_egp"] = to_float(td)
        elif "آخر تحقق من السعر" in th and not res["price_updated_at"]:
            res["price_updated_at"] = parse_ddmmyyyy(td)
        elif "آخر تحديث لبيانات الدواء" in th:
            res["data_updated_at"] = parse_ddmmyyyy(td)

    # 4. Fallback image from #img img
    if not res["image_url"]:
        img_el = page.css("#img img")
        if img_el:
            src = clean_ws(img_el[0].attrib.get("src"))
            if src:
                full = urljoin("https://egyptdwa.com/", src)
                if is_real_image_url(full):
                    res["image_url"] = full

    # 5. Better Arabic usage from FAQ #q1 ("ما استخدامات ...") if present
    q1 = page.css("#q1 .accordion-body")
    if q1:
        q1_txt = clean_ws(q1[0].get_all_text())
        if len(q1_txt) >= 25 and not _is_seo_boilerplate(q1_txt):
            res["usage_ar"] = q1_txt

    return res


def load_catalog_targets(processed_dir: Path, stale_before: str = "2026-01-01") -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for fn in ("dawai_core.csv", "dawai_excluded.csv"):
        p = processed_dir / fn
        if not p.is_file():
            continue
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                m = MED_ID_RE.search(clean_ws(r.get("source_url")))
                mid = int(m.group(1)) if m else (int(r["eg_source_id"]) if clean_ws(r.get("eg_source_id")).isdigit() else None)
                pdate = clean_ws(r.get("price_updated_at"))
                is_old = (not pdate) or (pdate < stale_before)
                miss_img = ".r2.dev/" not in clean_ws(r.get("image_url")).lower()
                miss_bc = not clean_ws(r.get("barcode"))
                miss_usage = not clean_ws(r.get("usage_ar"))
                rows.append({
                    "product_id": clean_ws(r.get("product_id")),
                    "med_id": mid,
                    "product_type": clean_ws(r.get("product_type")),
                    "name_en": clean_ws(r.get("name_en")),
                    "name_ar": clean_ws(r.get("name_ar")),
                    "price_egp": to_float(r.get("price_egp")),
                    "price_updated_at": pdate,
                    "is_old_price": is_old,
                    "miss_img": miss_img,
                    "miss_bc": miss_bc,
                    "miss_usage": miss_usage,
                })
    return rows


async def run_egyptdwa(
    conn: sqlite3.Connection,
    processed_dir: Path,
    *,
    mode: str,
    limit: int,
    concurrency: int,
    delay: float,
    retry_failed: bool,
    max_id: int = 0,
) -> None:
    from curl_cffi.requests import AsyncSession

    catalog = load_catalog_targets(processed_dir)
    if retry_failed:
        done_ids = {r[0] for r in conn.execute("SELECT med_id FROM egyptdwa_drugs WHERE status IN ('ok', 'not_found')")}
    else:
        done_ids = {r[0] for r in conn.execute("SELECT med_id FROM egyptdwa_drugs")}

    # Prioritize: MEDICINE old price -> other old price -> missing image/usage/barcode -> all remaining
    candidates: list[tuple[int, int]] = []
    seen: set[int] = set()
    for item in catalog:
        mid = item["med_id"]
        if mid is None or mid in done_ids or mid in seen:
            continue
        if max_id > 0 and mid > max_id:
            continue
        if mode == "outdated" and not (item["is_old_price"] or item["miss_img"] or item["miss_usage"] or item["miss_bc"]):
            continue
        if mode == "medicine-old" and not (item["product_type"] == "MEDICINE" and item["is_old_price"]):
            continue
        seen.add(mid)
        prio = 0
        if item["product_type"] == "MEDICINE" and item["is_old_price"]:
            prio = 1
        elif item["is_old_price"]:
            prio = 2
        elif item["miss_img"] or item["miss_usage"]:
            prio = 3
        else:
            prio = 4
        candidates.append((prio, mid))

    candidates.sort()
    target_ids = [mid for _, mid in candidates]
    if limit > 0:
        target_ids = target_ids[:limit]

    total = len(target_ids)
    print(f"[EGYPTDWA] Queued {total:,} med_ids (mode={mode}, concurrency={concurrency}, already_done={len(done_ids):,})", flush=True)
    if total == 0:
        return

    queue: asyncio.Queue[int] = asyncio.Queue()
    for mid in target_ids:
        queue.put_nowait(mid)

    batch: list[tuple[Any, ...]] = []
    lock = asyncio.Lock()
    stats = Counter()
    t0 = time.monotonic()
    log_every = 25 if total <= 250 else 250

    def flush_sync() -> None:
        if not batch:
            return
        conn.executemany(
            """
            INSERT INTO egyptdwa_drugs (
                med_id, status, http_status, name_ar, name_en, scientific_name,
                active_ingredient_full, dosage_form_ar, category_ar, manufacturer,
                barcode, price_egp, old_price_egp, price_updated_at, data_updated_at,
                usage_ar, image_url, error_message, scraped_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(med_id) DO UPDATE SET
                status=excluded.status, http_status=excluded.http_status,
                name_ar=excluded.name_ar, name_en=excluded.name_en,
                scientific_name=excluded.scientific_name,
                active_ingredient_full=excluded.active_ingredient_full,
                dosage_form_ar=excluded.dosage_form_ar,
                category_ar=excluded.category_ar,
                manufacturer=excluded.manufacturer,
                barcode=excluded.barcode,
                price_egp=excluded.price_egp,
                old_price_egp=excluded.old_price_egp,
                price_updated_at=excluded.price_updated_at,
                data_updated_at=excluded.data_updated_at,
                usage_ar=excluded.usage_ar,
                image_url=excluded.image_url,
                error_message=excluded.error_message,
                scraped_at=excluded.scraped_at
            """,
            batch,
        )
        conn.commit()
        batch.clear()

    async with AsyncSession(impersonate="chrome", timeout=25) as session:
        async def worker() -> None:
            while True:
                try:
                    mid = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

                url = f"https://egyptdwa.com/m/{mid}"
                now_iso = datetime.now(timezone.utc).isoformat()
                status = "failed"
                http_code = 0
                parsed: dict[str, Any] = {}
                err = ""

                for attempt in range(3):
                    try:
                        resp = await session.get(url, headers={"Accept-Language": "ar-EG,ar;q=0.9,en;q=0.8"})
                        http_code = resp.status_code
                        if http_code == 200 and resp.text:
                            parsed = parse_egyptdwa_html(mid, resp.text)
                            if parsed.get("name_ar") or parsed.get("name_en") or parsed.get("price_egp"):
                                status = "ok"
                                err = ""
                                break
                            else:
                                status = "not_found"
                                err = "Empty drug page"
                                break
                        elif http_code in (404, 410):
                            status = "not_found"
                            err = f"HTTP {http_code}"
                            break
                        elif http_code == 429:
                            err = "HTTP 429"
                            await asyncio.sleep(2.0 * (attempt + 1))
                            continue
                        else:
                            err = f"HTTP {http_code}"
                    except Exception as exc:
                        err = f"{type(exc).__name__}: {exc}"[:220]
                    await asyncio.sleep(0.6 * (attempt + 1))

                row_tuple = (
                    mid,
                    status,
                    http_code,
                    parsed.get("name_ar", ""),
                    parsed.get("name_en", ""),
                    parsed.get("scientific_name", ""),
                    parsed.get("active_ingredient_full", ""),
                    parsed.get("dosage_form_ar", ""),
                    parsed.get("category_ar", ""),
                    parsed.get("manufacturer", ""),
                    parsed.get("barcode", ""),
                    parsed.get("price_egp"),
                    parsed.get("old_price_egp"),
                    parsed.get("price_updated_at", ""),
                    parsed.get("data_updated_at", ""),
                    parsed.get("usage_ar", ""),
                    parsed.get("image_url", ""),
                    err,
                    now_iso,
                )

                async with lock:
                    batch.append(row_tuple)
                    stats["done"] += 1
                    stats[status] += 1
                    if status == "ok":
                        if str(parsed.get("price_updated_at", "")).startswith("2026"):
                            stats["p2026"] += 1
                        if parsed.get("image_url"):
                            stats["has_img"] += 1
                        if parsed.get("barcode"):
                            stats["has_bc"] += 1
                    if len(batch) >= 50:
                        flush_sync()
                    if stats["done"] % log_every == 0 or stats["done"] == total:
                        elapsed = max(time.monotonic() - t0, 0.001)
                        rate = stats["done"] / elapsed
                        eta = (total - stats["done"]) / rate if rate > 0 else 0
                        print(
                            f"[EGYPTDWA {stats['done']:,}/{total:,}] ok={stats['ok']:,} 404={stats['not_found']:,} "
                            f"fail={stats['failed']:,} | 2026={stats['p2026']:,} img={stats['has_img']:,} bc={stats['has_bc']:,} "
                            f"| {rate:.1f}/s | ETA {eta/60:.1f}m",
                            flush=True,
                        )

                queue.task_done()
                if delay > 0:
                    await asyncio.sleep(delay)

        workers = [asyncio.create_task(worker()) for _ in range(min(concurrency, total))]
        try:
            await asyncio.gather(*workers)
        except (KeyboardInterrupt, asyncio.CancelledError):
            for wk in workers:
                wk.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        finally:
            async with lock:
                flush_sync()


def _extract_tokens(text: str) -> set[str]:
    stop = {"for", "and", "the", "with", "mg", "ml", "gm", "tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "capsules", "syrup", "cream", "gel", "drops", "spray", "vial", "amp", "sachets", "sachet", "nowproduct"}
    return {w for w in re.findall(r"[a-z0-9]{2,}", norm_text(text)) if w not in stop}


def _extract_nums(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", norm_text(text)))


async def run_chefaa(
    conn: sqlite3.Connection,
    processed_dir: Path,
    *,
    limit: int,
    concurrency: int,
    delay: float,
) -> None:
    """Match Chefaa's store_sitemap.xml against products still missing 2026 price or R2 image, then fetch matches."""
    from curl_cffi.requests import AsyncSession

    async with AsyncSession(impersonate="chrome", timeout=30) as session:
        print("[CHEFAA] Downloading store_sitemap.xml ...", flush=True)
        resp = await session.get("https://chefaa.com/eg-ar/store_sitemap.xml")
        if resp.status_code != 200:
            print(f"[CHEFAA] Failed to fetch sitemap: HTTP {resp.status_code}", flush=True)
            return
        xml_txt = resp.text

        # Parse <url><loc>...</loc><lastmod>...</lastmod></url>
        entries: list[tuple[str, str, str]] = []
        for m in re.finditer(r"<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", xml_txt):
            loc = html.unescape(m.group(1).strip())
            lastmod = (m.group(2) or "").strip()[:10]
            if "/nowProduct/" not in loc:
                continue
            slug = unquote(loc.split("/nowProduct/", 1)[1]).replace("-", " ")
            entries.append((loc, lastmod, slug))
        print(f"[CHEFAA] Indexed {len(entries):,} Chefaa store products from sitemap", flush=True)

        # Build inverted index by first brand word (len >= 3)
        slug_index: dict[str, list[tuple[str, str, str, set[str], set[str]]]] = {}
        for loc, lastmod, slug in entries:
            toks = _extract_tokens(slug)
            nums = _extract_nums(slug)
            if not toks:
                continue
            words = re.findall(r"[a-z0-9]{3,}", norm_text(slug))
            for w in words[:3]:
                slug_index.setdefault(w, []).append((loc, lastmod, slug, toks, nums))

        # Load catalog rows needing 2026 price OR missing R2 image
        catalog = load_catalog_targets(processed_dir)
        existing_pids = {r[0] for r in conn.execute("SELECT product_id FROM chefaa_matches WHERE status = 'ok'")}
        matched_tasks: list[tuple[str, str, str, float]] = []

        for item in catalog:
            pid = item["product_id"]
            if pid in existing_pids:
                continue
            if not (item["is_old_price"] or item["miss_img"]):
                continue
            words = re.findall(r"[a-z0-9]{3,}", norm_text(item["name_en"]))
            if not words:
                continue
            brand = words[0]
            cands = slug_index.get(brand)
            if not cands:
                continue
            d_toks = _extract_tokens(item["name_en"])
            d_nums = _extract_nums(item["name_en"])
            if not d_toks:
                continue

            best_score = 0.0
            best_loc = ""
            best_lm = ""
            for loc, lastmod, slug, s_toks, s_nums in cands:
                if brand not in s_toks:
                    continue
                inter = len(d_toks & s_toks)
                if inter == 0:
                    continue
                tok_score = inter / max(len(d_toks), 1)
                # Require numeric agreement if drug has numbers (strength/pack)
                if d_nums:
                    num_inter = len(d_nums & s_nums)
                    if num_inter == 0:
                        continue
                    num_score = num_inter / len(d_nums)
                    score = 0.6 * tok_score + 0.4 * num_score
                else:
                    score = tok_score
                if score > best_score:
                    best_score = score
                    best_loc = loc
                    best_lm = lastmod

            if best_score >= 0.72 and best_loc:
                matched_tasks.append((pid, best_loc, best_lm, round(best_score, 3)))

        matched_tasks.sort(key=lambda x: -x[3])
        if limit > 0:
            matched_tasks = matched_tasks[:limit]

        total = len(matched_tasks)
        print(f"[CHEFAA] High-confidence sitemap matches to fetch: {total:,}", flush=True)
        if total == 0:
            return

        queue: asyncio.Queue[tuple[str, str, str, float]] = asyncio.Queue()
        for t in matched_tasks:
            queue.put_nowait(t)

        batch: list[tuple[Any, ...]] = []
        lock = asyncio.Lock()
        stats = Counter()
        t0 = time.monotonic()

        def flush_sync() -> None:
            if not batch:
                return
            conn.executemany(
                """
                INSERT INTO chefaa_matches (
                    product_id, chefaa_url, lastmod, match_score, status, http_status,
                    name, price_egp, price_updated_at, availability, image_url, error_message, scraped_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(product_id) DO UPDATE SET
                    chefaa_url=excluded.chefaa_url, lastmod=excluded.lastmod, match_score=excluded.match_score,
                    status=excluded.status, http_status=excluded.http_status, name=excluded.name,
                    price_egp=excluded.price_egp, price_updated_at=excluded.price_updated_at,
                    availability=excluded.availability, image_url=excluded.image_url,
                    error_message=excluded.error_message, scraped_at=excluded.scraped_at
                """,
                batch,
            )
            conn.commit()
            batch.clear()

        async def worker() -> None:
            while True:
                try:
                    pid, url, lastmod, score = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return
                now_iso = datetime.now(timezone.utc).isoformat()
                status = "failed"
                http_code = 0
                name = ""
                price = None
                avail = ""
                img = ""
                err = ""

                for attempt in range(3):
                    try:
                        r = await session.get(url)
                        http_code = r.status_code
                        if http_code == 200 and r.text:
                            page = Selector(r.text)
                            for sc in page.css('script[type="application/ld+json"]'):
                                try:
                                    obj = json.loads(sc.text or "")
                                except Exception:
                                    continue
                                if isinstance(obj, dict) and obj.get("@type") == "Product":
                                    name = clean_ws(obj.get("name"))
                                    imgs = obj.get("image")
                                    if isinstance(imgs, list) and imgs:
                                        cand_img = clean_ws(imgs[0])
                                        if is_real_image_url(cand_img):
                                            img = cand_img
                                    elif isinstance(imgs, str) and is_real_image_url(imgs):
                                        img = clean_ws(imgs)
                                    offers = obj.get("offers") or {}
                                    if isinstance(offers, dict):
                                        price = to_float(offers.get("price"))
                                        avail = clean_ws(offers.get("availability"))
                            if price or img:
                                status = "ok"
                                err = ""
                                break
                            else:
                                status = "not_found"
                                err = "No product JSON-LD"
                                break
                        elif http_code in (404, 410):
                            status = "not_found"
                            err = f"HTTP {http_code}"
                            break
                        else:
                            err = f"HTTP {http_code}"
                    except Exception as exc:
                        err = f"{type(exc).__name__}: {exc}"[:220]
                    await asyncio.sleep(0.5 * (attempt + 1))

                pdate = lastmod if lastmod.startswith("2026") else datetime.now(timezone.utc).strftime("%Y-%m-%d")
                async with lock:
                    batch.append((pid, url, lastmod, score, status, http_code, name, price, pdate, avail, img, err, now_iso))
                    stats["done"] += 1
                    stats[status] += 1
                    if len(batch) >= 50:
                        flush_sync()
                    if stats["done"] % 100 == 0 or stats["done"] == total:
                        elapsed = max(time.monotonic() - t0, 0.001)
                        print(
                            f"[CHEFAA {stats['done']:,}/{total:,}] ok={stats['ok']:,} fail={stats['failed']:,} | {stats['done']/elapsed:.1f}/s",
                            flush=True,
                        )
                queue.task_done()
                if delay > 0:
                    await asyncio.sleep(delay)

        workers = [asyncio.create_task(worker()) for _ in range(min(concurrency, total))]
        try:
            await asyncio.gather(*workers)
        finally:
            async with lock:
                flush_sync()


def print_status(conn: sqlite3.Connection) -> None:
    print("=== SCRAPE 2026 CACHE STATUS ===")
    eg_st = dict(conn.execute("SELECT status, COUNT(*) FROM egyptdwa_drugs GROUP BY status").fetchall())
    eg_2026 = conn.execute("SELECT COUNT(*) FROM egyptdwa_drugs WHERE status='ok' AND price_updated_at LIKE '2026%'").fetchone()[0]
    eg_img = conn.execute("SELECT COUNT(*) FROM egyptdwa_drugs WHERE status='ok' AND image_url != ''").fetchone()[0]
    eg_bc = conn.execute("SELECT COUNT(*) FROM egyptdwa_drugs WHERE status='ok' AND barcode != ''").fetchone()[0]
    eg_use = conn.execute("SELECT COUNT(*) FROM egyptdwa_drugs WHERE status='ok' AND usage_ar != ''").fetchone()[0]
    print(f"  egyptdwa_drugs : {eg_st} | 2026_prices={eg_2026:,} | images={eg_img:,} | barcodes={eg_bc:,} | usage_ar={eg_use:,}")
    ch_st = dict(conn.execute("SELECT status, COUNT(*) FROM chefaa_matches GROUP BY status").fetchall())
    print(f"  chefaa_matches : {ch_st}")


def main() -> int:
    p = argparse.ArgumentParser(description="Scrapling 2026 Egyptian medicine price & metadata updater.")
    p.add_argument("--source", choices=["egyptdwa", "chefaa", "all", "status"], required=True)
    p.add_argument("--mode", choices=["outdated", "medicine-old", "all"], default="outdated")
    p.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    p.add_argument("--cache-db", type=Path, default=DEFAULT_CACHE_DB)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--max-id", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=20)
    p.add_argument("--delay", type=float, default=0.02)
    p.add_argument("--retry-failed", action="store_true")
    args = p.parse_args()

    conn = init_cache_db(args.cache_db)
    if args.source == "status":
        print_status(conn)
        conn.close()
        return 0

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    if args.source in ("egyptdwa", "all"):
        asyncio.run(
            run_egyptdwa(
                conn,
                args.processed_dir,
                mode=args.mode,
                limit=args.limit,
                concurrency=args.concurrency,
                delay=args.delay,
                retry_failed=args.retry_failed,
                max_id=args.max_id,
            )
        )
    if args.source in ("chefaa", "all"):
        asyncio.run(
            run_chefaa(
                conn,
                args.processed_dir,
                limit=args.limit,
                concurrency=min(args.concurrency, 16),
                delay=max(args.delay, 0.03),
            )
        )

    print_status(conn)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
