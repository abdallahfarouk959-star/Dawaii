# Dawai (دوائي)

Dawai is a proposed Egyptian medicine catalog and information assistant. It will help people find catalog entries, compare carefully constrained alternative products, inspect supporting evidence, and review possible medicine names extracted from prescription images. Catalog matches and extracted text require human verification; the product does not prescribe or determine a patient's treatment.

This repository is an architecture scaffold. Every Python, TypeScript, and TSX file contains only its architectural blueprint. The dataset placeholders are empty, dependencies are commented, and there is no runnable application, installed dependency set, migration, or build configuration. No clinical dataset or clinical validation is supplied.

## Start here

1. Read [ARCHITECTURE.md](ARCHITECTURE.md) for boundaries, decisions, data semantics, and the shared contract registry.
2. Read [TEAM_OWNERSHIP.md](TEAM_OWNERSHIP.md) for file ownership, review responsibilities, and implementation order.
3. Read [data/raw/README.md](data/raw/README.md) before supplying licensed and attributable datasets.
4. **للفريق بالكامل (الباك اند / الفرونت اند / الداتا / الـ RAG):** اقرأ الدليل العربي الكامل في [scripts/dwaprices/README.md](scripts/dwaprices/README.md) و[data/DATA_MANAGEMENT_GUIDE.md](data/DATA_MANAGEMENT_GUIDE.md) وشغّل `python scripts/dwaprices/unpack_data.py --force` لفك قاعدة البيانات الموحّدة (`data/dawai.db`) وملف الـ RAG الموحّد (`data/processed/rag_documents.jsonl`) فورًا.
5. Read the blueprint in each assigned source file before implementing it.
6. Agree on the contract and clinical review questions below before replacing blueprints with implementation.

## Directory map

| Path | Purpose |
| --- | --- |
| `data/raw/` | Empty source dataset placeholders and intake expectations. |
| `scripts/` | Offline source audit and deterministic catalog normalization blueprints. |
| `backend/app/` | Future API composition, persistence boundary, and public schemas. |
| `backend/app/engines/` | Deterministic matching, substitution, safety, and prescription extraction boundaries. |
| `backend/app/chat/` | Bounded conversation orchestration, catalog tools, provider adapter, and guardrails. |
| `tests/` | Future behavioral specifications for the highest risk decisions. |
| `tests/benchmark/` | Evaluation protocol; no patient images or benchmark corpus supplied. |
| `frontend/src/types/` | Future TypeScript representation of the public contracts. |
| `frontend/src/components/` | Reusable presentation and explicit user actions. |
| `frontend/src/pages/` | Screen orchestration and request lifecycle ownership. |

The requested tree intentionally has no package manifest, application bootstrap, frontend entry point, test runner configuration, or deployment files. Those belong to a later implementation phase.

## Planned capabilities

- Search Arabic and Latin product names while preserving original display names and evidence.
- Show product composition, presentation, source freshness, and safety information with explicit unknown states.
- Return same-composition catalog candidates only when ingredient, strength, form, route, and release constraints can be assessed.
- Extract possible prescription text locally into a user confirmation workflow.
- Answer bounded catalog questions through approved tools and cite the returned catalog evidence.

The initial scope excludes patient-specific prescribing, dosing, diagnosis, treatment changes, cross-class substitutions, purchasing, and promises of availability. Narrow therapeutic index (NTI) medicines require pharmacist review and do not receive automatic alternative suggestions. Do-not-crush information never implies permission to split, dissolve, or alter a product.

## Implementation sequence

1. Data Engineering and Clinical Safety approve source rights, field mappings, provenance, NTI coverage, and rule applicability.
2. Backend/API and Frontend agree on the versioned contracts and create fixtures from reviewed, non-sensitive examples.
3. Data Engineering implements auditing and deterministic normalization into a validated catalog snapshot.
4. Backend and Search implement read-only lookup, detail, safety, and constrained candidate generation.
5. Frontend implements catalog search, detail, evidence, and alternative review flows.
6. Vision implements temporary local extraction and user confirmation; Conversational AI adds bounded, cited catalog chat.
7. QA runs the documented safety gates and benchmark protocol before any deployment work.

There are deliberately no installation or launch commands at this stage. [backend/requirements.txt](backend/requirements.txt) records dependency candidates for later review, and [.env.example](.env.example) describes proposed settings without enabling them.

## Questions to resolve before implementation

- Which Egyptian catalog source, redistribution license, update cadence, and source-specific field mapping are approved?
- Which qualified reviewers own the authoritative NTI list, do-not-crush rules, and their applicability boundaries?
- Which Arabic spelling variants, dosage forms, routes, and release terms have validated mappings?
- Which local OCR engine and optional language-model provider meet the deployment's language, privacy, and cost requirements?
- Which benchmark thresholds, retention policy, and product wording have clinical and product approval?

Architecture defaults below are planning decisions, not claims of clinical completeness or production readiness.
