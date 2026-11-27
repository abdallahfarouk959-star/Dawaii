"""
Layer & Owner
    Layer: Transient prescription image processing and extraction adapter.
    Owner: Vision; Clinical Safety reviews uncertainty and confirmation policy.

Responsibility
    Specify bounded local image decoding and OCR, then catalog candidate lookup
    for extracted text without claiming that a prescription has been identified.

Inputs / Outputs & Contract Reference
    Inputs: A size-bounded transient image from the HTTP intake boundary,
    approved local OCR adapter, pinned repository, and injected name matcher.
    Outputs: C06 uncertain text lines, nullable extraction scores, bounded C04
    candidates, warnings, and typed decoding/dependency/timeout outcomes.
    References: ARCHITECTURE.md C02, C04, C06, C08.

Architectural & Layering Rules
    MUST verify actual JPEG/PNG decoding, single-frame status, MIME agreement,
    and decoded pixel limits before expensive extraction; strip metadata.
    MUST honor overall intake/runtime budgets and clean transient resources on
    success, rejection, exception, cancellation, and timeout.
    MUST preserve uncertainty, keep OCR confidence distinct from identity, and
    require user review even when a lexical candidate has a high score.
    MUST NOT persist patient images/text, send images to an external model,
    infer dosing, silently choose a drug, or trigger alternative selection.
    MUST NOT parse HTTP envelopes or place patient content in telemetry.

TODO Checklist
    1. Select a reviewed local OCR adapter and supported language setup.
    2. Define decoder, pixel, runtime, cancellation, and cleanup boundaries.
    3. Implement transient preparation and uncertain text extraction.
    4. Match bounded text candidates using the shared deterministic matcher.
    5. Verify malformed/oversized images, unavailable OCR, ambiguity, and cleanup.
"""
