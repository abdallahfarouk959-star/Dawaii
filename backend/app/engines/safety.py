"""
Layer & Owner
    Layer: Evidence-backed medication safety policy.
    Owner: Clinical Safety; Backend/API supports repository integration.

Responsibility
    Specify scoped NTI and do-not-crush assessment with explicit unknown states,
    conservative conflict handling, actionable review wording, and provenance.

Inputs / Outputs & Contract Reference
    Inputs: C02 product/composition/presentation records, applicable reviewed
    rules, coverage definitions, evidence validity, and snapshot metadata.
    Outputs: C03 safety assessment, stable warnings, review requirements, and
    supporting evidence used consistently by detail, candidates, scan, and chat.
    References: ARCHITECTURE.md C02, C03, C05 and clinical safety invariants.

Architectural & Layering Rules
    MUST evaluate all ingredients and product/form/route/release applicability.
    MUST require explicit negative evidence or approved scoped coverage for no.
    MUST make missing, stale, conflicting, or inapplicable evidence unknown,
    retaining positive restrictions and an explicit review warning in conflicts.
    MUST preserve evidence references and never imply permission to crush,
    split, dissolve, change dose, or switch a patient's medicine.
    MUST NOT infer safety from an absent row, use an LLM, rank alternatives,
    modify catalog facts, or depend on HTTP or frontend presentation code.

TODO Checklist
    1. Approve rule scope, coverage, validity, and conflict precedence policy.
    2. Define stable warning codes and clinician-reviewed review wording.
    3. Specify ingredient-to-product aggregation for combination medicines.
    4. Produce auditable tri-state results with complete evidence references.
    5. Review positive, negative, missing, expired, partial, and conflict cases.
"""
