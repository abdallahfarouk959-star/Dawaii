"""Search: exact -> prefix -> fuzzy (RapidFuzz). All names are held in memory."""

from dataclasses import dataclass, field

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug
from .text_norm import normalize

CONFIDENT = 90.0  # >= : confident match (proposed, tune with fixtures)
SUGGEST = 70.0  # 70-89: suggestions + did_you_mean; below: not returned


@dataclass
class MatchItem:
    drug_id: int
    score: float
    matched_on: str  # name_en | name_ar | active_ingredient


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
    def __init__(self, rows: list[tuple[int, str | None, str | None, str | None]]):
        """rows: (id, name_normalized, name_ar_normalized, active_ingredient_key)."""
        self._ids: list[int] = []
        self._en: list[str] = []
        self._ar: list[str] = []
        self._ingredients: dict[str, list[int]] = {}
        self._brands: dict[str, list[int]] = {}  # first token of a name -> drug ids
        for drug_id, name_en_norm, name_ar_norm, ingredient_key in rows:
            self._ids.append(drug_id)
            self._en.append(name_en_norm or "")
            self._ar.append(name_ar_norm or "")
            for nm in (name_en_norm, name_ar_norm):
                first = (nm or "").split(" ")[0]
                if len(first) >= 3:
                    self._brands.setdefault(first, []).append(drug_id)
            if ingredient_key:
                key = normalize(ingredient_key.replace("+", " "), strip_definite_article=False)
                self._ingredients.setdefault(key, []).append(drug_id)
        self._ingredient_keys = list(self._ingredients)
        self._brand_keys = list(self._brands)
        self._name_len: dict[int, int] = {
            self._ids[i]: len(self._en[i]) for i in range(len(self._ids))
        }

    @classmethod
    def from_session(cls, db: Session) -> "Matcher":
        stmt = select(
            Drug.id, Drug.name_normalized, Drug.name_ar_normalized, Drug.active_ingredient_key
        )
        return cls([(r[0], r[1], r[2], r[3]) for r in db.execute(stmt).all()])

    def __len__(self) -> int:
        return len(self._ids)

    def search(self, query: str, limit: int = 10) -> SearchResult:
        nq = normalize(query)
        result = SearchResult(query=query, normalized_query=nq)
        if len(nq) < 2:
            return result

        best: dict[int, MatchItem] = {}

        def offer(drug_id: int, score: float, matched_on: str) -> None:
            cur = best.get(drug_id)
            if cur is None or score > cur.score:
                best[drug_id] = MatchItem(drug_id, score, matched_on)

        for i, (en, ar) in enumerate(zip(self._en, self._ar, strict=True)):
            if en == nq:
                offer(self._ids[i], 100.0, "name_en")
            elif ar and ar == nq:
                offer(self._ids[i], 100.0, "name_ar")
            elif en.startswith(nq):
                offer(self._ids[i], 95.0, "name_en")
            elif ar and ar.startswith(nq):
                offer(self._ids[i], 95.0, "name_ar")

        if len(best) < limit:
            for choices, label in ((self._en, "name_en"), (self._ar, "name_ar")):
                for _name, score, idx in process.extract(
                    nq, choices, scorer=fuzz.WRatio, limit=limit * 3, score_cutoff=SUGGEST
                ):
                    if choices[idx]:
                        offer(self._ids[idx], float(score), label)
            first = nq.split(" ")[0]
            if len(first) >= 3:  # brand-token fuzzy: "pandol" -> "panadol"
                for _b, score, idx in process.extract(
                    first, self._brand_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
                ):
                    for drug_id in self._brands[self._brand_keys[idx]][: limit * 2]:
                        offer(drug_id, float(score), "name_en")
            for _key, score, idx in process.extract(
                nq, self._ingredient_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
            ):
                for drug_id in self._ingredients[self._ingredient_keys[idx]][: limit * 2]:
                    offer(drug_id, float(score), "active_ingredient")

        ranked = sorted(
            best.values(),
            key=lambda m: (-m.score, m.matched_on == "active_ingredient", self._name_len[m.drug_id]),
        )
        result.items = ranked[:limit]
        if result.items and SUGGEST <= result.items[0].score < CONFIDENT:
            result.did_you_mean_id = result.items[0].drug_id
        return result
