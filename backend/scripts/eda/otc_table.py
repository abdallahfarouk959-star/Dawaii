"""Extract the raw rows of the EDA non-prescription (OTC) medicines table.

The PDF table is drawn with thin rectangles (no ruling lines), so pdfplumber.extract_tables() splits
rows. Instead, row bands come from the horizontal borders and columns from the vertical ones;
the borderless tail of a page is split by clustering the trade-name column."""

import re

import pdfplumber

ARABIC = re.compile(r"[\u0600-\u06FF]")
COLS = ["trade_name", "active_raw", "dosage_form", "strength", "indication"]


def page_grid(page):
    H = [r for r in page.rects if r["height"] < 2.0 and r["width"] > 20]
    V = [r for r in page.rects if r["width"] < 2.0 and r["height"] > 8]
    xs = sorted({round(r["x0"], 1) for r in V})
    tops = sorted({round(r["top"], 1) for r in H})
    return xs, tops


def cell_text(words):
    lines = {}
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        lines.setdefault(round(w["top"] / 3), []).append(w["text"])
    return " ".join(" ".join(v) for _, v in sorted(lines.items())).strip()


def split_tail(words, xs, pno):
    """Rows below the last border have no separators: cluster by the trade-name column and
    assign every word to the nearest cluster (cells are vertically centred)."""
    trade = sorted([w for w in words if (w["x0"] + w["x1"]) / 2 < xs[1]], key=lambda w: w["top"])
    clusters, cur = [], []
    for w in trade:
        if cur and w["top"] - cur[-1]["bottom"] > 8:
            clusters.append(cur)
            cur = []
        cur.append(w)
    if cur:
        clusters.append(cur)
    if not clusters:
        return []
    centers = [(c[0]["top"] + c[-1]["bottom"]) / 2 for c in clusters]
    buckets = [[] for _ in clusters]
    for w in words:
        cy = (w["top"] + w["bottom"]) / 2
        buckets[min(range(len(centers)), key=lambda k: abs(centers[k] - cy))].append(w)
    out = []
    for b in buckets:
        cells = {c: [] for c in COLS}
        for w in b:
            cx = (w["x0"] + w["x1"]) / 2
            for j in range(5):
                if xs[j] <= cx < xs[j + 1]:
                    cells[COLS[j]].append(w)
        row = {c: cell_text(v) for c, v in cells.items()}
        row.update(page=pno, band_height=0.0, borderless_tail=True)
        out.append(row)
    return out


def extract_page(page, pno):
    xs, tops = page_grid(page)
    if len(xs) < 6 or len(tops) < 2:
        return [], [f"page {pno}: grid not found"]
    xs = xs[:6]
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
    # extend bands to the bottom of the last word (some pages have a borderless tail)
    foot = [w["top"] for w in words if w["text"].startswith("Non-Prescription") and w["top"] > page.height * 0.6]
    footer_top = min(foot) if foot else page.height
    body = [w for w in words if xs[0] - 2 <= w["x0"] <= xs[-1] + 2 and tops[0] < w["top"] < footer_top - 2]
    last_bottom = max([w["bottom"] for w in body], default=tops[-1])
    bounds = list(tops)
    tail = last_bottom > tops[-1] + 3
    if tail:
        bounds.append(last_bottom + 2)
    rows, warns = [], []
    if tail:
        tail_top = tops[-1]
        tail_words = [w for w in body if (w["top"] + w["bottom"]) / 2 >= tail_top]
        rows_tail = split_tail(tail_words, xs, pno)
        bounds = bounds[:-1]
    else:
        rows_tail = []
    for i in range(len(bounds) - 1):
        top, bot = bounds[i], bounds[i + 1]
        cells = {c: [] for c in COLS}
        for w in body:
            cy = (w["top"] + w["bottom"]) / 2
            if not (top <= cy < bot):
                continue
            cx = (w["x0"] + w["x1"]) / 2
            for j in range(5):
                if xs[j] <= cx < xs[j + 1]:
                    cells[COLS[j]].append(w)
        row = {c: cell_text(v) for c, v in cells.items()}
        if row["trade_name"] == "Trade Name":
            continue
        if not any(row.values()):
            continue
        row["page"] = pno
        row["band_height"] = round(bot - top, 1)
        row["borderless_tail"] = False
        rows.append(row)
    return rows + rows_tail, warns


def extract_all(path):
    rows, warns = [], []
    with pdfplumber.open(path) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            r, w = extract_page(page, n)
            rows += r
            warns += w
    return rows, warns

