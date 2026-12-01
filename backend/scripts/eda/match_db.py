"""Link EDA OTC list rows to products in dawai_core/dawai_excluded (brand + ingredients + strength).

Output classes: STRONG (brand, ingredients and strength agree), MEDIUM (brand and ingredients
agree; strength missing/unparsed on either side). Everything is a DRAFT for pharmacist review."""

import re

from rapidfuzz import fuzz

_GENERIC = {
    "mg", "ml", "gm", "g", "oral", "tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "capsules",
    "syrup", "susp", "suspension", "drops", "drop", "nasal", "spray", "gel", "cream", "sachet", "sachets",
    "liquid", "solution", "supp", "suppositories", "f", "c", "fc", "film", "coated", "chewable", "chewab",
    "amp", "vial", "lozenges", "powder", "granules", "pellets", "forte", "ointment", "eye", "baby",
}
_SALT_FIRST = {"sodium", "potassium", "calcium", "magnesium", "vitamin", "dry", "ivy", "acetyl"}
_UNIT_MG = {"mg": 1.0, "g": 1000.0, "gm": 1000.0, "mcg": 0.001, "ug": 0.001, "µg": 0.001}
_STRIP_STR = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mg|mcg|µg|ug|gm|g|ml|iu|i\.u|%)", re.I)
_AMT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mg|mcg|µg|ug|gm|g)\b(?!\s*/\s*\d*\s*(?:ml|l|g|gm)\b)", re.I)
_CONC = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mg|mcg|µg|ug|gm|g)\s*/\s*(\d+(?:[.,]\d+)?)?\s*(ml|l)\b", re.I)
_PCT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
_IU = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:i\.?u\.?)\b", re.I)
def nospace(s: str) -> str:
    s = re.sub(r"[^a-z]", "", s.lower())
    s = s.replace("aluminum", "aluminium").replace("hydrogencarbonate", "bicarbonate")
    return s.replace("acetaminophen", "paracetamol")


def ingredient_match(otc_names: list[str], db_key: str) -> bool:
    if not otc_names or not db_key:
        return False
    db_tokens = [nospace(t) for t in db_key.split("+") if t]
    if len(db_tokens) != len(otc_names):
        return False
    used: set[int] = set()
    for name in otc_names:
        a = nospace(name)
        first = nospace(name.split()[0]) if name.split() else a
        hit = None
        for i, b in enumerate(db_tokens):
            if i in used:
                continue
            if b.startswith(a) or a.startswith(b) or (
                first not in _SALT_FIRST and len(first) >= 6 and b.startswith(first)
            ) or (len(a) >= 8 and fuzz.ratio(a, b) >= 88):
                hit = i
                break
        if hit is None:
            return False
        used.add(hit)
    return True


def brand_tokens(name: str) -> list[str]:
    t = re.sub(r"[®™*]", " ", name.lower())
    t = _STRIP_STR.sub(" ", t)
    t = re.sub(r"\b\d+(?:[.,]\d+)?\b", " ", t)
    t = re.sub(r"[^a-z\u0600-\u06ff\s-]", " ", t)
    return [x for x in t.replace("-", " ").split() if x not in _GENERIC]


def brand_ok(otc_trade: str, db_name: str) -> bool:
    otc = brand_tokens(otc_trade)
    db = brand_tokens(db_name)
    if not otc or not db:
        return False
    n = min(len(otc), len(db))
    return fuzz.ratio(" ".join(otc[:n]), " ".join(db[:n])) >= 90 and (len(otc) <= len(db) or n == len(db))


def _n(x: str) -> float:
    return float(x.replace(",", "."))


def strength_set(text: str, ignore_grams: bool = False) -> set[tuple[float, str]]:
    """Comparable strength facts: plain amounts in mg, concentrations in mg/ml (a % counts as
    mg/ml), and IU. Pack volumes (ml, g) are ignored on purpose."""
    t = text or ""
    out: set[tuple[float, str]] = set()
    for num, unit, den, dunit in _CONC.findall(t):
        amount = _n(num) * _UNIT_MG[unit.lower()]
        ml = (_n(den) if den else 1.0) * (1000.0 if dunit.lower() == "l" else 1.0)
        out.add((round(amount / ml, 4), "mg/ml"))
    for num, unit in _AMT.findall(t):
        if ignore_grams and unit.lower() in {"g", "gm"}:
            continue  # "12 gm" in a product name is a pack weight, not a strength
        out.add((round(_n(num) * _UNIT_MG[unit.lower()], 4), "mg"))
    for num in _PCT.findall(t):
        out.add((round(_n(num) * 10, 4), "mg/ml"))
    for num in _IU.findall(t):
        out.add((_n(num), "iu"))
    return out


def strength_relation(otc_strength: str, db_strength: str, db_name: str) -> str:
    a = strength_set(otc_strength)
    b = strength_set(db_strength) | strength_set(db_name, ignore_grams=True)
    if not a or not b:
        return "UNKNOWN"
    if a <= b:
        return "EQUAL"
    for unit in {u for _, u in a} & {u for _, u in b}:
        va = {v for v, u in a if u == unit}
        vb = {v for v, u in b if u == unit}
        if va and vb and not (va & vb):
            return "DIFFERENT"
    return "UNKNOWN"


_FORM_OK = {
    "TABLET": {"TABLET"}, "CAPSULE": {"CAPSULE"}, "SYRUP": {"SYRUP", "SUSPENSION", "SOLUTION", "DROPS"},
    "SUSPENSION": {"SYRUP", "SUSPENSION", "SOLUTION", "DROPS", "SACHET", "POWDER"},
    "DROPS": {"DROPS", "SOLUTION", "SYRUP", "SUSPENSION", "SPRAY"}, "SOLUTION": {"SOLUTION", "WASH", "DROPS", "SYRUP"},
    "TOPICAL": {"CREAM", "GEL", "OINTMENT", "LOTION", "SHAMPOO", "SPRAY", "SOAP", "PATCH"},
    "NASAL": {"DROPS", "SPRAY", "SOLUTION"}, "EYE": {"DROPS", "SOLUTION", "GEL"}, "SPRAY": {"SPRAY", "SOLUTION"},
    "SACHET": {"SACHET", "POWDER"}, "SUPPOSITORY": {"SUPPOSITORY"}, "PATCH": {"PATCH"}, "LOZENGE": {"TABLET", "OTHER"},
    "GUM": {"OTHER"}, "FILM": {"OTHER", "TABLET"},
}


def form_relation(otc_group: str, db_form: str) -> str:
    if not db_form or db_form == "OTHER":
        return "UNKNOWN"
    return "OK" if db_form in _FORM_OK.get(otc_group, {db_form}) else "CONFLICT"


def match_rows(otc_rows: list[dict], db_rows: list[dict]) -> list[dict]:
    by_first: dict[str, list[dict]] = {}
    for d in db_rows:
        toks = brand_tokens(d["name_en"])
        if toks:
            by_first.setdefault(toks[0][:4], []).append(d)
    out: list[dict] = []
    for o in otc_rows:
        names = [n for n in o["ingredient_names"].split(" + ") if n]
        toks = brand_tokens(o["trade_name"])
        if not toks:
            continue
        for d in by_first.get(toks[0][:4], []):
            if not brand_ok(o["trade_name"], d["name_en"]):
                continue
            if not ingredient_match(names, d.get("active_ingredient_key", "")):
                continue
            rel = strength_relation(
                o["strength_raw"], d.get("strength_display", "") or d.get("strength_key", ""), d["name_en"],
            )
            frel = form_relation(o["form_group"], d.get("dosage_form", ""))
            if rel == "DIFFERENT" or frel == "CONFLICT":
                continue
            out.append({
                "otc_id": o["otc_id"], "otc_trade_name": o["trade_name"], "product_id": d["product_id"],
                "db_name": d["name_en"], "db_ingredient_key": d.get("active_ingredient_key", ""),
                "db_strength": d.get("strength_display", ""), "db_form": d.get("dosage_form", ""),
                "otc_form_group": o["form_group"],
                "match_class": "STRONG" if (rel == "EQUAL" and frel == "OK") else "MEDIUM",
                "strength_relation": rel, "form_relation": frel,
                "in_core": d["_in_core"], "verification_status": "PRELIMINARY",
            })
    return out
