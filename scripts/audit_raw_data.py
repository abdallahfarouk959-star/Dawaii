"""
Layer & Owner
    Layer: Offline data intake and quality assurance.
    Owner: Data Engineering; Clinical Safety reviews clinical findings.

Responsibility
    Specify the future audit of all three raw CSV sources before normalization.
    Identify mapping, provenance, identity, strength, and safety coverage defects.

Inputs / Outputs & Contract Reference
    Inputs: Unmodified raw CSVs, source metadata, reviewed field mappings,
    vocabulary versions, and clinical rule approval references.
    Outputs: A versioned audit report with source hashes, row counts, blockers,
    warnings, and quarantined-record reasons; no catalog snapshot is produced.
    References: ARCHITECTURE.md C01; data/raw/README.md intake requirements.

Architectural & Layering Rules
    MUST distinguish blocking defects from explicitly reviewed exclusions.
    MUST detect empty placeholders, ambiguous identities, invalid strengths,
    missing rights, stale rules, and unreviewed negative safety coverage.
    MUST preserve original source text and make findings reproducible.
    MUST NOT modify inputs, guess clinical facts, invoke an LLM, or access HTTP.
    MUST NOT treat approximate rule counts as proof of clinical completeness.

TODO Checklist
    1. Agree on source schemas, metadata requirements, and mapping versions.
    2. Define report fields, stable finding codes, and publication blockers.
    3. Implement bounded CSV inspection with explicit encoding/error handling.
    4. Audit identity, aliases, strength dimensions, and scoped rule evidence.
    5. Produce a deterministic report tied to exact source content hashes.
    6. Verify empty, malformed, conflicting, and reviewed-partial intake cases.
"""
