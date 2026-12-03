"""Parse the approved age / weight / duration limits out of an OTC "Approved Indication" text.

Conservative by design: anything not clearly parsed stays None and the row is flagged for review.
Ages are returned in years (months / 12)."""

import re
from dataclasses import dataclass, field

_ARABIC = re.compile(r"[\u0600-\u06FF]")
_NUM = r"(\d+(?:\.\d+)?)"
_UNIT = r"(years?|yrs?|months?|weeks?)"


@dataclass
class AgeInfo:
    adult_ok: bool | None = None
    pediatric_only: bool | None = None
    min_age_years: float | None = None
    max_age_years: float | None = None
    weight_min_kg: float | None = None
    max_duration_days: int | None = None
    sex_restriction: str | None = None
    as_in_leaflet: bool = False
    arabic: bool = False
    flags: list[str] = field(default_factory=list)


def _years(value: str, unit: str) -> float:
    v = float(value)
    u = unit.lower()
    if u.startswith("month"):
        return round(v / 12, 3)
    if u.startswith("week"):
        return round(v / 52, 3)
    return v


def parse_age(text: str) -> AgeInfo:
    t = " ".join(text.split())
    info = AgeInfo(arabic=bool(_ARABIC.search(t)))
    english = _ARABIC.sub(" ", t)  # keep only the English part for parsing
    low = english.lower()
    info.as_in_leaflet = "insert leaflet" in low

    mentions_adult = bool(re.search(
        r"\badults?\b|\bmen\b|\bwomen\b|\bfemale adults\b|patients? [≥>]|\bpatients? (aged )?\d", low,
    ))
    mentions_child = bool(re.search(r"\bchild|\bpediatric|\binfants?\b|\badolescents?\b", low))

    # "adults >= 18", "18 years and over/above/older", "aged 18 years or older", ">= 12 years"
    cands: list[float] = []
    for m in re.finditer(rf"[≥>]=?\s*{_NUM}\s*{_UNIT}?", low):
        cands.append(_years(m.group(1), m.group(2) or "years"))
    for m in re.finditer(rf"{_NUM}\s*{_UNIT}\s*(?:of age\s*)?(?:and|or)?\s*(?:over|above|older|and older)", low):
        cands.append(_years(m.group(1), m.group(2)))
    for m in re.finditer(rf"(?:over|above|from|older than|more than)\s*(?:the age of\s*)?{_NUM}\s*{_UNIT}", low):
        cands.append(_years(m.group(1), m.group(2)))
    for m in re.finditer(rf"(?:aged|age of|ages)\s*(?:between\s*)?{_NUM}\s*(?:-|to|and)\s*{_NUM}\s*{_UNIT}?", low):
        cands.append(_years(m.group(1), m.group(3) or "years"))
        info.max_age_years = _years(m.group(2), m.group(3) or "years")
    for m in re.finditer(rf"(?:aged|age)\s*{_NUM}\s*{_UNIT}", low):
        cands.append(_years(m.group(1), m.group(2)))
    for m in re.finditer(rf"(?:between)\s*{_NUM}\s*{_UNIT}\s*and\s*{_NUM}\s*{_UNIT}", low):
        cands.append(_years(m.group(1), m.group(2)))
        info.max_age_years = _years(m.group(3), m.group(4))
    for m in re.finditer(rf"{_NUM}\s*(?:-|–)\s*{_NUM}\s*years", low):  # "18 - 65 years"
        cands.append(float(m.group(1)))
        info.max_age_years = float(m.group(2))
    for m in re.finditer(rf"(?:not for under|under)\s*{_NUM}\s*years", low):
        cands.append(float(m.group(1)))
    for m in re.finditer(rf"{_NUM}\s*{_UNIT}(?:\s*of age)?\s*(?:to|-|–)\s*{_NUM}\s*{_UNIT}", low):
        cands.append(_years(m.group(1), m.group(2)))
        info.max_age_years = _years(m.group(3), m.group(4))
    for m in re.finditer(rf"approximately\s*{_NUM}\s*(?:to|-|–)\s*{_NUM}\s*{_UNIT}", low):
        cands.append(float(m.group(1)))
        info.max_age_years = _years(m.group(2), m.group(3))
    if cands:
        info.min_age_years = min(cands)

    m = re.search(rf"(?:weigh\w*|body weight)[^.]*?(?:more than|over|[≥>]=?)\s*{_NUM}\s*kg", low) or \
        re.search(rf"[≥>]=?\s*{_NUM}\s*kg", low)
    if m:
        info.weight_min_kg = float(m.group(1))
    if info.weight_min_kg is None:
        m = re.search(rf"(?:between\s*)?{_NUM}\s*kg\s*(?:and|-|–|to)\s*{_NUM}\s*kg", low)
        if m:
            info.weight_min_kg = float(m.group(1))
    m = re.search(rf"(?:exceed|more than|longer than)\w*\s*{_NUM}\s*days", low) or \
        re.search(rf"(?:not|n.t)\s*(?:exceed\w*|more than)\s*{_NUM}\s*days", low)
    if m:
        info.max_duration_days = int(float(m.group(1)))

    if re.search(r"\bmen aged\b|\bin men\b|\bmen\b", low) and not re.search(r"\bwomen\b", low):
        info.sex_restriction = "MALE_ONLY"
    elif re.search(r"\bfemale adults\b|\bwomen\b", low) and not re.search(r"\bmen\b", low.replace("women", "")):
        info.sex_restriction = "FEMALE_ONLY"

    if mentions_adult:
        info.adult_ok = True
    elif mentions_child and not mentions_adult:
        info.adult_ok = False
    info.pediatric_only = (info.adult_ok is False) if info.adult_ok is not None else None

    if info.arabic and not re.search(r"[a-z]", low):
        # pdfplumber returns Arabic in visual (reversed) order:
        # adults = "\u0646\u064a\u063a\u0644\u0627\u0628\u0644\u0627"
        # children = "\u0644\u0627\u0641\u0637\u0644\u0623\u0627"
        ar = t
        if "\u0646\u064a\u063a\u0644\u0627\u0628\u0644\u0627" in ar:
            info.adult_ok = True
        elif "\u0644\u0627\u0641\u0637\u0644\u0623\u0627" in ar:
            info.adult_ok = False
        nums = re.findall(r"\d+", ar)
        if nums and info.adult_ok:
            info.min_age_years = float(nums[0])
        info.pediatric_only = (info.adult_ok is False) if info.adult_ok is not None else None
    if not english.strip() or not re.search(r"[a-z]", low):
        info.flags.append("ARABIC_ONLY_INDICATION")
    elif info.arabic:
        info.flags.append("ARABIC_MIXED_INDICATION")
    if info.adult_ok is None:
        info.flags.append("AGE_GROUP_UNCLEAR")
    if info.adult_ok and info.min_age_years is None:
        info.flags.append("ADULT_NO_AGE_STATED")
    if (
        re.search(r"adults?,? (?:and )?(?:adolescents?,? )?(?:children )?(?:and )?infants", low)
        and info.min_age_years is None
    ):
        info.flags.append("INFANTS_NO_AGE_STATED")
    ranges = set(re.findall(rf"aged\s*{_NUM}\s*(?:-|–|to)\s*{_NUM}", low))
    if len(ranges) > 1:
        info.flags.append("MULTIPLE_AGE_RANGES")
    if info.sex_restriction:
        info.flags.append("SEX_RESTRICTED")
    return info
