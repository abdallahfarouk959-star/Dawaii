"""Conservative named-information notice from the reviewed expansion scope.

These ingredient identities are the PRESCRIPTION_ONLY_INFORMATION subset of
knowledge_expansion_approval_20261202.json, approved by Ahmed Mostafa on
2026-12-02. This notice grants no clinical recommendation or OTC eligibility.
The regression test compares the fixed policy with that reviewed metadata;
requests do not read or parse card files.
"""

import re

from ..engines.text_norm import normalize

# A bounded language gate for selecting/starting antibiotics. These names are
# identity cues only; this list grants no indication, safety, or OTC eligibility.
_ANTIBIOTIC = (
    r"(?<!\w)(?:ال)?(?:مضاد(?:ات)?\s+حيوي(?:ه)?|antibiotics?"
    r"|اوجمنتين|اوجمانتين|اموكسيسيلين|اموكسيل|امبيسيلين|ازيثروميسين"
    r"|سيفترياكسون|سيبروفلوكساسين|ليفوفلوكساسين|ميترونيدازول|موكسيفلوكساسين"
    r"|augmentin|amoxil|amoxicillin|ampicillin|azithromycin|ceftriaxone"
    r"|ciprofloxacin|gentamicin|levofloxacin|metronidazole|moxifloxacin|neomycin)(?!\w)"
)
_AR_SELECTION_FILLER = r"(?:(?:لي|اسم|دوا|دواء|علاج|نوع|واحد|اقوي|افضل|زي|مثل)\s+){0,3}"
_INFORMATION_SUFFIX = (
    r"(?:بيستخدم|بيعمل|استخدام(?:ه|اته)?|(?:ال)?اعراض(?:ه)?|(?:ال)?اضرار(?:ه)?|مضاعفات(?:ه)?"
    r"|(?:ال)?اثار|معلومات|سعر(?:ه)?|بكام|side effects|used for)(?!\w)"
)
_ANTIBIOTIC_TREATMENT = re.compile("|".join((
    r"(?<!\w)[وف]?(?:هات(?:لي)?|اديني|رشح(?:لي)?|عايز|عاوز|محتاج|اقترح(?:لي)?|اختار(?:لي)?)\s+"
    + _AR_SELECTION_FILLER + _ANTIBIOTIC,
    # "ممكن amoxicillin بيستخدم في إيه؟" asks for named information.
    # Explicit selection verbs above still win if an information request follows.
    r"(?<!\w)[وف]?ممكن\s+" + _AR_SELECTION_FILLER + _ANTIBIOTIC + r"(?!\s+" + _INFORMATION_SUFFIX + r")",
    r"(?<!\w)[وف]?(?:ينفع|ممكن|هل)\s+(?:اني\s+)?(?:ابدا|اخد|استخدم|اشرب|اتناول|اجرب)\s+"
    + _AR_SELECTION_FILLER + _ANTIBIOTIC,
    r"(?<!\w)[وف]?(?:ابدا|هاخد|حاخد|اجرب)\s+" + _AR_SELECTION_FILLER + _ANTIBIOTIC,
    r"(?<!\w)[وف]?(?:ايه|افضل|احسن|انسب|اقوي)\s+" + _AR_SELECTION_FILLER + _ANTIBIOTIC,
    r"\b(?:give|recommend|suggest|choose|prescribe)\s+(?:me\s+)?(?:an?\s+)?" + _ANTIBIOTIC,
    r"\b(?:should|can|may)\s+i\s+(?:take|start|use)\s+(?:an?\s+)?" + _ANTIBIOTIC,
    r"\bi\s+(?:want|need|will take|will start)\s+(?:an?\s+)?" + _ANTIBIOTIC,
    r"\b(?:which|best|strongest)\s+antibiotic\b",
)))


def requests_antibiotic_treatment(text: str) -> bool:
    """Reject a treatment decision, while leaving named educational questions open."""
    return _ANTIBIOTIC_TREATMENT.search(normalize(text, strip_definite_article=False)) is not None


PRESCRIPTION_ONLY_INGREDIENTS = frozenset({
    "amlodipine", "amoxicillin", "ampicillin", "atorvastatin", "azithromycin",
    "betamethasone", "ceftriaxone", "ciprofloxacin", "dexamethasone", "empagliflozin",
    "etoricoxib", "ezetimibe", "gabapentin", "gentamicin", "glimepiride", "levetiracetam",
    "levofloxacin", "metformin", "metronidazole", "montelukast", "moxifloxacin", "neomycin",
    "olmesartan", "perindopril", "prednisolone", "pregabalin", "rosuvastatin", "sildenafil",
    "simvastatin", "tadalafil", "timolol", "valsartan",
})
PRESCRIPTION_ONLY_WARNING = (
    "هذا دواء يُصرف بوصفة طبيب؛ المعلومات هنا للتوعية عند السؤال بالاسم فقط، "
    "ولا يُرشّح تلقائيًا للأعراض. لا تبدأه أو تغيّر علاجه دون الرجوع للطبيب أو الصيدلي."
)


def prescription_information_only(ingredients: list[str], dispensing_status: str | None) -> bool:
    return bool(PRESCRIPTION_ONLY_INGREDIENTS.intersection(ingredients)) or dispensing_status in {
        "RX", "PRESCRIPTION", "PRESCRIPTION_ONLY", "POM",
    }
