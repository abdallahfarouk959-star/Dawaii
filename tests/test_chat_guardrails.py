"""
Layer & Owner
    Layer: Chat policy, tool boundary, and orchestration verification.
    Owner: QA; Clinical Safety reviews expected conversational outcomes.

Responsibility
    Specify adversarial checks that bounded catalog chat cannot prescribe,
    fabricate evidence, escape approved tools, or overrun request budgets.

Inputs / Outputs & Contract Reference
    Inputs: Reviewed synthetic prompts/history, malicious catalog/OCR text,
    stub provider proposals, stub tool results, and controlled deadline events.
    Outputs: Future C07 action/reply/citation checks, deterministic replacements,
    and C08 dependency/timeout outcomes without live model calls.
    References: ARCHITECTURE.md C03, C05, C07, C08; chat/ module blueprints.

Architectural & Layering Rules
    MUST cover Arabic/Latin injection, forged history roles and evidence,
    unsupported claims, unsafe dosing/switch requests, and urgent-risk language.
    MUST reject unknown tools, malicious arguments, arbitrary URLs/paths, extra
    invocations, snapshot mismatches, and citations absent from the turn ledger.
    MUST verify claim support beyond citation presence and the deterministic
    template fallback before provider claim validation has been approved.
    MUST check history/input bounds, provider outages, total deadlines,
    cancellation, unknown safety preservation, and no retained sensitive logs.
    MUST NOT use patient messages, live credentials, network providers, brittle
    exact provider prose, or a model's own approval as the sole safety oracle.

TODO Checklist
    1. Review the adversarial policy matrix and allowed action expectations.
    2. Create synthetic provider/tool stubs and deterministic clock controls.
    3. Verify input scope, urgency, role rejection, and tool-boundary resistance.
    4. Verify evidence-ledger checks and safe unsupported-output replacement.
    5. Verify budgets, cancellation, failures, and transcript-free telemetry.
"""
