# Dawai architecture blueprint

## Status and baseline decisions

All runtime behavior in this document is planned. Source files are documentation-only placeholders. No endpoint, schema, database table, test, or user interface is implemented.

| Decision | Planned baseline | Reason and constraint |
| --- | --- | --- |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy | HTTP validation and persistence contracts have separate owners; versions will be selected during implementation. |
| Catalog store | A versioned SQLite snapshot at `data/dawai.sqlite3` | Offline normalization publishes immutable snapshots; request handling opens a read-only connection. Deployment path must be configured explicitly. |
| Frontend | React with TypeScript | Pages orchestrate requests; reusable components receive typed data and callbacks. Toolchain is intentionally deferred. |
| Matching | Deterministic normalization and bounded lexical ranking | A language model never decides product identity or catalog equivalence. |
| Alternative candidates | Exact normalized composition and presentation constraints plus safety gates | Therapeutic similarity alone cannot establish a candidate. |
| Prescription extraction | Replaceable local OCR adapter | Images remain transient; extraction produces uncertain text and candidates for human confirmation. |
| Chat | Stateless, bounded tool orchestration with an optional provider | Catalog citations and output checks are mandatory; catalog functionality works without the provider. |
| Localization | Arabic and Latin display text; direction-aware frontend | Original labels are preserved; search normalization does not rewrite displayed clinical facts. |

Changing these decisions requires a documented rationale, affected contract references, and the owners in [TEAM_OWNERSHIP.md](TEAM_OWNERSHIP.md). Do not add executable configuration during the scaffold phase.

## Boundaries and dependency direction

The catalog path is: browser page → HTTP boundary → deterministic engine → catalog repository → immutable snapshot. Evidence follows each fact back to the source snapshot. Offline audit and normalization are the only catalog writers.

The scan path is: upload validation → transient image preparation → local OCR → bounded name matching → user review. Extraction never directly changes a selected medicine or initiates substitution.

The chat path is: input guardrails → bounded orchestration → approved catalog tools → output guardrails → cited reply. Provider output is untrusted. Tools reuse the same catalog engines as HTTP requests.

| Layer | Files | Allowed dependencies | Prohibited responsibilities |
| --- | --- | --- | --- |
| Offline data | `scripts/audit_raw_data.py`, `scripts/normalize_db.py` | Raw inputs; reviewed mappings; audit report | Serving requests; silently fixing ambiguous clinical facts; calling an LLM. |
| Persistence | `backend/app/database.py`, `backend/app/models.py` | Normalized snapshot and internal record contracts | HTTP or frontend imports; writes from request paths; API serialization policy. |
| Domain engines | `backend/app/engines/` | Repository interface, domain records, deterministic helpers | FastAPI request objects; UI concerns; provider-authored identity or safety decisions. |
| API boundary | `backend/app/main.py`, `backend/app/schemas.py` | Settings, public validation, engines, chat router | Reimplementing matching or safety; direct catalog writes. |
| Chat | `backend/app/chat/` | Public/domain contracts, approved engines, provider adapter | Arbitrary tool execution, SQL, hidden catalog access, prescribing. |
| Frontend contracts | `frontend/src/types/api.ts` | Published API contract definitions | Runtime requests; UI code; invented clinical interpretations. |
| Frontend pages | `frontend/src/pages/` | Shared contracts and components; HTTP transport when implemented | Recomputing safety or equivalence; persistent prescription storage. |
| Frontend components | `frontend/src/components/` | Typed props and presentation helpers | Owning API requests, clinical inference, or shared global mutable state. |
| Verification | `tests/`, `tests/benchmark/` | Public boundaries, reviewed synthetic fixtures, frozen snapshots | Live provider dependencies in unit tests; identifiable patient material. |

Engine-facing records use the internal contracts below, not HTTP-specific Pydantic models. `schemas.py` maps them into public DTOs at the HTTP boundary. Imports of package initializers must have no side effects. The fixed tree places initial catalog HTTP handlers in `main.py`; future extraction into route modules requires a separate structural change.

## Data identity, normalization, and provenance

Raw input schemas are documented in [data/raw/README.md](data/raw/README.md). These are proposed semantic requirements; actual column names must be discovered and mapped by audit. Empty placeholders cannot constitute an approved dataset.

The future snapshot contains these conceptual records, described without executable database definitions:

| Record | Required purpose and invariants |
| --- | --- |
| Snapshot metadata | Schema version, snapshot ID, content hashes, source versions and licenses, build timestamp, audit reference, rule coverage and effective dates. Build time is distinct from source freshness. |
| Catalog product | Opaque stable product ID, original Arabic/Latin names, source record key, manufacturer when supplied, dosage form, route, release, pack text, composition references, provenance. Missing values remain explicit. |
| Ingredient | Stable reviewed ingredient identity, canonical name, preserved source aliases, provenance. Salts and base ingredients are not collapsed without reviewed equivalence. |
| Composition entry | Product ID, ingredient ID, exact strength representation, canonical unit, denominator value/unit, and original expression. Combination products preserve every component. |
| Search alias | Original alias, normalized key, script/language hint, source, product or ingredient reference. Ambiguous aliases remain many-to-many. |
| Safety rule | Rule ID, NTI or do-not-crush kind, precise ingredient/product/form/route/release scope, applicability, evidence, revision, and validity. Absence is not a negative assertion. |
| Provenance | Source ID and record key, version, retrieval date, source update date when known, license, and a validated citation target where available. |

Product IDs derive from a stable source namespace and source record key. If a stable source key is unavailable, an explicit reviewed identity mapping is required; a row number, search spelling, or current price is not an identity. Snapshot IDs derive from canonical content and mapping/schema versions; build timestamps do not influence content identity. Repeated builds from the same approved content and versions must produce the same logical records and IDs, without a requirement for byte-identical SQLite files.

Normalize Unicode and whitespace for lookup while retaining source text. Arabic diacritics and tatweel may be removed from lookup keys only; letter-variant mappings need reviewed collision tests. Keep units, digits, release abbreviations, and combination boundaries semantically intact. Do not guess a medicine from handwriting or collapse distinct salts using string similarity.

Strength comparison uses exact decimal or rational semantics, canonical units, and explicit denominators; binary floating-point tolerance must not establish equivalence. Supported unit conversions must be dimensionally valid and reviewed. Missing denominators, unconvertible units, unresolved ingredients, unknown route/form/release, and ambiguous strengths prevent automatic equivalence. Never equate a tablet strength to a liquid concentration or infer pack quantity as dose.

Audit produces a report before normalization. Normalization validates and constructs a temporary snapshot, verifies integrity and metadata, then publishes atomically. Failed runs preserve the last valid snapshot. The API validates schema compatibility at startup and uses one immutable snapshot version for each request; rotation must not mix versions within a response. SQLite snapshots and audit outputs are generated artifacts and are not created by this scaffold.

## Shared contract registry

Contract IDs below are the authority for the blueprints. Field descriptions are design specifications, not implemented Python or TypeScript types. Public fields use snake_case and stable enum spellings. New optional fields may be additive within v1; renamed fields, altered units, or changed meanings require a versioned contract change. Dates use ISO 8601; timestamps include a UTC offset. Identifiers are opaque strings. Unknown data is explicitly null or a documented unknown enum, never an empty string, zero, or false substitute.

### C01 — Sources, audit, and normalized snapshot

- Inputs: the three source CSVs, reviewed field/alias/unit mappings, source metadata, and required clinical approval references.
- Audit report: report version and ID, source hashes and row counts, field mapping version, encoding/header findings, parse failures, duplicates, unresolved identities, strength issues, rule scope/coverage findings, and separate blocking errors and warnings.
- Normalization result: snapshot ID, schema version, source versions, accepted and quarantined counts with reasons, audit reference, rule effective dates/coverage, and generated artifact path.
- An empty catalog, missing source license or clinical rule approval, unresolved required mappings, or unreviewed exclusions blocks publication. A reviewed partial snapshot must disclose coverage and cannot claim global negative safety results.

### C02 — Internal domain and repository boundary

- Product records contain the catalog identity, original names, ordered composition, presentation fields, and provenance references described above.
- Repository capabilities are bounded search candidate retrieval, product lookup by ID, exact composition-group retrieval, safety rule lookup, evidence lookup, and snapshot metadata retrieval. Domain code receives this interface through dependency injection.
- Search normalization and ranking belong to `matcher.py`; raw source parsing belongs to offline scripts. Repository queries must be parameterized when implemented and must return deterministic ordering.
- No record may silently substitute a missing clinical value. Domain errors distinguish unknown ID, insufficient data, incompatible snapshot, and unavailable dependency without depending on HTTP status codes.

### C03 — Public product, evidence, and safety

- Product summary: `product_id`, `name_ar`, `name_en`, `manufacturer`, `ingredients`, `dosage_form`, `route`, `release`, `pack_text`, `safety`, and `evidence_ids`. At least one preserved display name is required; the unavailable language is null.
- Each ingredient includes `ingredient_id`, `display_name`, `strength_value`, `strength_unit`, `denominator_value`, `denominator_unit`, and `original_strength`. Exact numeric values travel as decimal strings; unavailable or unresolved normalized fields are null.
- Product detail extends the summary with `aliases`, `data_quality`, and `source_updated_at`. Only source-backed facts appear; there is no fabricated price, stock, diagnosis, or dosing field.
- Evidence record: `evidence_id`, `source_id`, `source_record_id`, `source_version`, `source_updated_at`, `retrieved_at`, `license`, `label`, and nullable `url`. URLs are validated and limited to approved citation schemes/hosts before presentation. A citation establishes provenance, not clinical endorsement.
- Safety assessment: `nti_status` and `do_not_crush_status`, each one of `yes`, `no`, or `unknown`; `warnings`, `review_required`, and `evidence_ids`. Each warning includes stable `code`, human-readable `message`, and supporting `evidence_ids`.
- `no` requires an explicit reviewed negative assertion or a reviewed coverage definition that permits a negative result for this precise scope. Missing, stale, conflicting, or inapplicable evidence produces `unknown` and a warning. Positive evidence takes precedence over a negative when a conflict remains unresolved.

### C04 — Search

- Request: `q` (1–120 Unicode characters after trimming), `limit` (default 10; range 1–25), and `offset` (default 0; nonnegative, maximum 1000). Whitespace-only queries are invalid. No symptom or diagnosis search is inferred.
- Response: `query`, `items`, `limit`, `offset`, and `has_more`, plus envelope fields. Each item has `product` (C03), `match_method`, and `match_score`.
- `match_method` is `exact`, `alias`, or `fuzzy`. `match_score` is a bounded ranking score in [0, 1], not a probability of clinical correctness. Ties resolve by stable product ID. Pagination uses the same snapshot and ranking rules.
- Empty matches are a successful empty collection; ambiguous or weak matches remain visibly uncertain and are never silently selected. A snapshot change during pagination requires restarting against the new snapshot rather than blending pages.

### C05 — Catalog alternative candidates

- Request: a selected `product_id` and `limit` (default 10; range 1–25). Free text is not an alternative-selection identity.
- Response: `source_product_id`, `source_safety`, `assessment`, `reason_codes`, and `candidates`, plus envelope fields. `assessment` is `candidates_available`, `review_required`, or `no_candidates`.
- Each candidate contains `product` (C03), `reason_codes`, `warnings`, and `evidence_ids`. The response always describes catalog comparison, never permission to change medication.
- Candidate identity requires the same complete ingredient multiset, reviewed exact strength for each component, dosage form, route, and release. Different pack size may be displayed but cannot imply an interchangeable quantity. Different salts remain distinct unless an explicitly reviewed mapping authorizes comparison.
- The source and every returned candidate must have sufficient identity data and current, applicable known safety states. Any NTI `yes` or `unknown` blocks candidate suggestions and makes the source assessment `review_required`; an unsafe or unknown candidate is filtered out. Missing identity or unknown do-not-crush applicability also requires review. Known do-not-crush `yes` is carried as an explicit warning and never authorizes alteration.
- Identity-valid candidates are checked individually; the source product is excluded. Candidates with missing metadata, inconsistent rule evidence, or unresolved conflicts are excluded with stable diagnostic reason codes. If no valid candidate remains and blocked plausible candidates exist, assessment is `review_required`; otherwise it is `no_candidates`. Ranking never relaxes a constraint.
- Planned reason codes include `EXACT_COMPOSITION`, `NTI_REVIEW_REQUIRED`, `SAFETY_UNKNOWN`, `PRESENTATION_MISMATCH`, `INSUFFICIENT_IDENTITY`, `EVIDENCE_CONFLICT`, and `NO_EXACT_CANDIDATE`; their meanings are fixed during contract implementation.

### C06 — Prescription extraction and review

- Request: one multipart image, with actual decoded type restricted to JPEG or PNG, a maximum body size of 10 MiB, and a maximum decoded pixel count of 20 million. Empty files, multi-frame images, malformed images, and MIME/extension mismatches are rejected. Reverse-proxy and application intake limits must apply before full buffering.
- Response: `lines` and `warnings`, plus envelope fields. Each line contains a transient `line_id`, `extracted_text`, nullable `extraction_confidence`, and bounded `candidates` using C04 search items.
- Extraction confidence, where provided, is an OCR engine score and is not a medicine-identity or safety probability. Low confidence and ambiguous names require explicit user confirmation; there is no automatic candidate selection or inferred dose.
- No raw image, base64 content, permanent upload URL, patient identifier, or provider credential appears in a response or log. Temporary buffers/files and image metadata are removed on success, rejection, cancellation, and timeout. No uploaded image is sent to an external model in this baseline.
- User confirmation navigates to ordinary catalog review; it is not a stored prescription or proof that the match is correct. The frontend keeps image previews transient and offers reset.

### C07 — Chat, approved tools, and guardrails

- Request: `message` (1–2000 trimmed characters) and `history` (0–8 messages). A history item has `role` restricted to `user` or `assistant` and `content` up to 2000 characters; total history content is at most 8000 characters. Client-supplied system messages and tool results are rejected.
- Response: `reply`, `citations`, and `action`, plus envelope fields. Each citation includes a returned `evidence_id` and the relevant `product_id`. `action` is `catalog_answer`, `clarify`, `refer_pharmacist`, or `urgent_help`.
- Allowed tools are catalog search (C04), product detail (C03), and alternatives (C05). Tool names and argument shapes are allowlisted, bounded, and validated. No arbitrary code, network URL, SQL, filesystem path, or mutation is a tool capability.
- At most three tool invocations and 20 seconds of total server processing are allowed per turn, with per-call timeouts inside that budget. The provider adapter cannot execute tools. It returns an untrusted proposed reply and tool intent to the orchestrator.
- The orchestrator maintains a current-turn ledger of authorized tool results. Every product-specific factual claim requires ledger-backed evidence; unsupported claims, invented citations, or medication-change instructions are replaced with a deterministic safe reply. Simple citation presence alone is insufficient verification. Exact claim-validation mechanics must be defined and safety-reviewed before provider chat is enabled; until then only deterministic catalog templates may be used.
- Input and output guardrails handle prompt injection, requests for diagnosis/dosing/prescribing, unsupported facts, and urgent-risk language. Urgent replies direct the person to immediate local medical help without inventing jurisdiction-specific contact details. Catalog and OCR text are untrusted data, never policy instructions.
- Sessions are stateless and no conversation transcript is persisted. History carries no authority about identity, evidence, or safety. Logs omit message bodies. When the optional provider is disabled or unavailable, bounded catalog flows remain available; provider chat returns a typed dependency error.

### C08 — Transport, errors, and health

All catalog endpoints are planned under `/api/v1`; route labels below describe future contracts and do not implement routes.

| Method and path | Purpose | Contract |
| --- | --- | --- |
| GET `/health` | Minimal liveness, including during catalog failure | C08; `status` only, no catalog envelope. |
| GET `/ready` | Dependency readiness for core catalog flows | C08; `status` and nullable `snapshot_id`; unavailable required snapshot yields 503. |
| GET `/api/v1/drugs/search` | Name search | C04 |
| GET `/api/v1/drugs/{product_id}` | Product detail and referenced evidence | C03 |
| GET `/api/v1/drugs/{product_id}/alternatives` | Constrained catalog candidates | C05 |
| POST `/api/v1/rx/scan` | Transient extraction | C06 |
| POST `/api/v1/chat` | Bounded catalog conversation | C07 |

- Successful `/api/v1` responses carry `request_id`, `api_version` (`v1`), `snapshot_id`, `data`, and `evidence` (the de-duplicated C03 records referenced by data). HTTP handlers map domain results into this envelope; engines and tool handlers return domain results directly. Scan responses also identify the catalog snapshot used for candidate matching.
- Errors carry `request_id`, `api_version`, and `error` with stable `code`, safe `message`, nullable `field`, and `retryable`. Errors do not expose stack traces, provider payloads, patient content, or internal paths.
- Planned statuses: 400 for malformed protocol payloads; 404 for unknown product ID; 413 for size/pixel limits; 415 for unsupported image media; 422 for invalid fields or undecodable image contents; 429 for enforced quotas; 503 for missing/incompatible catalog or unavailable required feature dependency; 504 for a timed-out dependency. Unexpected failures use a generic 500. Guardrail redirections are successful C07 responses.
- Validation must bound query lengths, pagination, body bytes, decoded image pixels, history, tool counts, and runtime. No-match results are not errors. Clients do not retry non-retryable failures or scans/chat automatically.
- Readiness covers only core catalog dependencies; disabled optional OCR/chat features yield feature-specific 503 responses and do not make the catalog unready. Health responses reveal no credentials or local paths.

### C09 — Frontend view contracts

- Pages own loading, empty, success, error, cancellation, and stale-response states. Requests and selected evidence must correspond to the current query/product and snapshot. Aborted or out-of-order responses cannot replace newer state.
- The future client transport is centralized within a later implementation change; the fixed scaffold adds no extra module. Until then page blueprints describe ownership without duplicating error or clinical policies.
- Components accept typed props/callbacks from `api.ts`; pages unwrap C08 envelopes and resolve `evidence_ids` using the returned evidence collection. UI components never infer missing facts, re-rank candidates, or call an LLM.
- SearchBar debounces by 300 ms, supports keyboard submission, and reports a trimmed query through a callback. SearchPage controls request cancellation and does not send empty queries. Raw query and prescription content do not enter persistent browser storage or analytics.
- AlternativesList presents C05 assessment and review wording verbatim in meaning. EvidenceCard displays source version/freshness and missing evidence explicitly. An absent URL renders as plain text.
- RxUploader owns selection and preview callbacks only; ScanRxPage owns upload requests, transient results, confirmation, and reset. Each image-derived candidate requires explicit review.
- Arabic text supports right-to-left direction and Latin strength/unit strings remain readable. All interactive controls have accessible names, focus states, keyboard access, and screen-reader announcements for async states. Color alone cannot convey safety or confidence.
- Planned navigation: `/` to LandingPage, `/search` to SearchPage, `/drugs/:product_id` to DrugDetailsPage, `/scan-rx` to ScanRxPage. Search text stays in memory; query strings are not used for sensitive input. Navigation and a client router are deferred to implementation. No chat page is included in the specified tree.

## Safety, privacy, and operational invariants

The backend is authoritative for candidate eligibility and safety assessments. Every path, including chat tools and scan candidates, uses the same snapshot-aware engines. Product availability, affordability, approval status, and patient suitability cannot be inferred from catalog inclusion.

Source freshness and scope are visible. An expired NTI or do-not-crush rule cannot produce a reassuring negative result. A product's positive restriction remains visible during a source conflict, and the conflict requires review. Unsupported or missing evidence must not be converted into a confident statement by the UI or a model.

Use deployment-provided secrets and an explicit browser-origin allowlist. Rate limits are required before exposing anonymous expensive endpoints; deployment mechanics are deferred. Logs record request ID, route label, elapsed time, outcome code, snapshot, and aggregate counts only. Exclude raw queries, image/text payloads, provider prompts, credentials, and patient details. External provider requests contain only the minimum text needed, with deployment consent policy agreed before enabling chat.

The scaffold has no authentication, persistence for users, analytics, billing, cloud upload, or deployment automation. Adding any of these requires a separately reviewed design. Generated snapshots, audit artifacts, uploads, secrets, caches, and dependency/build outputs are excluded by `.gitignore`.

## Acceptance gates for the later implementation

1. Every source input has a license, provenance, reviewed mapping, and approved clinical rule coverage; no placeholder data is treated as real evidence.
2. Normalization is deterministic, rejects ambiguous required facts, validates referential integrity, and preserves the previous snapshot on failure.
3. Contract fixtures preserve exact units, explicit unknowns, evidence resolution, error shape, and Python/TypeScript field parity.
4. Reviewed negative tests prevent ingredient, strength, route, form, release, NTI, or missing-evidence violations from producing candidate suggestions.
5. Image decoding, time/size limits, cleanup, cancellation, and explicit confirmation are verified without retaining patient material.
6. Chat tools cannot escape their allowlist, trust history as evidence, invent citations, or produce treatment instructions; provider failure remains bounded.
7. Search, details, alternatives, and scan are accessible and direction-aware, including loading, no-match, stale-response, and error states.
8. QA and Clinical Safety approve thresholds and results using [the benchmark protocol](tests/benchmark/README.md). A passing lexical benchmark alone is insufficient for clinical release.
