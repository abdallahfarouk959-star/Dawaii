"""
Layer & Owner
    Layer: HTTP boundary and application composition root.
    Owner: Backend/API.

Responsibility
    Specify future application assembly, lifecycle management, core catalog
    transport, upload intake, health/readiness, and chat router integration.

Inputs / Outputs & Contract Reference
    Inputs: Deployment settings, validated HTTP requests, a compatible catalog
    snapshot, injected domain engines, and optional OCR/provider capabilities.
    Outputs: C08 success/error envelopes and minimal health/readiness responses.
    References: ARCHITECTURE.md C03 through C08; .env.example.

Architectural & Layering Rules
    MUST own configuration validation, origin policy, resource budgets,
    dependency wiring, domain-to-HTTP error mapping, and request cleanup.
    MUST validate readiness and pin one snapshot per catalog-bearing request.
    MUST define catalog transport here within the fixed tree, delegating every
    clinical and matching decision to engines and all public shapes to schemas.
    MUST enforce body limits before full upload buffering and close resources.
    MUST keep optional OCR/chat failures independent of core catalog readiness.
    MUST NOT normalize raw data, write catalog records, perform matching,
    embed provider prompts, or log query, prescription, or conversation bodies.

TODO Checklist
    1. Agree on settings parsing and injection of repositories and adapters.
    2. Define startup compatibility checks, readiness, and shutdown cleanup.
    3. Wire C03, C04, C05, and C06 transport to their existing engine contracts.
    4. Integrate the C07 chat boundary and C08 response/error translation.
    5. Enforce request, timeout, origin, and image intake limits consistently.
    6. Verify health during dependency failure, cancellation, and safe errors.
"""
