# Decisions (ADRs)

## ADR-1: The LLM never decides anything medical
Prices, equivalence, grades, safety flags, red-flag handling and exclusion rules come from code and
reviewed data. Chat pipeline: gate -> router -> engines -> composer -> verifier -> fixed disclaimer.
The composer is extractive by default. The optional provider may return only a
permutation of all supplied fact IDs. Every displayed sentence is then copied
from local facts; missing/duplicate/foreign IDs or extra output cause extractive
fallback. Number/Latin checks remain a second check, not proof that an arbitrary
Arabic medical paraphrase is grounded.

## ADR-2: The LLM never receives the health profile
Only facts about drugs and fixed texts go to a composer. Triage decisions are made by
`chat/triage/fsm.py`, a pure function.

## ADR-3: Profile is local-first, the server is stateless
The client keeps `state` (symptom + yes/no/unknown answers) while a triage question is active and sends it with those requests. The
server stores and logs nothing. Sending it per request is still processing under Egypt's Law 151/2020
(health data is sensitive; cross-border transfer needs a license). Options: (a) lawyer-confirmed
stateless processing in Egypt, (b) port `fsm.py` + reviewed rules to the client so the profile never
leaves the device. Decide before public launch. Profile rules: structured facts only, explicit
confirmation of anything parsed from free text, re-confirm critical facts every session.

### December 2026 implementation update

The optional browser profile requires an unchecked opt-in to persist and separate
confirmation for each conversation. Only four yes/no/unknown fields are stored;
there are no names, free-text medical details, messages, or triage answers. The
versioned profile expires after thirty days and deletion affects its own key only.
The API accepts optional `health_profile` per request, applies it to compatible
reviewed global gates ephemerally, and does not copy it into returned `state.answers`.
Unknown stored facts do not answer questions; risky/conflicting explicit answers
cannot be overwritten by reassuring stored facts. Red flags always remain first.
The LLM never receives the profile, triage answers, raw question, or transcript.
See `CHAT_RAG_HANDOFF_AR.md` for consent, deletion, and provider behavior.

After a terminal triage response, the client clears active state. Only catalog
IDs from the last recommendation remain as optional `recommended_drug_ids` for
follow-up identity resolution. After an explicit drug-name turn, the client may
also retain its returned IDs as `last_mentioned_drug_ids` so a later pronoun
refers to that named drug. These hints are separate from screening facts; new
symptom episodes always start with empty answers. All session context is
cleared when starting a new conversation.

## ADR-4: Reviewed content only
Triage questions, red flags, rules and symptoms load only with `review.reviewed_by` and
`review.reviewed_at`. Candidates must be in the EDA OTC list. The app refuses to start in production
with unreviewed content.

## ADR-5: Fail closed
`unknown` never makes anything safer: unknown red flag -> hand-off; unknown required fact -> the
candidate is excluded. Insufficient data is a result (`INSUFFICIENT_DATA`), never an empty list.

## ADR-6: Prices
Comparison is per unit (`compare_price_egp`), only when both prices are fresh, present and share the
same basis. Otherwise the API returns `price_note` and no saving. (In the November 2026 data about
73% of medicine prices are stale.) A missing price is `null`, never 0.

## ADR-7: Ids
Source `product_id` is a hex hash. Public `id` = first 13 hex digits as an integer (52 bits, safe in
JavaScript). The loader fails loudly on collisions. `product_id` is kept for traceability.

## ADR-8: Excluded rows
`dawai_excluded.csv` rows load with `in_core=false`: searchable and viewable, never graded or
suggested (PRD SYS-03).

## ADR-9: The EDA OTC list is product-level, with age limits
The official list (June 2026) is a table of trade name, active ingredient(s), dosage form, strength
and approved indication/age ("adults >= 18", "children >= 12", "as in insert leaflet"...). So "OTC"
is a property of a product (ingredient + form + strength + minimum age), not of an ingredient. The
triage whitelist and the minimum-age gate must be built from the parsed list, not from ingredient keys
alone. Source and plan: docs/DATA_SOURCES.md.

## ADR-10: RAG only over reviewed cards, never over dosing
See docs/RAG.md. Dose-like text cannot enter the index; unavailable evidence means "ask the pharmacist".

## ADR-11: Product-level OTC whitelist and product-level Do Not Crush links
The OTC list is parsed into product rows (docs/DATA_SOURCES.md) and linked to dataset products by brand +
ingredient + strength + form. Symptom mode (adults only in v1) may name only linked products whose row
is adult-approved with min age <= 18, and not sex/weight/duration restricted unless reviewed. Unlinked
OTC rows are never suggested. Do Not Crush candidates are product links (the dataset has no enteric/delayed
form value), reviewed per ingredient; the flag text stays fixed and written by the team.

## Contract changes vs PRD v0.2 (merge into v0.3)
- `DrugSummary`: + `price_updated_at`, `price_stale`, `in_core`; `manufacturer` nullable.
- `AlternativeItem`: + `compare_basis`, `compare_price_egp`, `price_note`; `is_cheaper` nullable;
  differences are per unit.
- `AlternativesResponse`: + `insufficient_reason`.
- `POST /chat`: stateless. `conversation_id` removed; request `state`, response `state`,
  `next_question`, `refused`, `refusal_reason`, `drug_ids`.
- `ChatResponse.sources` added (name, reviewed_by, reviewed_at) for RAG answers.
- `GET /drugs/{id}` added. `POST /rx/extract` reserved (501).

## Production to-do (not done yet)
Alembic migrations (the app only auto-creates tables outside production), Redis or gateway rate
limiting, secrets manager, structured logs without message content, backups, TLS and CORS review,
a real vision/LLM provider decision after legal review, embeddings + pgvector for knowledge cards.
