"""Scrape live 2026 Egyptian pharmacy catalogs into a resumable SQLite cache.

Sources (all verified open, live 2026 EGP pricing, calibrated against official EDA prices):
  1. nourpharmacies.com        (Shopify JSON: /products.json?limit=250&page=N, ~15,430 products)
  2. alfouadpharmacies.com     (Shopify JSON: /products.json?limit=250&page=N, ~9,434 products)
  3. bloompharmacy.com         (Shopify JSON: /products.json?limit=250&page=N, ~9,480 products)
  4. elshazlypharmacy.com      (WooCommerce Store JSON: /wp-json/wc/store/v1/products?per_page=100, ~1,359 products)
  5. abdinpharmacies.com       (Odoo /shop/page/N: ~25,286 products, huge medicine catalog)

Usage:
  python scripts/dwaprices/scrape_live_pharmacies_2026.py --out D:\scrapling\live_pharmacies_2026.db
"""

from __future__ import annotations

import argparse
import html
import re
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from curl_cffi import requests

DEFAULT_OUT_DB = Path(r"D:\scrapling\live_pharmacies_2026.db")
_TLS = threading.local()


def get_session() -> requests.Session:
    s = getattr(_TLS, "session", None)
    if s is None:
        s = requests.Session(impersonate="chrome", timeout=20)
        _TLS.session = s
    return s


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS pharmacy_products (
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            title TEXT NOT NULL,
            vendor TEXT DEFAULT '',
            price_egp REAL NOT NULL,
            compare_at_price REAL,
            sku TEXT DEFAULT '',
            barcode TEXT DEFAULT '',
            in_stock INTEGER DEFAULT 1,
            product_url TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            updated_at TEXT DEFAULT '',
            scraped_at TEXT NOT NULL,
            PRIMARY KEY (source, source_id)
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pp_source ON pharmacy_products(source)")
    conn.commit()
    return conn


def _parse_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).replace(",", "").strip()
    if not s:
        return None
    try:
        x = float(s)
        return x if x > 0 else None
    except ValueError:
        return None


def upsert_batch(conn: sqlite3.Connection, rows: list[tuple]) -> None:
    if not rows:
        return
    conn.executemany(
        """
        INSERT INTO pharmacy_products (
            source, source_id, title, vendor, price_egp, compare_at_price,
            sku, barcode, in_stock, product_url, image_url, updated_at, scraped_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source, source_id) DO UPDATE SET
            title=excluded.title,
            vendor=excluded.vendor,
            price_egp=excluded.price_egp,
            compare_at_price=excluded.compare_at_price,
            sku=excluded.sku,
            barcode=excluded.barcode,
            in_stock=excluded.in_stock,
            product_url=excluded.product_url,
            image_url=excluded.image_url,
            updated_at=excluded.updated_at,
            scraped_at=excluded.scraped_at
        """,
        rows,
    )
    conn.commit()


def scrape_shopify(conn: sqlite3.Connection, source: str, base_url: str, max_pages: int = 120) -> int:
    """Scrape all products from a Shopify store via /products.json?limit=250&page=N."""
    t0 = time.time()
    now_iso = datetime.now().strftime("%Y-%m-%d")
    sess = get_session()
    total = 0
    seen_ids: set[str] = set()

    for page in range(1, max_pages + 1):
        url = f"{base_url}/products.json?limit=250&page={page}"
        prods = None
        for attempt in range(3):
            try:
                r = sess.get(url, timeout=20)
                if r.status_code == 200:
                    prods = r.json().get("products", [])
                    break
                if r.status_code in (429, 500, 502, 503):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
            except Exception:
                time.sleep(1.0 * (attempt + 1))
        if not prods:
            break

        batch: list[tuple] = []
        new_on_page = 0
        for p in prods:
            pid = str(p.get("id") or "")
            if not pid or pid in seen_ids:
                continue
            seen_ids.add(pid)
            new_on_page += 1

            base_title = html.unescape(str(p.get("title") or "")).strip()
            vendor = html.unescape(str(p.get("vendor") or "")).strip()
            handle = str(p.get("handle") or "").strip()
            prod_url = f"{base_url}/products/{handle}" if handle else ""
            imgs = p.get("images") or []
            img_url = str(imgs[0].get("src") or "") if imgs and isinstance(imgs[0], dict) else ""
            upd = str(p.get("updated_at") or "")[:10]

            variants = p.get("variants") or []
            for vi, v in enumerate(variants):
                price = _parse_float(v.get("price"))
                if price is None:
                    continue
                vtitle = str(v.get("title") or "").strip()
                full_title = (
                    f"{base_title} {vtitle}".strip()
                    if vtitle and vtitle.lower() != "default title"
                    else base_title
                )
                vid = str(v.get("id") or f"{pid}_{vi}")
                sku = str(v.get("sku") or "").strip()
                bc = str(v.get("barcode") or "").strip()
                cmp_p = _parse_float(v.get("compare_at_price"))
                avail = 1 if v.get("available", True) else 0
                batch.append(
                    (
                        source,
                        vid,
                        full_title,
                        vendor,
                        price,
                        cmp_p,
                        sku,
                        bc,
                        avail,
                        prod_url,
                        img_url,
                        upd,
                        now_iso,
                    )
                )

        upsert_batch(conn, batch)
        total += len(batch)
        if new_on_page == 0 or len(prods) < 250:
            break
        if page % 15 == 0:
            print(f"  [{source}] page {page}: {total:,} variants ({time.time() - t0:.1f}s)", flush=True)

    print(f"[DONE {source}] {total:,} live variants in {time.time() - t0:.1f}s", flush=True)
    return total


def scrape_woocommerce(conn: sqlite3.Connection, source: str, base_url: str) -> int:
    """Scrape all products from a WooCommerce Store API (/wp-json/wc/store/v1/products)."""
    t0 = time.time()
    now_iso = datetime.now().strftime("%Y-%m-%d")
    sess = get_session()
    total = 0

    for page in range(1, 200):
        url = f"{base_url}/wp-json/wc/store/v1/products?per_page=100&page={page}"
        items = None
        for attempt in range(3):
            try:
                r = sess.get(url, timeout=20)
                if r.status_code == 200:
                    items = r.json()
                    break
                if r.status_code in (429, 500, 502, 503):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
            except Exception:
                time.sleep(1.0 * (attempt + 1))
        if not items or not isinstance(items, list):
            break

        batch: list[tuple] = []
        for it in items:
            pid = str(it.get("id") or "")
            title = html.unescape(str(it.get("name") or "")).strip()
            prices = it.get("prices") or {}
            minor = int(prices.get("currency_minor_unit") or 2)
            raw_p = _parse_float(prices.get("price"))
            if not pid or not title or raw_p is None:
                continue
            price = round(raw_p / (10**minor), 2)
            if price <= 0:
                continue
            reg_raw = _parse_float(prices.get("regular_price"))
            reg_p = round(reg_raw / (10**minor), 2) if reg_raw else None
            sku = str(it.get("sku") or "").strip()
            in_stock = 1 if it.get("is_in_stock", True) else 0
            purl = str(it.get("permalink") or "")
            imgs = it.get("images") or []
            img = str(imgs[0].get("src") or "") if imgs and isinstance(imgs[0], dict) else ""
            batch.append((source, pid, title, "", price, reg_p, sku, "", in_stock, purl, img, now_iso, now_iso))

        upsert_batch(conn, batch)
        total += len(batch)
        if len(items) < 100:
            break

    print(f"[DONE {source}] {total:,} live products in {time.time() - t0:.1f}s", flush=True)
    return total


# Odoo Schema.org product card parser for abdinpharmacies.com
_ABDIN_ITEM_RE = re.compile(
    r'<a[^>]*itemprop="name"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>'
    r'.*?<span[^>]*itemprop="price"[^>]*>([0-9.,]+)</span>',
    re.S | re.I,
)
_ABDIN_ID_RE = re.compile(r"-(\d+)$")


def _fetch_abdin_page(page: int) -> tuple[int, list[tuple[str, str, float, str, str]]]:
    sess = get_session()
    url = f"https://abdinpharmacies.com/shop/page/{page}"
    for attempt in range(3):
        try:
            r = sess.get(url, timeout=22)
            if r.status_code == 200:
                out = []
                for raw_href, raw_name, raw_price in _ABDIN_ITEM_RE.findall(r.text):
                    href = html.unescape(raw_href).strip()
                    name = html.unescape(raw_name).replace("\xa0", " ").strip()
                    price = _parse_float(raw_price)
                    if not name or price is None:
                        continue
                    m_id = _ABDIN_ID_RE.search(href.rstrip("/"))
                    tid = m_id.group(1) if m_id else href
                    purl = f"https://abdinpharmacies.com{href}" if href.startswith("/") else href
                    out.append((tid, name, price, purl, ""))
                return page, out
            if r.status_code in (429, 500, 502, 503):
                time.sleep(1.5 * (attempt + 1))
                continue
            return page, []
        except Exception:
            time.sleep(1.2 * (attempt + 1))
    return page, []


def _find_abdin_last_page() -> int:
    """Binary-search Abdin's Odoo /shop/page/N to find the exact last unique page."""
    _, p1 = _fetch_abdin_page(1)
    if not p1:
        return 0
    # Odoo wraps pages beyond max_page to the last page! So find where content stops changing.
    _, p_far = _fetch_abdin_page(3000)
    far_sig = tuple(x[0] for x in p_far)
    lo, hi = 1, 2000
    while lo < hi:
        mid = (lo + hi) // 2
        _, pm = _fetch_abdin_page(mid)
        sig = tuple(x[0] for x in pm)
        if not sig or sig == far_sig:
            hi = mid
        else:
            lo = mid + 1
    return lo


def scrape_abdin(conn: sqlite3.Connection, workers: int = 8) -> int:
    """Scrape the complete Abdin Pharmacies live catalog (~25,000 products)."""
    t0 = time.time()
    now_iso = datetime.now().strftime("%Y-%m-%d")
    last_page = _find_abdin_last_page()
    print(f"[abdinpharmacies.com] Detected {last_page:,} unique catalog pages (~{last_page * 20:,} products).", flush=True)
    if last_page <= 0:
        return 0

    total = 0
    seen_ids: set[str] = set()
    batch: list[tuple] = []
    done_pages = 0

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_fetch_abdin_page, pg) for pg in range(1, last_page + 1)]
        for fut in as_completed(futs):
            pg, items = fut.result()
            done_pages += 1
            for tid, name, price, purl, img in items:
                if tid in seen_ids:
                    continue
                seen_ids.add(tid)
                in_stock = 0 if name.endswith("--") else 1
                clean_name = re.sub(r"-+\s*$", "", name).strip()
                batch.append(
                    (
                        "abdinpharmacies.com",
                        tid,
                        clean_name,
                        "",
                        price,
                        None,
                        "",
                        "",
                        in_stock,
                        purl,
                        img,
                        now_iso,
                        now_iso,
                    )
                )
            if len(batch) >= 1000:
                upsert_batch(conn, batch)
                total += len(batch)
                batch.clear()
            if done_pages % 150 == 0 or done_pages == last_page:
                elapsed = time.time() - t0
                rate = done_pages / max(elapsed, 0.1)
                eta = (last_page - done_pages) / max(rate, 0.1)
                print(
                    f"  [abdinpharmacies.com] pages {done_pages:,}/{last_page:,} | "
                    f"unique={len(seen_ids):,} | {rate:.1f} pg/s | ETA {eta:.0f}s",
                    flush=True,
                )

    if batch:
        upsert_batch(conn, batch)
        total += len(batch)

    print(f"[DONE abdinpharmacies.com] {len(seen_ids):,} unique live products in {time.time() - t0:.1f}s", flush=True)
    return len(seen_ids)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scrape live 2026 Egyptian pharmacy catalogs into SQLite cache.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DB)
    parser.add_argument(
        "--sources",
        default="nour,alfouad,bloom,elshazly,abdin",
        help="Comma-separated list: nour,alfouad,bloom,elshazly,abdin",
    )
    parser.add_argument("--abdin-workers", type=int, default=8)
    args = parser.parse_args()

    wanted = {s.strip().lower() for s in args.sources.split(",") if s.strip()}
    conn = init_db(args.out)
    try:
        if "nour" in wanted:
            scrape_shopify(conn, "nourpharmacies.com", "https://nourpharmacies.com", max_pages=100)
        if "alfouad" in wanted:
            scrape_shopify(conn, "alfouadpharmacies.com", "https://alfouadpharmacies.com", max_pages=80)
        if "bloom" in wanted:
            scrape_shopify(conn, "bloompharmacy.com", "https://bloompharmacy.com", max_pages=80)
        if "elshazly" in wanted:
            scrape_woocommerce(conn, "elshazlypharmacy.com", "https://elshazlypharmacy.com")
        if "abdin" in wanted:
            scrape_abdin(conn, workers=args.abdin_workers)

        print("\n=== LIVE PHARMACIES 2026 CACHE SUMMARY ===")
        for src, cnt in conn.execute("SELECT source, COUNT(*) FROM pharmacy_products GROUP BY 1 ORDER BY 2 DESC"):
            print(f"  {src:<26}: {cnt:,}")
        tot = conn.execute("SELECT COUNT(*) FROM pharmacy_products").fetchone()[0]
        print(f"  {'TOTAL':<26}: {tot:,}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
