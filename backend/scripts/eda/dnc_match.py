"""Find which products could carry a Do Not Crush flag, by EDA category.

Conservative: ingredient set must match and the product text must show the form feature the
category is about (modified-release marker, enteric coating, dissolvable form, soft gel...).
Categories that are about the substance (irritant, hazardous, precise dosing, special technology)
need only the ingredient and a solid oral form. All output is a DRAFT for pharmacist review."""

import re

from .match_db import nospace

MR = re.compile(r"\b(xr|sr|mr|cr|er|xl|la|retard|depot|prolonged|extended|sustained|modified|controlled)\b", re.I)
ENTERIC = re.compile(r"enteric|\be\.?c\.?\b|gastro[- ]?resist|delayed|\bdr\b", re.I)
DISSOLVE = re.compile(r"sublingual|\bsl\b|orodispers|oro-dispers|dispersible|\bodt\b|effervescent|eff\b|fizz|melt|"
                      r"disintegrat|buccal|\bfilm\b|strip|instant", re.I)
SOFT = re.compile(r"soft\s*gel|softgel|soft capsule|\bsoft\b", re.I)
SOLID = {"TABLET", "CAPSULE"}


def dnc_ingredients(raw: str) -> tuple[list[str], bool]:
    """-> (ingredient names, any_combination). 'alone or in combination' means any product that
    contains the ingredient."""
    any_combo = bool(re.search(r"alone or in com|in combination|combinations?$", raw, re.I))
    t = re.sub(r"\balone or in combination\b|\bin combinations?\b|\bcombinations?\b", " ", raw, flags=re.I)
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"\b\d+\s*mg\b|hcl", " ", t, flags=re.I)
    names = [nospace(x) for x in re.split(r"\s*/\s*|;", t) if nospace(x)]
    return names, any_combo


def product_text(d: dict) -> str:
    return f"{d.get('name_en', '')} {d.get('site_dosage_form', '')}"


def category_ok(cat: str, d: dict) -> tuple[bool, str]:
    txt = product_text(d)
    form = d.get("dosage_form", "")
    if cat == "MODIFIED_RELEASE":
        if d.get("release_type") == "EXTENDED" and d.get("release_assumed") != "True":
            return True, "release_type=EXTENDED"
        m = MR.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    if cat == "ENTERIC_COATED":
        m = ENTERIC.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    if cat == "DISSOLVABLE_OR_AFFECTED":
        m = DISSOLVE.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    if cat == "LIQUID_FILLED":
        m = SOFT.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    return form in SOLID, f"dosage_form={form}"


def candidates(dnc_rows: list[dict], db_rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for r in dnc_rows:
        names, any_combo = dnc_ingredients(r["ingredient_raw"])
        if not names:
            continue
        for d in db_rows:
            key = d.get("active_ingredient_key", "")
            toks = [nospace(t) for t in key.split("+") if t]
            if not toks:
                continue
            if any_combo:
                ok = all(any(t.startswith(n) or n.startswith(t) for t in toks) for n in names)
            else:
                ok = len(toks) == len(names) and all(
                    any(t.startswith(n) or n.startswith(t) for t in toks) for n in names
                )
            if not ok:
                continue
            ok2, basis = category_ok(r["category"], d)
            if ok2:
                out.append({"dnc_ingredient": r["ingredient_raw"], "category": r["category"],
                            "product_id": d["product_id"], "db_name": d["name_en"], "db_key": key,
                            "db_form": d.get("dosage_form", ""), "basis": basis, "in_core": d["_in_core"],
                            "verification_status": "PRELIMINARY"})
    return out
