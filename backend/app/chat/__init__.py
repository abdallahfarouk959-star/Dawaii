"""
Layer & Owner
    Layer: Bounded conversation package boundary.
    Owner: Conversational AI.

Responsibility
    Document the separation of chat transport/orchestration, approved catalog
    tools, optional provider transport, and clinically reviewed guardrails.

Inputs / Outputs & Contract Reference
    Inputs: Explicit chat wiring from the future application composition root.
    Outputs: A discoverable package with no automatically enabled provider.
    References: ARCHITECTURE.md C07, C08 and dependency direction.

Architectural & Layering Rules
    MUST preserve optional-feature isolation and stateless conversation policy.
    MUST leave provider setup and guardrail dependencies to explicit wiring.
    MUST NOT read API keys, start network clients, register routes, persist
    history, or execute tools when the package is imported.
    MUST NOT make catalog engines depend on this package.

TODO Checklist
    1. Confirm the public chat boundary and initialization policy.
    2. Keep optional provider construction outside package initialization.
    3. Review future exports for cycles, side effects, and secret exposure.
"""
