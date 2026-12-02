"""Conservative named-information notice from the reviewed expansion scope.

These ingredient identities are the PRESCRIPTION_ONLY_INFORMATION subset of
knowledge_expansion_approval_20261202.json, approved by Ahmed Mostafa on
2026-12-02. This notice grants no clinical recommendation or OTC eligibility.
The regression test compares the fixed policy with that reviewed metadata;
requests do not read or parse card files.
"""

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
