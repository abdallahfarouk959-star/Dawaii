"""
Layer & Owner
    Layer: Offline catalog transformation and snapshot publication.
    Owner: Data Engineering; Backend/API and Clinical Safety review the output.

Responsibility
    Specify the future deterministic conversion of audited sources into a
    versioned, read-only catalog snapshot with complete provenance links.

Inputs / Outputs & Contract Reference
    Inputs: Raw sources matching an approved audit, source metadata, reviewed
    identity/alias/unit mappings, rule approvals, and schema/mapping versions.
    Outputs: A validated data/dawai.sqlite3 snapshot and normalization summary;
    generated artifacts are deferred and ignored by version control.
    References: ARCHITECTURE.md C01, C02, C03, C05 and normalization invariants.

Architectural & Layering Rules
    MUST verify audit hashes before transforming any source record.
    MUST preserve source expressions, combination components, unknown fields,
    stable identities, evidence, and precise strength/denominator semantics.
    MUST build in isolation, validate integrity, and publish atomically only
    after all blocking findings and unreviewed exclusions have been resolved.
    MUST produce repeatable logical content and IDs for identical inputs.
    MUST NOT fabricate facts, infer negative safety from absence, overwrite a
    valid snapshot on failure, serve HTTP, or call runtime chat/vision layers.

TODO Checklist
    1. Finalize the normalized records, schema version, and identity policy.
    2. Consume the audit and reject changed or unapproved source content.
    3. Normalize reviewed aliases and exact dimensional strength expressions.
    4. Build products, compositions, evidence, safety rules, and metadata.
    5. Verify references, coverage, stable ordering, and domain invariants.
    6. Publish a validated temporary snapshot atomically with a build summary.
    7. Verify repeatability, quarantines, rollback, and interrupted builds.
"""
