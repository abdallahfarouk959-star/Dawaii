# Team ownership and handoffs

Owners below are accountable roles, not assignments to named people. Assign individuals before implementation. Every source blueprint lists one accountable owner; supporting reviewers do not transfer responsibility. Clinical Safety is a required review role for medication facts and user-facing safety wording, regardless of implementation ownership.

| Role | Accountable scope | Required collaborators |
| --- | --- | --- |
| Architecture | Shared contracts, dependency direction, integration decisions, repository boundaries | All domain owners |
| Data Engineering | Source intake, audit, normalization, snapshot publication, provenance | Clinical Safety, Backend/API, QA |
| Backend/API | HTTP boundary, public schemas, read-only repository lifecycle, persistence mappings | Data Engineering, Search and Substitution, Frontend |
| Search and Substitution | Deterministic matching, exact comparison, stable ranking | Clinical Safety, Data Engineering, QA |
| Clinical Safety | NTI/do-not-crush policy, evidence scope, unknown/conflict behavior, guardrail policy | Search and Substitution, Conversational AI, QA |
| Vision | Local extraction adapter, upload decoding, transient artifact cleanup | Backend/API, Frontend, Clinical Safety |
| Conversational AI | Bounded orchestration, approved tool adapter, optional provider integration | Backend/API, Clinical Safety, QA |
| Frontend | API representations, page request lifecycles, reusable accessible presentation | Backend/API, Clinical Safety, Vision |
| QA | Behavioral tests, fixtures, benchmarks, release evidence | Every implementation owner; Clinical Safety approves clinical labels |

## File ownership map

| Files | Accountable owner | Review focus |
| --- | --- | --- |
| `README.md`, `ARCHITECTURE.md`, `TEAM_OWNERSHIP.md` | Architecture | Scope, contract consistency, implementation order. |
| `.gitignore`, `.env.example`, `backend/requirements.txt` | Backend/API | Artifact hygiene, documented settings, dependency selection. |
| `data/raw/README.md`, `data/raw/eg_drugs.csv` | Data Engineering | Licensing, source mapping, completeness, versioning. |
| `data/raw/nti_substances.csv`, `data/raw/ismp_do_not_crush.csv` | Clinical Safety | Qualified source review, applicability, revision dates, coverage. |
| `scripts/audit_raw_data.py`, `scripts/normalize_db.py` | Data Engineering | C01 blockers, deterministic identity, atomic snapshot publication. |
| `backend/app/__init__.py`, `main.py`, `database.py`, `models.py`, `schemas.py` | Backend/API | Side-effect-free imports, C02/C03/C08 boundaries, no request writes. |
| `backend/app/engines/__init__.py`, `matcher.py`, `substitute.py` | Search and Substitution | C02/C04/C05 deterministic behavior and invariants. |
| `backend/app/engines/safety.py` | Clinical Safety | C03/C05 evidence precedence, explicit unknowns, scoped rules. |
| `backend/app/engines/vision.py` | Vision | C06 local extraction, resource limits, uncertainty, cleanup. |
| `backend/app/chat/__init__.py`, `router.py`, `tools.py`, `llm.py` | Conversational AI | C07 allowlist, budgets, evidence ledger, provider isolation. |
| `backend/app/chat/guardrails.py` | Clinical Safety | C07 injection resistance, clinical scope, output verification. |
| `tests/__init__.py`, `test_normalizer.py`, `test_matcher.py`, `test_substitute.py`, `test_chat_guardrails.py`, `tests/benchmark/README.md` | QA | Outcome-based fixtures, regression coverage, trustworthy evaluation. |
| `frontend/src/types/api.ts` | Frontend | C03–C09 parity with `schemas.py`; Backend/API co-review required. |
| All six files in `frontend/src/components/` | Frontend | Accessible typed presentation, no clinical inference or HTTP ownership. |
| All four files in `frontend/src/pages/` | Frontend | State, cancellation, evidence resolution, transient prescription review. |

Backend `app/` file names in the table are relative to `backend/app/`. Each owner remains responsible for keeping its blueprint current when contracts change.

## Shared review rules

- Architecture approves cross-layer dependency or contract changes. Backend/API and Frontend jointly review wire fields, enum spellings, units, nullable values, and error behavior.
- Data Engineering and Clinical Safety jointly approve source mappings, ingredient equivalence, form/route/release vocabularies, safety rule scope, and stale-data semantics.
- Clinical Safety reviews substitution exclusions, unknown-state wording, OCR confirmation wording, guardrail responses, and benchmark truth labels before release.
- QA accepts behavior against reviewed fixtures and records failures. Owners fix their layer rather than teaching tests to accept unsafe outcomes.
- Future dependency versions, environment parsing, frontend tooling, test configuration, and deployment are implementation decisions; this scaffold deliberately contains none of their executable definitions.

## Ordered work packages

1. **Architecture + all owners:** confirm C01–C09, assign people, resolve the questions in README, and record approved defaults.
2. **Data Engineering + Clinical Safety:** acquire permitted sources, audit headers/quality, define canonical identity and rule coverage, and approve synthetic reference cases.
3. **Backend/API + Frontend + QA:** establish public schema fixtures and versioning checks before independent client/server implementation.
4. **Data Engineering + Backend/API:** implement source auditing, atomic normalization, read-only repository access, and snapshot compatibility checks.
5. **Search and Substitution + Clinical Safety:** implement matching, safety, and constrained alternatives; pass negative clinical cases before UI integration.
6. **Frontend + Backend/API:** integrate landing, search, detail, evidence, and alternative assessment states with cancellation and accessibility checks.
7. **Vision + Frontend:** integrate bounded local extraction and explicit review. Verify cleanup and failure handling using synthetic images.
8. **Conversational AI + Clinical Safety:** implement the tool boundary and deterministic replies first; enable an optional provider only after claim-validation mechanics pass review.
9. **QA + Clinical Safety + Architecture:** execute benchmark gates, record source/snapshot versions and known limitations, and approve any later deployment proposal.

## Definition of an implementation handoff

A completed file delivers its stated contract, the relevant negative/error states, source/evidence propagation, and required behavioral checks. It includes any contract/documentation updates and does not silently broaden scope. A completed layer can be tested through its boundary without live external providers or patient data.

At this scaffold stage, completion means the exact requested tree exists, every source file contains only its structured documentation block, all three CSV placeholders are empty, requirements are comment-only, and no runtime/build artifacts have been added.
