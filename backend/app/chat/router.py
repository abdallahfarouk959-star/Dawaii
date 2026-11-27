"""
Layer & Owner
    Layer: Chat HTTP boundary and bounded turn orchestration.
    Owner: Conversational AI; Backend/API reviews transport integration.

Responsibility
    Specify one stateless conversation turn from request validation through
    guardrails, optional provider intent, approved tools, and a verified reply.

Inputs / Outputs & Contract Reference
    Inputs: Validated C07 message/history, pinned repository context, injected
    tools, provider adapter, guardrails, and the remaining request time budget.
    Outputs: C07 reply/action/citations in a C08 envelope or safe typed error.
    References: ARCHITECTURE.md C03, C07, C08.

Architectural & Layering Rules
    MUST apply input policy before provider/tool work and output policy before
    returning a reply; urgent and out-of-scope cases use reviewed responses.
    MUST enforce three tool invocations and the 20-second total server budget,
    validate tool intents, and cancel downstream work when the request ends.
    MUST maintain a current-turn evidence ledger and disregard history as an
    authority for product identity, safety, or citations.
    MUST use only deterministic catalog templates until claim-validation
    mechanics are defined, reviewed, and verified for provider-authored replies.
    MUST NOT execute arbitrary tools, persist history, log patient text, alter
    catalog data, or duplicate engine safety and matching logic.

TODO Checklist
    1. Agree on guardrail outcomes, time budgeting, and deterministic replies.
    2. Validate bounded requests and wire explicit dependencies.
    3. Add allowlisted tool intent handling with a snapshot-scoped ledger.
    4. Check every returned claim/citation through the output policy boundary.
    5. Integrate optional provider use only after the claim-validation gate.
    6. Verify injection, tool exhaustion, timeout, cancellation, and outages.
"""
