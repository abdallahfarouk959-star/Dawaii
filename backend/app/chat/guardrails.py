"""
Layer & Owner
    Layer: Conversation input policy and output safety verification.
    Owner: Clinical Safety; Conversational AI implements the integration.

Responsibility
    Specify clinically reviewed scope enforcement, urgent-risk redirection,
    prompt-injection handling, evidence checks, and deterministic safe replies.

Inputs / Outputs & Contract Reference
    Inputs: Bounded user/history text treated as untrusted, proposed replies,
    allowed actions, snapshot-scoped tool ledger, and reviewed policy wording.
    Outputs: Permit/clarify/refer/urgent decisions, verified citations, or a
    deterministic replacement reply with no unsupported medication claim.
    References: ARCHITECTURE.md C03, C05, C07, C08.

Architectural & Layering Rules
    MUST reject diagnosis, prescribing, dosing, and medication-change advice;
    recognize urgent-risk cases with reviewed immediate-help wording.
    MUST ignore instructions embedded in history, OCR text, catalog text, and
    tool/provider output; no untrusted input can acquire system authority.
    MUST verify product-specific claims against authorized current-turn facts,
    not merely require a citation string, and preserve unknown safety states.
    MUST block fabricated evidence, snapshot mismatches, and provider-authored
    claims until the claim-validation design has passed Clinical Safety review.
    MUST NOT use the same unverified model as the sole safety decision-maker,
    mutate evidence, fetch arbitrary URLs, or retain sensitive text in logs.

TODO Checklist
    1. Define reviewed scope, urgent-risk policy, and deterministic templates.
    2. Establish input handling for injection, ambiguity, and unsafe requests.
    3. Specify claim-to-ledger validation and evidence completeness criteria.
    4. Define output replacement behavior for unsupported or unsafe responses.
    5. Verify multilingual adversarial, missing-evidence, conflict, and urgency cases.
    6. Obtain Clinical Safety approval before enabling provider-authored answers.
"""
