/**
 * Layer & Owner
 *   Layer: Reusable source provenance and evidence presentation.
 *   Owner: Frontend; Data Engineering reviews provenance semantics.
 *
 * Responsibility
 *   Specify inspectable source records, scope/freshness context, and validated
 *   citation links so users can understand where catalog facts originated.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: Resolved C03 evidence records, related warning/context text, and
 *   explicit missing-reference state supplied by the owning page.
 *   Outputs: Accessible source details and optional safe citation navigation.
 *   References: ARCHITECTURE.md C03, C08, C09; frontend/src/types/api.ts.
 *
 * Architectural & Layering Rules
 *   MUST distinguish source update time, retrieval time, and snapshot identity;
 *   show unknown dates and unresolved references without inventing authority.
 *   MUST render absent URLs as text, use reviewed link-safety rules, and treat
 *   source labels as untrusted text rather than executable markup.
 *   MUST keep a provenance citation distinct from clinical endorsement.
 *   MUST NOT fetch arbitrary evidence URLs, derive safety from freshness alone,
 *   imply source completeness, or hide missing/conflicting evidence.
 *
 * TODO Checklist
 *   1. Agree on evidence, missing-reference, and warning props.
 *   2. Define source/version/date/license labels and unknown-value wording.
 *   3. Add accessible optional links with safe navigation behavior.
 *   4. Verify stale, conflicting, absent-URL, and malicious-label cases.
 */
