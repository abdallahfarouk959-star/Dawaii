"""
Layer & Owner
    Layer: Optional external text-provider transport adapter.
    Owner: Conversational AI.

Responsibility
    Specify a replaceable provider boundary that returns untrusted text and
    proposed tool intent while keeping provider details outside domain engines.

Inputs / Outputs & Contract Reference
    Inputs: Deployment-selected provider/model/credentials, reviewed policy,
    minimized bounded text, approved tool descriptions, and time/output budgets.
    Outputs: Bounded provider reply proposals or tool intents, plus typed
    unavailable, malformed-response, quota, cancellation, and timeout outcomes.
    References: ARCHITECTURE.md C07, C08; .env.example.

Architectural & Layering Rules
    MUST keep credentials server-only, use an approved deployment-controlled
    HTTPS endpoint, bound responses, and honor the orchestrator's remaining time.
    MUST treat provider text and tool intents as untrusted proposals requiring
    validation; retries, if any, must fit the same total budget.
    MUST initialize lazily through dependency injection and allow feature disable.
    MUST NOT execute tools, access the database, determine product identity,
    decide safety, retain transcripts, send images, or log prompts/secrets.
    MUST NOT select endpoints/models from client text or bypass guardrails.

TODO Checklist
    1. Select an approved text provider and minimized request/response contract.
    2. Define secret injection, client lifecycle, and deployment consent policy.
    3. Implement bounded transport and strict proposal parsing.
    4. Map outages, malformed replies, quotas, and deadlines into safe outcomes.
    5. Verify all behavior with synthetic provider stubs before optional enablement.
"""
