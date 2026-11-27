"""
Layer & Owner
    Layer: Domain engine package boundary.
    Owner: Search and Substitution.

Responsibility
    Document the namespace for deterministic matching, constrained alternatives,
    evidence-backed safety, and local prescription extraction adapters.

Inputs / Outputs & Contract Reference
    Inputs: Explicit service construction from the composition root.
    Outputs: An engine package whose modules retain independent contracts.
    References: ARCHITECTURE.md C02 through C06 and dependency direction.

Architectural & Layering Rules
    MUST keep package loading free of model downloads and other side effects.
    MUST keep safety policy in safety.py and comparison policy in substitute.py.
    MUST NOT eagerly initialize repositories, OCR engines, providers, or globals.
    MUST NOT create engine-to-HTTP or engine-to-chat dependencies.

TODO Checklist
    1. Confirm module boundaries and injectable domain dependencies.
    2. Agree on explicit exports only if callers require a public surface.
    3. Check initialization remains side-effect-free as engines are implemented.
"""
