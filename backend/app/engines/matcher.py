"""
Layer & Owner
    Layer: Deterministic catalog name matching and ranking.
    Owner: Search and Substitution; Data Engineering reviews alias mappings.

Responsibility
    Specify Arabic/Latin lookup normalization, bounded candidate retrieval,
    exact/alias/fuzzy ranking, and visible ambiguity for catalog searches.

Inputs / Outputs & Contract Reference
    Inputs: A validated C04 query/window and an injected C02 repository pinned
    to a snapshot, with approved alias and lookup normalization definitions.
    Outputs: Ordered domain search items, ranking method/score, and pagination
    metadata; C08 serialization is performed by the HTTP boundary.
    References: ARCHITECTURE.md C02, C03, C04, C06, C07.

Architectural & Layering Rules
    MUST preserve original labels, stable product IDs, provenance, and ties
    ordered by product ID; ranking scores never claim clinical correctness.
    MUST bound query work, retain ambiguous choices, and use reviewed Arabic
    normalization with collision cases rather than destructive transliteration.
    MUST reuse the same behavior for HTTP, scan candidates, and chat tools.
    MUST NOT determine equivalence, infer doses/diagnoses, pick an uncertain
    OCR match automatically, call an LLM, or depend on transport schemas.

TODO Checklist
    1. Approve normalization rules and Arabic/Latin ambiguity fixtures.
    2. Define bounded retrieval and deterministic exact/alias/fuzzy precedence.
    3. Define ranking score semantics, stable ties, and paginated ordering.
    4. Carry evidence and safety context without changing product identity.
    5. Verify no matches, collisions, mixed scripts, limits, and repeatability.
"""
