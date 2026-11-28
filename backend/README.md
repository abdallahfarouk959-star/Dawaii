# Dawai Backend (Layer 2 Gateway + Layer 4 Data)

FastAPI gateway and normalized read-only SQLite / PostgreSQL catalog for **Dawai (دوائي)**.
Compatible with **Python 3.10+** (verified on Python 3.10.6 locally; CI targets 3.12).

---

## 1. Prerequisites & Environment Setup (Windows PowerShell)

```powershell
cd D:\hacthone\Dawaii\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

All runtime and dev dependencies in `requirements.txt` and `requirements-dev.txt` are pinned with `==`.

---

## 2. Build the Catalog Database (`data/dawai.db`)

The approved Format A dataset (`dawai_core.csv` + `dawai_excluded.csv`, synced from `origin/dev` commit `5b605d6`) lives in `data/processed/`. Build `data/dawai.db` atomically from `backend/`:

```powershell
python -m scripts.normalize_db --input ..\data\processed --out ..\data\dawai.db --version 2026-11-28 --data-updated-at 2026-11-28
```

For future data drops placed in `data/incoming/` (with optional safety CSVs in `data/incoming/safety/`):

```powershell
python -m scripts.normalize_db --input ..\data\incoming --out ..\data\dawai.db --version YYYY-MM-DD --safety-dir ..\data\incoming\safety
```

Notes:
- The builder writes to a temporary file, runs `PRAGMA integrity_check`, sets `PRAGMA journal_mode=DELETE` and `VACUUM`, closes all handles, and publishes atomically via `os.replace`.
- If the API server holds `data/dawai.db` open on Windows, the builder cleans up the temp file, keeps the existing database untouched, and exits with code `2` (`Stop the API server and re-run.`).
- Format B (`dwaprices.db`) is detected read-only and intentionally refused until a field mapping is approved.
- Never commit `data/dawai.db` or anything under `data/incoming/` (except `data/incoming/README.md`).

---

## 3. Configuration (`backend/.env`)

Settings use the `DAWAI_` prefix (see root `.env.example` for safe development defaults; never commit `backend/.env` or real credentials):

| Variable | Default | Notes |
| --- | --- | --- |
| `DAWAI_ENV` | `development` | Allowed: `development`, `test`, `production`. |
| `DAWAI_DATABASE_URL` | `sqlite:///<REPO_ROOT>/data/dawai.db` | Computed absolute path (never CWD-relative). Opened strictly read-only at runtime (`mode=ro` + `PRAGMA query_only=ON` on SQLite; `default_transaction_read_only=on` on PostgreSQL). |
| `DAWAI_CORS_ORIGINS` | `http://localhost:5173` | Comma-separated explicit origins. Never `*`. In production, at least one `https://` origin is required. |
| `DAWAI_API_PREFIX` | `/api/v1` | Fixed constant. |
| `DAWAI_RATE_LIMIT_PER_MINUTE` | `120` | Range `1..1000` (single-instance in-memory LRU limiter; use gateway/Redis in production). |
| `DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE` | `10` | Range `1..100` (applies to `POST /rx/extract` and `POST /chat`). |
| `DAWAI_TRUSTED_PROXY_IPS` | *(empty)* | Direct peer IPs trusted to supply `X-Forwarded-For` (right-most untrusted hop). |
| `DAWAI_EXPOSE_IMAGE_URLS` | `false` | Drug images (hosted on our Cloudflare R2 bucket) are hidden (`null`) unless set to `true`, and `DAWAI_ALLOWED_IMAGE_HOSTS` must then contain the R2 host. |
| `DAWAI_ALLOWED_IMAGE_HOSTS` | `pub-843223ddc562452ba36cfb7886363622.r2.dev` | Comma-separated exact HTTPS hostname allowlist (case-insensitive, no wildcards, never `*`). |
| `DAWAI_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`. |

---

## 4. Run the API Locally

Always disable uvicorn's default access log (which prints `?q=` query strings) and server header, and bind strictly to `127.0.0.1` in development:

```powershell
cd D:\hacthone\Dawaii\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-server-header
```

- Swagger UI (non-production only): `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/v1/health`
- Full API contract: `docs/API_CONTRACT.md`

---

## 5. Tests, Linting, and Security Checks

Run from `backend/` with `.venv` active:

```powershell
pytest
ruff check .
bandit -q -r app scripts -ll
pip-audit -r requirements.txt
```

---

## 6. Production Requirements

- Set `DAWAI_ENV=production` and configure `DAWAI_CORS_ORIGINS` with explicit `https://` origins only (`/docs` and `/openapi.json` are disabled automatically and HSTS is enabled).
- Startup fails fast in production if CORS rules are violated, the database is unreachable read-only, or `dataset_meta.schema_version` does not match `app.models.SCHEMA_VERSION`.
- Use a read-only PostgreSQL role (`SELECT` only) and enforce rate limits at the API gateway or Redis layer for multi-instance deployments.
