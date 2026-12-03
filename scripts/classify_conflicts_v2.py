"""Second pass: retries RxNorm and fixes common spelling variants. Use --rxnorm"""
import re
import time

import classify_conflicts as base

# أخطاء إملائية واضحة فقط، ومفيش قبول تلقائي بتشابه الحروف
SPELLING = {
    r"\bvit\b\.?\s*": "vitamin ",
    r"\bcyanocobalamine\b": "cyanocobalamin",
    r"\bazithomycin\b": "azithromycin",
    r"\bacetylcist[e]?in\b": "acetylcysteine",
    r"\bn-acetylcysteine\b": "acetylcysteine",
    r"\badrinaline\b": "adrenaline",
    r"\bfucidic\b": "fusidic",
    r"\bgrap\b": "grape",
}
original_parts = base.parts
original_rxcui = base.rxcui


def parts(text, drop_strength=False):
    text = text.lower()
    for pattern, replacement in SPELLING.items():
        text = re.sub(pattern, replacement, text)
    # أرقام من غير وحدة في آخر المادة زي 10.000
    if drop_strength:
        text = re.sub(r"\s+\d{1,3}([.,]\d{3})+(?=\s*(\+|$))", "", text)
    return original_parts(text, drop_strength)


def rxcui(name, cache):
    for attempt in range(1, 4):
        try:
            return original_rxcui(name, cache)
        except OSError:
            time.sleep(attempt * 2)
    # الفشل مش بيتحفظ في الكاش علشان يتجرب تاني في التشغيل الجاي
    print(f"Skipped after 3 attempts: {name}")
    return ()


base.parts = parts
base.rxcui = rxcui
base.OUTPUT = base.DATA / "conflicts_classified_v2.csv"

if __name__ == "__main__":
    base.main()