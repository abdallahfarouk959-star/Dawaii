"""Safety flags and drug-drug interactions. Text is copied verbatim from DB; never generated."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug, DrugInteraction, SafetyFlag
from ..schemas import InteractionItem, SafetyFlagOut

_SALT_SUFFIXES = (
    "hydrochloride",
    "monohydrate",
    "dihydrate",
    "trihydrate",
    "hemihydrate",
    "anhydrous",
    "carbonate",
    "succinate",
    "potassium",
    "tartrate",
    "fumarate",
    "mesylate",
    "mesilate",
    "besylate",
    "besilate",
    "bisulfate",
    "bisulphate",
    "sulphate",
    "sulfate",
    "maleate",
    "citrate",
    "calcium",
    "acetate",
    "oxalate",
    "hyclate",
    "medoxomil",
    "cilexetil",
    "arginine",
    "erbumine",
    "tosylate",
    "phosphate",
    "sodium",
    "hcl",
)

_SALT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "cyclosporine": ("cyclosporin",),
    "cyclosporin": ("cyclosporine",),
    "ciclosporin": ("cyclosporin", "cyclosporine"),
    "valproatesodium": ("sodiumvalproate", "valproicacid"),
    "sodiumvalproate": ("valproatesodium", "valproicacid"),
    "divalproexsodium": ("valproicacid", "sodiumvalproate"),
    "lithium": ("lithiumcarbonate",),
    "lithiumcarbonate": ("lithium",),
    "acetylsalicylicacid": ("aspirin",),
    "aspirin": ("acetylsalicylicacid",),
    "glyceryltrinitrate": ("nitroglycerin",),
    "nitroglycerin": ("glyceryltrinitrate",),
    "candesartan": ("candesartancilexetil",),
    "candesartancilexetil": ("candesartan",),
    "paracetamol": ("acetaminophen",),
    "acetaminophen": ("paracetamol",),
    "salbutamol": ("albuterol",),
    "albuterol": ("salbutamol",),
    "adrenaline": ("epinephrine",),
    "epinephrine": ("adrenaline",),
    "lignocaine": ("lidocaine",),
    "lidocaine": ("lignocaine",),
    "frusemide": ("furosemide",),
    "furosemide": ("frusemide",),
    "pethidine": ("meperidine",),
    "meperidine": ("pethidine",),
}


def _expand_salt_variants(key: str) -> set[str]:
    """Expand an ingredient key to include base forms and synonyms for safety matching."""
    out = {key}
    frontier = {key}
    for _ in range(2):
        next_frontier: set[str] = set()
        for item in frontier:
            for syn in _SALT_SYNONYMS.get(item, ()):
                if syn not in out:
                    out.add(syn)
                    next_frontier.add(syn)
            for suffix in _SALT_SUFFIXES:
                if item.endswith(suffix) and len(item) - len(suffix) >= 4:
                    base = item[: -len(suffix)]
                    if base not in out:
                        out.add(base)
                        next_frontier.add(base)
            if item.startswith("sodium") and len(item) > 9:
                base = item[6:]
                if base not in out:
                    out.add(base)
                    next_frontier.add(base)
        frontier = next_frontier
        if not frontier:
            break
    for item in list(out):
        for syn in _SALT_SYNONYMS.get(item, ()):
            out.add(syn)
    return out


def _drug_ingredient_keys(drug: Drug) -> set[str]:
    raw_keys = {k for k in (drug.active_ingredients or []) if k}
    if drug.active_ingredient_key and drug.active_ingredient_key.isascii():
        raw_keys.add(drug.active_ingredient_key)
    expanded: set[str] = set()
    for key in raw_keys:
        expanded.update(_expand_salt_variants(key))
    return expanded


def _filter_flags_for_drug(drug: Drug, rows: Iterable[SafetyFlag]) -> list[SafetyFlagOut]:
    out: list[SafetyFlagOut] = []
    seen_dedup: set[tuple[str, str]] = set()
    for row in rows:
        if row.flag_type == "DO_NOT_CRUSH":
            if row.match_release_type and row.match_release_type != drug.release_type:
                continue
            if row.match_dosage_form and row.match_dosage_form != drug.dosage_form:
                continue
        dedup_key = (row.flag_type, row.message_en)
        if dedup_key in seen_dedup:
            continue
        seen_dedup.add(dedup_key)
        out.append(
            SafetyFlagOut(
                type=row.flag_type,
                severity=row.severity,
                message_ar=row.message_ar,
                message_en=row.message_en,
                source=row.source,
                verification_status=row.verification_status,
            )
        )
    return out


def get_flags(db: Session, drug: Drug) -> list[SafetyFlagOut]:
    keys = _drug_ingredient_keys(drug)
    if not keys:
        return []
    rows = db.scalars(select(SafetyFlag).where(SafetyFlag.match_ingredient_key.in_(keys))).all()
    return _filter_flags_for_drug(drug, rows)


def get_flags_batch(db: Session, drugs: Iterable[Drug]) -> dict[int, list[SafetyFlagOut]]:
    """Fetch safety flags for multiple drugs in a single SQL query (avoids N+1)."""
    drug_list = list(drugs)
    if not drug_list:
        return {}
    keys_by_id: dict[int, set[str]] = {}
    all_keys: set[str] = set()
    for drug in drug_list:
        keys = _drug_ingredient_keys(drug)
        keys_by_id[drug.id] = keys
        all_keys.update(keys)
    if not all_keys:
        return {drug.id: [] for drug in drug_list}

    rows = db.scalars(select(SafetyFlag).where(SafetyFlag.match_ingredient_key.in_(all_keys))).all()
    rows_by_key: dict[str, list[SafetyFlag]] = {}
    for row in rows:
        rows_by_key.setdefault(row.match_ingredient_key, []).append(row)

    result: dict[int, list[SafetyFlagOut]] = {}
    for drug in drug_list:
        seen_ids: set[int] = set()
        matched_rows: list[SafetyFlag] = []
        for key in keys_by_id[drug.id]:
            for row in rows_by_key.get(key, ()):
                if row.id not in seen_ids:
                    seen_ids.add(row.id)
                    matched_rows.append(row)
        result[drug.id] = _filter_flags_for_drug(drug, matched_rows)
    return result


def check_interactions(db: Session, drugs: Iterable[Drug]) -> list[InteractionItem]:
    """Check curated major/contraindicated pairwise interactions among 2+ drugs in one query."""
    drug_list = list(drugs)
    if len(drug_list) < 2:
        return []

    keys_by_id: dict[int, set[str]] = {}
    all_keys: set[str] = set()
    for drug in drug_list:
        keys = _drug_ingredient_keys(drug)
        keys_by_id[drug.id] = keys
        all_keys.update(keys)
    if not all_keys:
        return []

    rows = db.scalars(
        select(DrugInteraction).where(
            DrugInteraction.ingredient_a.in_(all_keys),
            DrugInteraction.ingredient_b.in_(all_keys),
        )
    ).all()
    if not rows:
        return []

    items: list[InteractionItem] = []
    seen_pairs: set[tuple[int, int, int]] = set()
    for i in range(len(drug_list)):
        d1 = drug_list[i]
        k1 = keys_by_id[d1.id]
        if not k1:
            continue
        for j in range(i + 1, len(drug_list)):
            d2 = drug_list[j]
            k2 = keys_by_id[d2.id]
            if not k2:
                continue
            for row in rows:
                matched = (row.ingredient_a in k1 and row.ingredient_b in k2) or (
                    row.ingredient_b in k1 and row.ingredient_a in k2
                )
                if not matched:
                    continue
                dedup_key = (d1.id, d2.id, row.id)
                if dedup_key in seen_pairs:
                    continue
                seen_pairs.add(dedup_key)
                items.append(
                    InteractionItem(
                        drug_a_id=d1.id,
                        drug_a_name=d1.name_en,
                        drug_b_id=d2.id,
                        drug_b_name=d2.name_en,
                        ingredient_a=row.ingredient_a,
                        ingredient_b=row.ingredient_b,
                        severity=row.severity,
                        message_ar=row.message_ar,
                        message_en=row.message_en,
                        source=row.source,
                        verification_status=row.verification_status,
                    )
                )

    items.sort(
        key=lambda it: (
            0 if it.severity == "CONTRAINDICATED" else 1,
            it.drug_a_id,
            it.drug_b_id,
            it.ingredient_a,
            it.ingredient_b,
        )
    )
    return items
