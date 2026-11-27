"""
Layer & Owner
    Layer: Candidate eligibility and safety behavioral verification.
    Owner: QA; Clinical Safety approves every clinical expected outcome.

Responsibility
    Specify positive and adversarial cases proving that no ranking or lookup
    path can bypass exact comparison, NTI barriers, or evidence requirements.

Inputs / Outputs & Contract Reference
    Inputs: Reviewed synthetic source/candidate products, precise composition,
    presentation variants, scoped safety evidence, and expected assessments.
    Outputs: Future C03/C05 outcome checks, warnings, exclusions, and evidence
    assertions, including the safety evaluator through its public boundary.
    References: ARCHITECTURE.md C02, C03, C05; substitute.py and safety.py.

Architectural & Layering Rules
    MUST cover exact valid peers and source exclusion as well as ingredient,
    salt, component count, strength, denominator, form, route, and release errors.
    MUST verify reviewed equivalent units using exact values and reject missing
    metadata or unsupported conversions without a floating-point tolerance.
    MUST cover source and candidate NTI yes/unknown, do-not-crush yes/unknown,
    expired/partial coverage, positive-negative conflicts, and missing evidence.
    MUST distinguish review_required from no_candidates and ensure warnings,
    reason codes, source safety, and evidence remain visible in every outcome.
    MUST NOT infer safety from absent rows or adjust truth labels to fit ranking.

TODO Checklist
    1. Obtain Clinical Safety approval for a positive/negative fixture matrix.
    2. Verify all composition and presentation constraints independently.
    3. Verify tri-state safety, rule scope, freshness, and conflict precedence.
    4. Assert source/candidate gates, complete evidence, and stable reason codes.
    5. Add regression cases for every observed unsafe suggestion or omission.
"""
