/**
 * Layer & Owner
 *   Layer: Reusable catalog query input presentation.
 *   Owner: Frontend.
 *
 * Responsibility
 *   Specify accessible Arabic/Latin query entry, clear and submit actions,
 *   and debounced intent while the page owns actual request state.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: Controlled query text, busy/disabled status, validation feedback,
 *   and parent callbacks for edits, query intent, submission, and clearing.
 *   Outputs: Updated input and a trimmed valid query callback; no API response.
 *   References: ARCHITECTURE.md C04, C09; frontend/src/types/api.ts.
 *
 * Architectural & Layering Rules
 *   MUST follow the 120-character query bound and 300 ms debounce policy,
 *   support immediate keyboard submission, and suppress duplicate intent.
 *   MUST preserve entered display text and avoid requests for blank queries.
 *   MUST expose labels and async status accessibly and support mixed scripts.
 *   MUST NOT fetch results, own cancellation, persist queries, normalize
 *   clinical names, guess products, or infer symptoms and diagnoses.
 *
 * TODO Checklist
 *   1. Define controlled props and edit/submit/clear callback semantics.
 *   2. Specify debounce cleanup, explicit-submit behavior, and blank handling.
 *   3. Add accessible validation, busy messaging, and direction handling.
 *   4. Verify keyboard entry, rapid edits, clearing, and duplicate suppression.
 */
