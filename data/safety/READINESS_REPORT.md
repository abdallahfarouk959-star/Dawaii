# Development end-to-end readiness report

Date: 2026-12-01. Branch: rag. Environment: D:/Coding/Dawaii/.venv only.

## Result and scope

Development catalog/chat transport and real-database smoke checks passed. This is not a production or clinical-release approval. All approval metadata below is attributed to the user's explicit confirmation that pharmacist review was actually completed for eligible rows; automated validation did not invent that clinical sign-off.

No frontend files, shared settings/routes/schemas, database/model code, or other protected core files were changed. The only protected-core exception was the explicitly approved matcher.py repair and its test_matcher.py regressions. No staging, commit, or push was performed in this readiness run.

## Reviewed safety publication

Reviewed rows carry verification_status=PHARMACIST_REVIEWED, reviewed_by=Ahmed Mostafa, reviewed_at=2026-12-01. Pending rows remain PRELIMINARY with empty reviewer/date and explicit review reasons. Original draft and raw inputs were preserved.

| File | All rows | Reviewed | Pending |
| --- | ---: | ---: | ---: |
| [otc_products.csv](otc_products.csv) | 268 | 203 | 65 |
| [otc_db_matches.csv](otc_db_matches.csv) | 259 | 46 | 213 |
| [do_not_crush.csv](do_not_crush.csv) | 19 | 19 | 0 |
| [nti_substances.csv](nti_substances.csv) | 2 | 2 | 0 |
| [high_alert_community.csv](high_alert_community.csv) | 40 | 31 | 9 |
| [do_not_crush_pending_review.csv](do_not_crush_pending_review.csv) | 162 | 0 | 162 |
| [nti_substances_pending_review.csv](nti_substances_pending_review.csv) | 38 | 0 | 38 |

- OTC product review covers 203 source rows, including 16 pediatric-only records. This does not authorize adult symptom recommendations. The flagged duplicate source row 182 cannot shadow canonical row 175.
- Reviewed OTC links cover 46 link records, 45 catalog products and 38 OTC parents. Validation rejects weak/fuzzy ingredient matches, unsupported strength bases/denominators, cross-form mappings, release incompatibility, active conflicts and stale draft catalog attributes. See [otc_validation.json](otc_validation.json) for every row decision.
- Only 87 reviewed source rows and 23 reviewed links pass the additional adult metadata screen. Runtime symptom eligibility remains false for all rows: reviewed questions/red flags/rules are absent, and the ingredient-only whitelist was not broadened.
- DNC publication is deliberately limited to 19 unique EXTENDED/TABLET rules from 20 source records, with both Salbutamol references retained under one rule. The 162 unselected records and capsule alternatives in partly used records remain explicitly deferred. See [do_not_crush_review_audit.csv](do_not_crush_review_audit.csv).
- The DNC wording is copied verbatim from an existing team-authored template. No new medicine-specific warning prose was generated.
- NTI publication is limited to warfarin and levothyroxine, explicitly identified as NTI examples in the official EDA source, physical PDF page 9 / printed page 8. The other 38 raw NTI records remain pending a specific source check.
- High Alert is kept separate from NTI. Its reviewed named-drug records are informational; the 9 class-level rows remain pending. The current model/importer has no HIGH_ALERT flag type.
- The strict existing safety importer reads only nti_substances.csv and do_not_crush.csv here: exactly 21 reviewed flags, no warnings. It does not import OTC or High Alert reference lists. Reviewer names stay in the CSV/audit because the current safety model does not store reviewed_by.

## Local database build

The actual Settings target is data/dawai.db. The older tracked backend/dawai.db was left unchanged.

Official existing builder, run from backend with the root environment:

```powershell
& ..\.venv\Scripts\python.exe -B -m scripts.normalize_db --input ..\data\processed --out ..\data\dawai.db --version 2026-12-01-dev --safety-dir ..\data\safety
```

The existing atomic builder completed successfully. No source data freshness date was fabricated from the review/build date; dataset_meta.data_updated_at remains null.

- `drugs_normalized`: **30,401**
- `patient_safety_flags`: **21**
- `drug_ingredients`: **70,005**
- `drug_therapeutic_uses`: **14,547**
- `drug_interactions`: **0**
- `drugs_fts`: **30,401**
- `core`: **25,995**
- `excluded`: **4,406**

Schema version 2; PRAGMA integrity_check=ok. There were zero skipped duplicates and zero dropped rows. Runtime connections are query-only, and the database SHA-256 stayed identical across smoke requests. The generated DB is gitignored and local. Zero loaded interactions means no interaction dataset was supplied in this build, not evidence of no clinical interactions.

## Verification

- Full regression suite: **318 passed, 0 failed** (311 original cases + 7 approved matcher regressions).
- One pre-existing Starlette/httpx deprecation warning.
- API type parity: **types in sync**.
- Real default database, application lifespan enabled, no fixture/dependency overrides and no demo/mock replies.
- Existing exact Panadol query resolves to requested product ID 854158620953339 for both DRUG_INFO and ALTERNATIVES, HTTP 200.
- Bare-brand ambiguity requests clarification as SEARCH, HTTP 200.
- A distinct unique-brand positive control confirms ordinary information and alternatives flows, HTTP 200.
- The frontend example requests and symptom request return valid success envelopes and CORS headers, HTTP 200.
- Symptom guidance deliberately returns refused=true / SYMPTOM_UNAVAILABLE without invented questions or products.
- Real NTI and DNC flags are visible as PHARMACIST_REVIEWED on actual catalog products.
- Missing bodies and extra request fields return 422 VALIDATION_ERROR envelopes.
- Reviewed knowledge cards are absent: knowledge-card questions fail closed with the existing unavailable reply and empty sources.

Complete synthetic requests, responses, database metadata, and the original/resolved matcher defect are recorded in [readiness_smoke.json](readiness_smoke.json).

## Code repairs

1. With explicit approval, matcher.py now prioritizes complete exact names, caps brand-token and non-exact bare-brand scores below confidence, and preserves complete-name score 100 and multi-token prefix score 95. Seven behavioral regressions reproduce the prior bug and pass after repair.
2. Within the owned chat scope, tied top matches request clarification. Unreviewed usage_ar catalog text is no longer emitted as clinical chat content; a uses question without a reviewed card returns the existing unavailable message.

## Frontend findings: proposals only, not applied

The JSON request/response contract is compatible. ChatPage and ChatWidget use the same ChatContext/ChatPanel. See [frontend_chat_audit.json](frontend_chat_audit.json) for file hashes and precise references.

1. **Sources not rendered** -- frontend/src/components/ChatPanel.tsx:279-282. Add an escaped text list under sourced answers using source.name, reviewed_by and reviewed_at when sources is nonempty. No API change is needed.
2. **Retry after question failure** -- ChatContext.tsx:146-169 and ChatPanel.tsx:143-145,254. Return an explicit request outcome, track the active unanswered question, and allow retry after failure. Delaying answeredQuestionId alone is insufficient because !isLatestMessage also disables the old question after appending the user message.
3. **Hardcoded telephone links** -- ChatPanel.tsx:175-212. Use reviewed deployment configuration aligned with the backend emergency setting; hide unconfigured links. Do not parse telephone numbers from medical answer text. Code literals were inspected, not independently endorsed as current clinical contacts.
4. **Demo fallback** -- dawaiApi.ts:103-123,333-342. Network/legacy501 fallback can produce a labeled local demo answer. Consider an explicit production-disabled demo setting. These smoke tests did not use that fallback.

Each proposed frontend edit requires separate owner approval. None was applied.

## Remaining release gates

Real reviewed knowledge cards and triage clinical content are absent; pending safety rows and unrepresentable formulation scopes remain. Product-level OTC references are prepared but have not been converted into an unsafe ingredient-only runtime whitelist. Production release additionally needs completion of the repository's existing clinical/legal/operational gates. Development HTTP success is not a clinical completeness claim.
