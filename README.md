# Dawai (WIN)

Patient-facing web app for the Egyptian drug market: search (Arabic/English, typo tolerant), price,
same-medicine alternatives with match grades, safety notes, and a guarded chat assistant.
Spec: `docs/PRD.md`. Decisions: `docs/DECISIONS.md`. Safety and release gates: `docs/SAFETY.md`.

**Golden rule:** facts come from the database and reviewed content through deterministic code.
An LLM, if used at all, only phrases results and never decides prices, equivalence or safety.

## Layout

```
backend/    FastAPI + SQLAlchemy + RapidFuzz   (app/engines, app/chat, app/api, scripts, tests)
frontend/   React + TypeScript + Tailwind      (Vite)
data/       raw CSVs (git-ignored), safety CSVs, triage YAML, knowledge cards
docs/       PRD pointer, decisions (ADRs), safety policy
scripts/    PowerShell helpers
```

## Run it (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item ..\.env.example .env
python -m scripts.load_data --core ../data/raw/dawai_core.csv --excluded ../data/raw/dawai_excluded.csv --safety-dir ../data/safety --version 2026-11-28
pytest
uvicorn app.main:app --reload          # http://localhost:8000/docs
```

```powershell
cd frontend
npm install
npm run dev                            # http://localhost:5173
```

Or: `.\scripts\dev.ps1 -Task setup|load|test|run`. Show the structure: `.\scripts\tree.ps1`.

## What works now

- `GET /api/v1/health`, `/drugs/search`, `/drugs/{id}`, `/drugs/{id}/alternatives` (grades A-D)
- `POST /api/v1/chat`: drug info, alternatives, refusals/escalation, symptom flow (needs reviewed content)
- RAG over reviewed knowledge cards (`docs/RAG.md`): `python -m scripts.build_index`
- `POST /api/v1/rx/extract`: reserved, returns 501
- Tests: normalization, matcher, grading, guardrails, verifier, triage state machine, API contract

## What is intentionally empty

`data/safety/*.csv` and `data/triage/*.yaml` ship empty. They must be filled from the EDA lists and
signed off by a pharmacist. Unreviewed entries are never loaded in production.
