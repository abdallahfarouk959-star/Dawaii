"""
Layer & Owner
    Layer: Read-only persistence access and repository implementation.
    Owner: Backend/API.

Responsibility
    Specify catalog connection lifecycle and the bounded repository used by
    deterministic engines without leaking persistence details to HTTP or UI.

Inputs / Outputs & Contract Reference
    Inputs: An explicit snapshot path, expected schema version, and bounded
    repository requests expressed through internal domain identifiers.
    Outputs: C02 domain records, scoped snapshot handles, evidence/rule records,
    and typed unavailable, incompatible, or missing-record outcomes.
    References: ARCHITECTURE.md C01, C02, C03, C08.

Architectural & Layering Rules
    MUST open snapshots read-only and validate metadata before serving them.
    MUST pin a consistent snapshot for each request, bound candidate retrieval,
    parameterize future database access, and order results deterministically.
    MUST close handles on failure, cancellation, and application shutdown.
    MUST return internal records rather than transport-specific DTO instances.
    MUST NOT migrate, create, seed, normalize, or mutate the catalog at runtime.
    MUST NOT depend on FastAPI, frontend modules, provider clients, or raw CSVs.

TODO Checklist
    1. Define the injectable repository capabilities and typed failure meanings.
    2. Specify read-only connection and immutable snapshot rotation semantics.
    3. Map persistence records into the C02 domain boundary.
    4. Implement bounded lookup, group, rule, evidence, and metadata access.
    5. Verify compatibility rejection, stable ordering, cleanup, and no writes.
"""
