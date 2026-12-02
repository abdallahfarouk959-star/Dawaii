"""Independent ingredient and route ceiling for symptom recommendations.

Clinical card approval never grants OTC eligibility. Only these reviewed OTC
ingredients can pass the product gate, and the exact reviewed product is still
required. In particular, systemic diclofenac and all antibiotics remain outside
the symptom pathway even if a source record is accidentally marked reviewed.
"""

OTC_ROUTES = {
    "paracetamol": frozenset({"ORAL"}),
    "ibuprofen": frozenset({"ORAL"}),
    "cetirizine": frozenset({"ORAL"}),
    "loratadine": frozenset({"ORAL"}),
    "fexofenadine": frozenset({"ORAL"}),
    "famotidine": frozenset({"ORAL"}),
    "docusatesodium": frozenset({"ORAL"}),
    "simethicone": frozenset({"ORAL"}),
    "loperamide": frozenset({"ORAL"}),
    "acetylcysteine": frozenset({"ORAL"}),
    "levodropropizine": frozenset({"ORAL"}),
    "xylometazoline": frozenset({"NASAL"}),
    # A topical allowance cannot authorize an oral or injectable formulation.
    "diclofenacsodium": frozenset({"TOPICAL"}),
}


def approved_otc_scope(ingredient: str, route: str) -> bool:
    return route in OTC_ROUTES.get(ingredient, ())
