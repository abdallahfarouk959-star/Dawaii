"""Classify active-ingredient conflicts. Optional RxNorm check: --rxnorm"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
INPUT = DATA / "merged_drugs_v2.csv"
OUTPUT = DATA / "conflicts_classified.csv"
CACHE = DATA / "rxnorm_cache.json"

# مرادفات مؤكدة فقط، والأملاح المختلفة مش بتتدمج
SYNONYMS = {
    "paracetamol(acetaminophen)": "paracetamol",
    "acetaminophen": "paracetamol",
    "cholecalciferol(vitamin d3)": "cholecalciferol",
    "vitamin d3": "cholecalciferol",
    "ascorbic acid": "vitamin c",
    "vit c": "vitamin c",
    "thioctic acid(alpha lipoic acid)": "alpha lipoic acid",
    "thioctic acid": "alpha lipoic acid",
    "palmitoylethanolamide(pea)": "palmitoylethanolamide",
    "climbazol": "climbazole",
}
STRENGTH = r"\(?\b\d+(\.\d+)?\s*(mg|mcg|gm|g|iu|i\.u\.?|%)(?![a-z])(\s*/\s*\d*\s*ml)?\)?"


def parts(text, drop_strength=False):
    found = set()
    for piece in text.lower().split("+"):
        if drop_strength:
            piece = re.sub(STRENGTH, "", piece)
        piece = re.sub(r"\s+", " ", piece).strip()
        piece = SYNONYMS.get(piece, piece)
        piece = re.sub(r"[^a-z0-9]", "", piece)
        if piece:
            found.add(piece)
    return found


def classify(first, second):
    if parts(first) == parts(second):
        return "spelling_or_synonym"
    a, b = parts(first, True), parts(second, True)
    if a == b:
        return "strength_text_differs"
    if a < b or b < a:
        return "missing_ingredient"
    # تشابه الحروف مش دليل كفاية علشان كده بيفضل محتاج تأكيد
    ratio = SequenceMatcher(None, "+".join(sorted(a)), "+".join(sorted(b))).ratio()
    return "possible_typo" if ratio >= 0.9 else "different"


def rxcui(name, cache):
    if name not in cache:
        url = ("https://rxnav.nlm.nih.gov/REST/rxcui.json?search=2&name="
               + urllib.parse.quote(name))
        with urllib.request.urlopen(url, timeout=20) as response:
            payload = json.load(response)
        cache[name] = payload.get("idGroup", {}).get("rxnormId", [])
        # تهدئة الطلبات علشان نفضل تحت الحد المسموح
        time.sleep(0.2)
    return tuple(sorted(cache[name]))


def rxnorm_same(first, second, cache):
    def ids(text):
        names = [piece.strip().lower() for piece in text.split("+") if piece.strip()]
        found = [rxcui(SYNONYMS.get(name, name), cache) for name in names]
        # لو أي مادة مش معروفة منحكمش
        return sorted(found) if found and all(found) else None

    a, b = ids(first), ids(second)
    return a is not None and a == b


def main():
    if not INPUT.exists():
        raise SystemExit(f"Missing file: {INPUT}")
    df = pd.read_csv(INPUT, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    result = df[df["active_conflict"] == "True"].copy()
    result["conflict_type"] = [
        classify(a, b) for a, b in
        zip(result["active_ingredients_raw"], result["active_ingredients_alt"])
    ]

    if "--rxnorm" in sys.argv:
        cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        pending = result[result["conflict_type"] != "spelling_or_synonym"]
        print(f"Checking {len(pending)} rows with RxNorm...")
        try:
            for index, row in pending.iterrows():
                if rxnorm_same(row["active_ingredients_raw"],
                               row["active_ingredients_alt"], cache):
                    result.loc[index, "conflict_type"] = "rxnorm_synonym"
        except OSError as error:
            print(f"RxNorm request failed, partial results kept: {error}")
        finally:
            CACHE.write_text(json.dumps(cache), encoding="utf-8")

    # أي تعارض لم يتحسم يتمنع من البدائل بدل المراجعة اليدوية
    result["safe_for_alternatives"] = result["conflict_type"].isin(
        ["spelling_or_synonym", "rxnorm_synonym"])
    result.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(result["conflict_type"].value_counts().to_string())
    print(f"Resolved: {int(result['safe_for_alternatives'].sum())} of {len(result)}")
    print(f"Saved: {OUTPUT}")


if __name__ == "__main__":
    main()