"""Search: exact -> prefix -> fuzzy (RapidFuzz). All names are held in memory."""

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug, DrugDuplicateAlias
from .text_norm import normalize

CONFIDENT = 90.0  # >= : confident match (proposed, tune with fixtures)
SUGGEST = 70.0  # 70-89: suggestions + did_you_mean; below: not returned

_ARABIC_RE = re.compile(r"[\u0600-\u06ff]")
_LATIN_RE = re.compile(r"[a-z]")
_NAME_TOKEN_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
_PRESENTATION_TOKENS = {
    "mg", "mgm", "mcg", "gm", "ml", "iu", "units", "tablet", "tablets", "tab", "tabs",
    "capsule", "capsules", "cap", "caps", "syrup", "cream", "gel", "ampoule", "ampoules",
    "amp", "vial", "vials", "مجم", "ملجم", "ميكروجرام", "جرام", "قرص", "اقراص",
    "كبسول", "كبسوله", "كبسولات", "شراب", "كريم", "جل", "امبول", "امبولات", "فيال",
}


def _name_tokens(text: str) -> list[str]:
    # Split attached strengths too: amoxicillin500mg is amoxicillin + mg.
    return [token for token in _NAME_TOKEN_RE.findall(text)
            if len(token) >= 3 and token not in _PRESENTATION_TOKENS]


def _has_name_evidence(query_tokens: list[str], name: str) -> bool:
    # WRatio can award a high score to an unrelated drug just because both
    # strings contain "500 mg" or "مجم". A strength/form is never a name.
    return bool(query_tokens) and any(
        fuzz.ratio(query_tokens[0], token) >= SUGGEST for token in _name_tokens(name)
    )


@dataclass
class MatchItem:
    drug_id: int
    score: float
    matched_on: str  # name_en | name_ar | active_ingredient
    name_prefix: bool = False  # Exact/prefix name evidence, independent of a fuzzy score.


@dataclass
class SearchResult:
    query: str
    normalized_query: str
    items: list[MatchItem] = field(default_factory=list)
    did_you_mean_id: int | None = None

    @property
    def confident(self) -> bool:
        return bool(self.items) and self.items[0].score >= CONFIDENT


class Matcher:
    def __init__(self, rows: list[tuple]):
        """Initialize from (id, en, ar, ingredient[, in_core, unavailable, duplicate]) tuples."""
        self._ids: list[int] = []
        self._en: list[str] = []
        self._ar: list[str] = []
        self._ingredients: dict[str, list[int]] = {}
        self._en_brands: dict[str, list[int]] = {}  # first token of English name -> drug ids
        self._ar_brands: dict[str, list[int]] = {}  # first token of Arabic name -> drug ids
        self._quality_rank: dict[int, tuple[bool, bool, bool]] = {}
        self._name_numbers: dict[int, set[str]] = {}
        for row in rows:
            drug_id, name_en_norm, name_ar_norm, ingredient_key = row[:4]
            in_core = bool(row[4]) if len(row) > 4 else True
            unavailable = bool(row[5]) if len(row) > 5 else False
            possible_dup = bool(row[6]) if len(row) > 6 else False
            self._quality_rank[drug_id] = (unavailable, possible_dup, not in_core)
            self._ids.append(drug_id)
            en_val = name_en_norm or ""
            ar_val = name_ar_norm or ""
            self._en.append(en_val)
            self._ar.append(ar_val)
            self._name_numbers[drug_id] = set(re.findall(r"\d+", f"{en_val} {ar_val}"))
            en_first = en_val.split(" ")[0]
            if len(en_first) >= 3:
                self._en_brands.setdefault(en_first, []).append(drug_id)
            ar_first = ar_val.split(" ")[0]
            if len(ar_first) >= 3:
                self._ar_brands.setdefault(ar_first, []).append(drug_id)
            if ingredient_key and ingredient_key.isascii():
                key = normalize(ingredient_key.replace("+", " "), strip_definite_article=False)
                self._ingredients.setdefault(key, []).append(drug_id)
        self._ingredient_keys = list(self._ingredients)
        self._en_brand_keys = list(self._en_brands)
        self._ar_brand_keys = list(self._ar_brands)
        self._name_len: dict[int, int] = {
            self._ids[i]: len(self._en[i]) for i in range(len(self._ids))
        }

    @classmethod
    def from_session(cls, db: Session) -> "Matcher":
        stmt = select(
            Drug.id,
            Drug.name_normalized,
            Drug.name_ar_normalized,
            Drug.active_ingredient_key,
            Drug.in_core,
            Drug.unavailable,
            Drug.possible_duplicate,
        ).where(Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id)))
        return cls([tuple(r) for r in db.execute(stmt).all()])

    def __len__(self) -> int:
        return len(self._ids)

    def search(self, query: str, limit: int = 10) -> SearchResult:
        nq = normalize(query)
        result = SearchResult(query=query, normalized_query=nq)
        if len(nq) < 2:
            return result

        has_ar = bool(_ARABIC_RE.search(nq))
        has_en = bool(_LATIN_RE.search(nq))
        search_ar = has_ar or not has_en
        search_en = has_en or not has_ar

        exact_name_ids = {
            self._ids[i]
            for i, (en, ar) in enumerate(zip(self._en, self._ar, strict=True))
            if (search_en and en == nq) or (search_ar and ar == nq)
        }
        query_numbers = set(re.findall(r"\d+", nq))
        brand_only = " " not in nq and (
            (search_en and nq in self._en_brands)
            or (search_ar and nq in self._ar_brands)
        )
        best: dict[int, MatchItem] = {}

        def offer(drug_id: int, score: float, matched_on: str, *, name_prefix: bool = False) -> None:
            # A supplied strength/pack must survive typo suggestions too. Do
            # not turn an unknown "... 500" into a similar brand at 25 mg.
            if not name_prefix and query_numbers and not query_numbers <= self._name_numbers[drug_id]:
                return
            if brand_only and drug_id not in exact_name_ids:
                score = min(score, CONFIDENT - 1.0)
            cur = best.get(drug_id)
            name_prefix = name_prefix or (cur is not None and cur.name_prefix)
            if cur is None or score > cur.score:
                best[drug_id] = MatchItem(drug_id, score, matched_on, name_prefix=name_prefix)
            elif name_prefix:
                cur.name_prefix = True

        if search_en and search_ar:
            for i, (en, ar) in enumerate(zip(self._en, self._ar, strict=True)):
                if en == nq:
                    offer(self._ids[i], 100.0, "name_en", name_prefix=True)
                elif ar and ar == nq:
                    offer(self._ids[i], 100.0, "name_ar", name_prefix=True)
                elif en.startswith(nq):
                    offer(self._ids[i], 95.0, "name_en", name_prefix=True)
                elif ar and ar.startswith(nq):
                    offer(self._ids[i], 95.0, "name_ar", name_prefix=True)
        elif search_en:
            for i, en in enumerate(self._en):
                if en == nq:
                    offer(self._ids[i], 100.0, "name_en", name_prefix=True)
                elif en.startswith(nq):
                    offer(self._ids[i], 95.0, "name_en", name_prefix=True)
        else:
            for i, ar in enumerate(self._ar):
                if ar:
                    if ar == nq:
                        offer(self._ids[i], 100.0, "name_ar", name_prefix=True)
                    elif ar.startswith(nq):
                        offer(self._ids[i], 95.0, "name_ar", name_prefix=True)

        if len(best) < limit:
            query_name_tokens = _name_tokens(nq)
            fuzzy_targets: list[tuple[list[str], str]] = []
            if search_en:
                fuzzy_targets.append((self._en, "name_en"))
            if search_ar:
                fuzzy_targets.append((self._ar, "name_ar"))
            for choices, label in fuzzy_targets:
                for _name, score, idx in process.extract(
                    nq, choices, scorer=fuzz.WRatio, limit=limit * 3, score_cutoff=SUGGEST
                ):
                    if choices[idx] and _has_name_evidence(query_name_tokens, choices[idx]):
                        offer(self._ids[idx], float(score), label)

            first = nq.split(" ")[0]
            if len(first) >= 3:  # brand-token fuzzy: "pandol" -> "panadol"
                if search_en:
                    for _b, score, idx in process.extract(
                        first, self._en_brand_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
                    ):
                        for drug_id in self._en_brands[self._en_brand_keys[idx]][: limit * 2]:
                            offer(drug_id, min(float(score), CONFIDENT - 1.0), "name_en")
                if search_ar:
                    for _b, score, idx in process.extract(
                        first, self._ar_brand_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
                    ):
                        for drug_id in self._ar_brands[self._ar_brand_keys[idx]][: limit * 2]:
                            offer(drug_id, min(float(score), CONFIDENT - 1.0), "name_ar")

            if search_en:
                for _key, score, idx in process.extract(
                    nq, self._ingredient_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
                ):
                    for drug_id in self._ingredients[self._ingredient_keys[idx]][: limit * 2]:
                        offer(drug_id, float(score), "active_ingredient")

        ranked = sorted(
            best.values(),
            key=lambda m: (
                m.drug_id not in exact_name_ids,
                -m.score,
                m.matched_on == "active_ingredient",
                self._quality_rank.get(m.drug_id, (False, False, False)),
                self._name_len[m.drug_id],
            ),
        )
        result.items = ranked[:limit]
        if result.items and SUGGEST <= result.items[0].score < CONFIDENT:
            result.did_you_mean_id = result.items[0].drug_id
        return result
