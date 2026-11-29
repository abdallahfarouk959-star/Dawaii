"""Build the DRAFT product-level OTC whitelist from the EDA non-prescription list PDF.

Every row is PRELIMINARY: a pharmacist must verify it against the PDF before it is loaded
(docs/DATA_SOURCES.md). Rows that need attention carry needs_review=True and the reasons."""

import hashlib
import re

from .age import parse_age
from .otc_table import ARABIC, extract_all

SOURCE = "EDA Non-Prescription Medication List, June 2026 (EDREX: NDL.CAP.Care.001)"

_EQUIV = re.compile(r"\b(equivalent to|eq\.? to|corresponding to|equivalent)\b[^/+]*", re.I)
_PAREN = re.compile(r"\([^)]*\)")
_NUMUNIT = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:mg|mcg|µg|g|gm|ml|iu|i\.u\.?|%|micron|µm|um)\b", re.I)


def clean_space(s: str) -> str:
    return " ".join((s or "").split())


def form_group(form: str) -> str:
    f = form.lower()
    rules = [
        (r"patch|plaster", "PATCH"), (r"chewing gum", "GUM"), (r"suppositor", "SUPPOSITORY"),
        (r"oral strip|dissolvable film|oro-?dispersible film|^film$", "FILM"),
        (r"lozenge", "LOZENGE"), (r"ophthalmic|eye (drops|gel)", "EYE"), (r"nasal", "NASAL"),
        (r"tablet|caplet|melt in mouth", "TABLET"), (r"capsule", "CAPSULE"),
        (r"syrup", "SYRUP"), (r"suspension", "SUSPENSION"), (r"oral solution|oral drops|drops", "DROPS"),
        (r"granules|powder|sachet", "SACHET"), (r"spray", "SPRAY"),
        (r"gel|cream|ointment|emulgel|foam|shampoo|lotion|massage", "TOPICAL"),
        (r"solution|wash", "SOLUTION"),
    ]
    for pat, grp in rules:
        if re.search(pat, f):
            return grp
    return "OTHER"


def release_hint(form: str) -> str:
    f = form.lower()
    if re.search(r"delayed|enteric|gastro[- ]?resist", f):
        return "DELAYED"
    if re.search(r"extended|sustained|modified|retard|prolonged|controlled", f):
        return "EXTENDED"
    return "IMMEDIATE_OR_UNSPECIFIED"


def split_ingredients(active_raw: str) -> tuple[list[str], list[str]]:
    flags: list[str] = []
    raw = clean_space(active_raw)
    if re.search(r"herbal medication", raw, re.I):
        return [], ["HERBAL_NO_INGREDIENT"]
    if _EQUIV.search(raw) or re.search(r"inactive|\d", raw):
        flags.append("ACTIVE_COMPLEX")
    txt = _EQUIV.sub("", raw)
    txt = _PAREN.sub(" ", txt)
    txt = _NUMUNIT.sub(" ", txt)
    parts = re.split(r"\s*/\s*|\s*\+\s*", txt)
    names = []
    for p in parts:
        p = re.sub(r"[*®™]", "", p)
        p = re.sub(r"\b\d+(?:\.\d+)?\b", " ", p)
        p = clean_space(p).strip(" -").lower()
        if len(p) >= 3:
            names.append(p)
    return names, flags


def norm_strength(s: str) -> str:
    t = clean_space(s).lower().replace("gm", "g").replace("µg", "mcg").replace("ug", "mcg")
    return re.sub(r"\s+", "", t)


def build_rows(pdf_path: str) -> list[dict]:
    raw_rows, _warn = extract_all(pdf_path)
    out: list[dict] = []
    seen: dict[tuple, str] = {}
    for r in raw_rows:
        trade = clean_space(r["trade_name"])
        active = clean_space(r["active_raw"])
        form = clean_space(r["dosage_form"])
        strength = clean_space(r["strength"])
        indication = clean_space(r["indication"])
        age = parse_age(indication)
        names, aflags = split_ingredients(active)
        reasons: list[str] = []
        notes: list[str] = []
        reasons += [f for f in age.flags if f in {"ARABIC_ONLY_INDICATION", "ARABIC_MIXED_INDICATION",
                                                   "AGE_GROUP_UNCLEAR", "MULTIPLE_AGE_RANGES", "SEX_RESTRICTED"}]
        notes += [f for f in age.flags if f in {"ADULT_NO_AGE_STATED", "INFANTS_NO_AGE_STATED"}]
        reasons += aflags
        if not strength:
            reasons.append("NO_STRENGTH")
        if r.get("borderless_tail"):
            reasons.append("ROW_SPLIT_WITHOUT_BORDERS")
        key = (trade.lower(), active.lower(), form.lower(), strength.lower(), indication.lower())
        otc_id = hashlib.sha1("|".join(key).encode("utf-8")).hexdigest()[:12]
        dup_of = seen.get(key)
        if dup_of:
            reasons.append("DUPLICATE_ROW")
        else:
            seen[key] = otc_id
        out.append({
            "otc_id": otc_id,
            "trade_name": trade,
            "active_raw": active,
            "ingredient_names": " + ".join(sorted(names)),
            "dosage_form_raw": form,
            "form_group": form_group(form),
            "release_hint": release_hint(form),
            "strength_raw": strength,
            "strength_norm": norm_strength(strength),
            "indication": indication,
            "adult_ok": "" if age.adult_ok is None else str(age.adult_ok),
            "pediatric_only": "" if age.pediatric_only is None else str(age.pediatric_only),
            "min_age_years": "" if age.min_age_years is None else f"{age.min_age_years:g}",
            "max_age_years": "" if age.max_age_years is None else f"{age.max_age_years:g}",
            "weight_min_kg": "" if age.weight_min_kg is None else f"{age.weight_min_kg:g}",
            "max_duration_days": "" if age.max_duration_days is None else str(age.max_duration_days),
            "sex_restriction": age.sex_restriction or "",
            "as_in_leaflet": str(age.as_in_leaflet),
            "page": r["page"],
            "needs_review": str(bool(reasons)),
            "review_reasons": ";".join(dict.fromkeys(reasons)),
            "notes": ";".join(notes),
            "duplicate_of": dup_of or "",
            "source": SOURCE,
            "verification_status": "PRELIMINARY",
            "reviewed_by": "",
            "reviewed_at": "",
        })
    return out


__all__ = ["build_rows", "SOURCE", "ARABIC"]
