"""
Layer & Owner
    Layer: Constrained catalog alternative candidate selection.
    Owner: Search and Substitution; Clinical Safety approval is mandatory.

Responsibility
    Specify exact composition/presentation comparison and safety-gated catalog
    candidates for an explicitly selected product, with auditable reasons.

Inputs / Outputs & Contract Reference
    Inputs: A validated source product ID and limit, a pinned C02 repository,
    and the injected C03 safety evaluator with reviewed comparison mappings.
    Outputs: C05 domain assessment, source safety, candidates, reason codes,
    warnings, and evidence references, without a transport envelope.
    References: ARCHITECTURE.md C02, C03, C05.

Architectural & Layering Rules
    MUST compare every ingredient and exact dimensional strength/denominator
    plus form, route, and release; incomplete facts cannot establish equivalence.
    MUST block source NTI yes/unknown and unknown required safety; assess every
    candidate individually and preserve known do-not-crush warnings.
    MUST exclude the source, reject unsupported candidates, explain blocked
    outcomes, and rank deterministically without relaxing any constraint.
    MUST NOT use name similarity or same therapeutic class as equivalence,
    infer salt conversion, prescribe a change, or bypass safety.py evidence.
    MUST NOT implement HTTP behavior, raw normalization, or provider calls.

TODO Checklist
    1. Approve exact composition/presentation keys and supported conversions.
    2. Define source-level review gates and insufficient-identity behavior.
    3. Retrieve bounded structural peers and evaluate each candidate's safety.
    4. Preserve evidence, warnings, exclusions, and stable C05 reason codes.
    5. Verify mixtures, salts, units, forms, routes, releases, and NTI barriers.
    6. Obtain Clinical Safety review of all returned and blocked-case fixtures.
"""
