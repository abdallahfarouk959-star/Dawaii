"""
Layer & Owner
    Layer: Allowlisted catalog tool adapter for conversation orchestration.
    Owner: Conversational AI; Search and Substitution reviews engine reuse.

Responsibility
    Specify the only catalog capabilities exposed to chat and translate
    validated tool arguments into existing deterministic domain operations.

Inputs / Outputs & Contract Reference
    Inputs: A known tool name, bounded validated arguments, pinned repository,
    injected matcher/detail/alternative services, and a remaining time budget.
    Outputs: Domain search, product detail, or alternative results with exact
    product IDs, snapshot identity, safety context, and evidence for the ledger.
    References: ARCHITECTURE.md C02 through C05, C07.

Architectural & Layering Rules
    MUST allow only catalog search, product detail, and catalog alternatives.
    MUST validate each tool's arguments, limits, product IDs, and runtime before
    invocation; tool results are untrusted data with explicit provenance.
    MUST share HTTP engine semantics and preserve negative/review outcomes.
    MUST leave provider intent, tool-loop counting, and HTTP envelopes to callers.
    MUST NOT accept arbitrary SQL, code, URLs, filesystem paths, mutation
    actions, or unvalidated tool names; MUST NOT reimplement matching/safety.

TODO Checklist
    1. Define stable tool names and argument/result projections from C03-C05.
    2. Specify unknown-name, malformed-argument, and insufficient-budget errors.
    3. Delegate approved requests to the injected catalog services.
    4. Carry all evidence and safety facts into current-turn ledger entries.
    5. Verify boundary escapes, argument abuse, and parity with catalog HTTP.
"""
