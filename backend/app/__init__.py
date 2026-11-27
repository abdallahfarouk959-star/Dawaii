"""
Layer & Owner
    Layer: Backend application package boundary.
    Owner: Backend/API.

Responsibility
    Document the package boundary that contains HTTP composition, catalog
    persistence, domain engines, and bounded chat integration.

Inputs / Outputs & Contract Reference
    Inputs: Package discovery during future application composition.
    Outputs: A stable package namespace without initialization side effects.
    References: ARCHITECTURE.md dependency direction and C02, C08.

Architectural & Layering Rules
    MUST keep application startup and dependency wiring in main.py.
    MUST preserve explicit submodule ownership and dependency direction.
    MUST NOT open databases, load providers, read secrets, configure global
    logging, register routes, or start background work during package import.
    MUST NOT create eager imports that introduce dependency cycles.

TODO Checklist
    1. Confirm the package's public surface with Architecture.
    2. Keep initialization minimal when runtime implementation begins.
    3. Review imports for startup side effects and cross-layer coupling.
"""
