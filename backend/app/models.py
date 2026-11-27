"""
Layer & Owner
    Layer: Internal catalog records and persistence mapping definitions.
    Owner: Backend/API; Data Engineering co-reviews snapshot compatibility.

Responsibility
    Specify the future normalized catalog representation and its mapping to
    internal records independent of HTTP serialization or provider payloads.

Inputs / Outputs & Contract Reference
    Inputs: The approved normalized snapshot schema and its provenance model.
    Outputs: Planned product, ingredient, composition, alias, safety rule,
    evidence, and snapshot metadata mappings plus immutable domain records.
    References: ARCHITECTURE.md C01, C02, C03 and data identity invariants.

Architectural & Layering Rules
    MUST preserve stable IDs, foreign references, exact strengths, all mixture
    components, scope fields, source text, and explicit unknown information.
    MUST expose persistence-independent records to domain engines; ORM objects
    must not escape an active repository boundary or enter public responses.
    MUST distinguish schema version, source update date, and snapshot build time.
    MUST NOT contain HTTP schemas, safety decisions, ranking, source ingestion,
    automatic table creation, migrations, or import-time database access.

TODO Checklist
    1. Agree on storage-to-domain record mapping and exact numeric semantics.
    2. Document keys, references, nullable values, and lookup/index needs.
    3. Define mappings compatible with the offline normalizer's schema version.
    4. Define domain projections that retain evidence and unknown states.
    5. Review combination, salt, conflicting-rule, and missing-field fixtures.
"""
