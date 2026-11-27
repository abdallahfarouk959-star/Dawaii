"""
Layer & Owner
    Layer: Public HTTP validation and serialization contracts.
    Owner: Backend/API; Frontend co-reviews wire compatibility.

Responsibility
    Specify future request and response DTOs, stable enums, envelopes, and safe
    validation errors without introducing persistence or clinical logic.

Inputs / Outputs & Contract Reference
    Inputs: Public request fields and results from C02 domain services.
    Outputs: Validated C03-C08 payloads with explicit unknowns, exact numeric
    strings, evidence references, bounded collections, and transport errors.
    References: ARCHITECTURE.md C03 through C09; frontend/src/types/api.ts.

Architectural & Layering Rules
    MUST preserve snake_case fields, enum meanings, nullable values, source
    freshness, request IDs, snapshot IDs, and resolvable evidence references.
    MUST reject oversized/invalid fields and client-supplied privileged roles.
    MUST map domain results explicitly rather than expose ORM records directly.
    MUST keep wire validation separate from clinical eligibility decisions.
    MUST NOT query a database, call an engine/provider, infer safety, or hide
    unknown clinical facts behind permissive defaults or empty strings.

TODO Checklist
    1. Freeze C03-C08 fields and example fixtures with Frontend and QA.
    2. Define bounded requests, stable enums, product/evidence, and result DTOs.
    3. Define success, validation, dependency, timeout, and internal error shapes.
    4. Specify domain-to-wire conversion and evidence completeness checks.
    5. Verify nullability, decimal-string fidelity, and TypeScript parity.
"""
