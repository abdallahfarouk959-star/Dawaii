/**
 * Layer & Owner
 *   Layer: Landing screen orchestration.
 *   Owner: Frontend; Clinical Safety reviews product-scope wording.
 *
 * Responsibility
 *   Specify an Arabic/Latin entry point explaining catalog search and optional
 *   prescription review with clear boundaries and accessible navigation.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: Navigation callbacks and deployment-provided feature availability
 *   where available; no invented capability/status response is assumed.
 *   Outputs: Search intent for SearchPage or explicit navigation to ScanRxPage.
 *   References: ARCHITECTURE.md C04, C06, C09; Navbar.tsx, SearchBar.tsx.
 *
 * Architectural & Layering Rules
 *   MUST explain that catalog candidates and image matches require review and
 *   do not constitute prescribing, diagnosis, or medication-change advice.
 *   MUST keep entered queries in transient navigation state and support RTL.
 *   MUST present unavailable optional features honestly if known.
 *   MUST NOT invent metrics, testimonials, stock, clinical guarantees, or chat
 *   navigation absent from scope; MUST NOT persist queries or upload images.
 *
 * TODO Checklist
 *   1. Approve scope wording and search/scan entry actions with Product/Safety.
 *   2. Compose navigation and query input using parent-owned callbacks.
 *   3. Define transient handoff of query text without query-string storage.
 *   4. Verify accessible entry flows and Arabic/Latin readability.
 */
