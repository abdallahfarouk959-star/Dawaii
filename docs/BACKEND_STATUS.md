# Dawai Backend Status & Hand-off Report

**Date:** 2026-11-29
**Branch:** `feat/backend-core` (cut from `backend` at `2722895f75b9095a6b99b2217b51abcb66a65574`)
**Scope Completed:** Tasks **T0 through T11** (Layer 2 Gateway + Layer 4 Data)
**Runtime / Tooling:** Windows, PowerShell 5, Python `3.10.6` (`backend/.venv`)

> [!IMPORTANT]
> No `git push`, `merge`, `reset`, or pull request has been performed. This branch is ready for review and approval by شكشك.

---

## 1. Synced Dataset Provenance (T0)

- Ancestor check: `git merge-base --is-ancestor 5b605d6 origin/dev` → **exit code `0`**
- Synced `data/processed/dawai_core.csv` commit SHA: **`5b605d689da0c4b5b83cae0be2d423c9a63a2c83`**
- Synced `data/processed/dawai_excluded.csv` commit SHA: **`5b605d689da0c4b5b83cae0be2d423c9a63a2c83`**
- Verbatim file counts: `25,285` core rows (`18,905` R2 image URLs) + `5,116` excluded rows (`4,110` R2 image URLs) = `30,401` rows and `23,015` Cloudflare R2 image URLs (`pub-843223ddc562452ba36cfb7886363622.r2.dev`).

---

## 2. Real-Data `normalize_db` Build Audit (T5)

Command run from `backend/`:
```powershell
python -m scripts.normalize_db --input ..\data\processed --out ..\data\dawai.db --version 2026-11-28 --data-updated-at 2026-11-28
```

| Metric | Value |
| --- | --- |
| Exit code | `0` |
| Safety warning | `WARNING: no safety flags loaded. Do not launch publicly like this.` |
| Total drugs | `30,401` |
| Core drugs (`in_core=True`) | `25,285` |
| Excluded drugs (`in_core=False`) | `5,116` |
| Missing price (`price_egp IS NULL`) | `127` |
| No `equivalence_key` | `22,210` |
| Stale prices (`price_stale=True`) | `20,392` |
| Safety flags | `0` |
| Duplicates skipped | `0` |
| Dropped by reason | `{}` (`0` rows dropped) |
| `dataset_meta.schema_version` | `1` |
| `dataset_meta.source_files` | `dawai_core.csv,dawai_excluded.csv` |
| `dataset_meta.source_sha256` | `833e2b8e265d669645740f448bfcfa8c781f45f4aa8cbf8937b4b5e7983b41b5` |
| Build elapsed | `19.08s` |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA journal_mode` | `delete` (`-wal` exists: `False`, `-shm` exists: `False`) |

---

## 3. Automated Test & Security Verification (T9 / T11)

All commands executed from `D:\hacthone\Dawaii\backend` using `backend/.venv`:

| Check | Command | Result | Exit Code |
| --- | --- | --- | --- |
| Unit, API, DB, Normalizer & Security Tests | `pytest -v` | **95 passed**, 1 Starlette `httpx`/`httpx2` deprecation warning (`3.56s`) | `0` |
| Lint (`py310` target) | `ruff check .` | **All checks passed!** | `0` |
| Static security scan | `bandit -q -r app scripts -ll` | **0 findings** | `0` |
| Dependency vulnerability audit | `pip-audit -r requirements.txt` | **No known vulnerabilities found** | `0` |
| Suppression comment audit | scan for `noqa` / `nosec` / `type: ignore` | **0 matches** in `backend/app`, `backend/scripts`, `backend/tests` | `0` |

### Per-File `pytest` Breakdown (95 tests)

- `tests/test_api.py`: `9` passed
- `tests/test_config.py`: `12` passed
- `tests/test_database.py`: `12` passed
- `tests/test_matcher.py`: `5` passed
- `tests/test_models.py`: `7` passed
- `tests/test_normalizer.py`: `11` passed
- `tests/test_schemas.py`: `6` passed
- `tests/test_security.py`: `21` passed (covers all 16 items of `SECURITY_RULES.md` §12, plus 413/429 CORS origin headers and full `image_url` allowlist/rejection behavior)
- `tests/test_substitute.py`: `8` passed
- `tests/test_text_norm.py`: `4` passed

---

## 4. Real-DB Smoke & Local Search Latency Checks (`data/dawai.db`)

Verified via FastAPI `TestClient` with full ASGI middleware stack against read-only `data/dawai.db` (`30,401` rows) after cross-script fuzzy optimization, N+1 safety-flag batching (`get_flags_batch`), and SQLite read-cache tuning (`PRAGMA cache_size=-16000`):

- `GET /api/v1/health` → `200 OK`, `{"status": "ok", "database": true, "drug_count": 30401, "data_version": "2026-11-28", "data_source": "dwaprices + egyptian_drugs (merged)", "data_updated_at": "2026-11-28"}`.
- `DAWAI_EXPOSE_IMAGE_URLS=true` (default) returns verified Cloudflare R2 HTTPS URLs across **search**, **detail**, and **alternatives** cards (e.g. `concor 5 mg 30 f.c. tabs` → `https://pub-843223ddc562452ba36cfb7886363622.r2.dev/drugs/concor-5-mg-30-f-c-tabs.webp`; `bisoprol 5 mg 20 f.c. tab` → `https://pub-843223ddc562452ba36cfb7886363622.r2.dev/drugs/bisoprol-5-mg-20-f-c-tab.webp`). Setting `DAWAI_EXPOSE_IMAGE_URLS=false` returns `null` everywhere.
- `GET /api/v1/drugs/407939632130426/alternatives` → `200 OK`, **88.8 ms median** (min `84.1 ms`, 5 runs), `10` Grade A equivalents, `10` Grade B/C related options, `20` Grade D therapeutic alternatives, disclaimer present.

### Local Search Latency (`< 300 ms` Target, Full HTTP `limit=10`, 5 Runs)

| Query | HTTP `limit=10` Median (ms) | Min / Max (ms) | Top Result (`match_score`) | Under 300 ms? |
| --- | --- | --- | --- | --- |
| `كونكور` | `163.5` | `157.4` / `231.4` | `concor 5 mg 30 f.c. tabs` (`100.0`) | Yes |
| `concor` | `135.7` | `125.4` / `173.3` | `concor 5 mg 30 f.c. tabs` (`100.0`) | Yes |
| `pandol` | `162.1` | `155.0` / `174.3` | `panadol joint 24 er tabs` (`92.3`) | Yes |
| `agmentin` | `136.9` | `126.0` / `145.5` | `augmentin 375 mg 10 tab` (`94.1`) | Yes |

---

## 5. Commits on `feat/backend-core`

- `8a7b746` — `chore(backend): branch setup, sync final dev CSVs, and ignore build artifacts` (T0)
- `d8a56f7` — `feat(backend): port API baseline from rag branch, chat excluded` (`Co-authored-by: Ahmed Mostafa <ahmedmostafa15k@gmail.com>`) (T1)
- `6841c1f` — `feat(backend): add DAWAI_ settings, production fail-fast checks, and .env.example` (T2)
- `241df21` — `feat(data): read-only runtime DB engine, write builder engine, and degraded startup checks` (T3)
- `4d2349c` — `feat(data): models with constraints and schema version` (T4)
- `5da09a4` — `feat(data): atomic, validated DB builder with format detection` (T5)
- `3e5efb7` — `feat(gateway): security middleware, fail-fast startup` (T6)
- `83dc4e0` — `feat(gateway): harden schemas, query/id validators, and image URL allowlist` (T7)
- `5a80732` — `feat(gateway): finalize thin API routes with H3/H4/drug_id/image_url checks` (T8)
- `27b7993` — `test(security): complete SECURITY_RULES section 12 suite and audit checks` (T9)
- `9870c7f` — `docs(backend): API contract and runbook` (T10)
- *(this commit)* — `docs(backend): add T11 backend status and hand-off report` (T11)

---

## 6. Follow-ups & Team Hand-off Notes

1. **Frontend Contract Alignment (Abdallah):** `docs/API_CONTRACT.md` documents the authoritative PRD v0.2/v0.3 contract with verbatim `TestClient` examples and the exact diff against `landing/frontend/src/services/dawaiApi.ts`. Nothing under `frontend/` was modified on this branch.
2. **Core Engines Follow-ups (Omar):**
   - **H13 applied:** Precomputed `Matcher._name_len` once in `Matcher.__init__` (`backend/app/engines/matcher.py`) and added cross-script skip so Arabic queries skip 30k Latin fuzzy scans and Latin queries skip 30k Arabic fuzzy scans.
   - **H14 applied:** Added `get_flags_batch()` in `backend/app/engines/safety.py` and wired it into `substitute.py` to fetch all candidate safety flags in 1 SQL query instead of up to 70 N+1 queries.
3. **Clinical Safety & Legal Blockers Before Public Launch (Adham / Team):**
   - `patient_safety_flags` currently has `0` rows (`nti_substances.csv` and `do_not_crush.csv` are empty by design until pharmacist review). Do not launch publicly before reviewed safety CSVs are loaded.
   - Dataset license (`license_note`) remains `UNRESOLVED - see data/processed/README (A).md`.
   - Law 151/2020 cross-border legal review is still required before enabling any external vision/LLM provider on `POST /api/v1/rx/extract` or `POST /api/v1/chat`.
4. **Layer 5 Chat (Ahmed):** `POST /api/v1/chat` is reserved at `501 NOT_IMPLEMENTED` (no body parsing); `backend/app/chat/**` blueprint files remain untouched.
5. **Scope Verification:** `frontend/**`, `backend/app/chat/**`, `backend/app/engines/vision.py`, root `tests/**`, `data/raw/**`, and untracked local docs (`AGENTS.md`, `GEMINI.md`, `SECURITY_RULES.md`, `plan.md`, `docs/PRD_v0.2.md`) were never modified or staged.
