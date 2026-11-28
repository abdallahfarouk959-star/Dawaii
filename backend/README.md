# Dawai Backend

FastAPI gateway (Layer 2) and normalized data layer (Layer 4) for Dawai.

## Configuration (`backend/.env`)

All backend settings use the `DAWAI_` environment prefix and default to safe local values (see root `.env.example`).

- `DAWAI_ENV`: `development` | `test` | `production` (default: `development`).
- `DAWAI_DATABASE_URL`: database connection string (default: computed absolute path to `<REPO_ROOT>/data/dawai.db`).
- `DAWAI_CORS_ORIGINS`: explicit comma-separated origins (default: `http://localhost:5173`; never `*`; production requires `https://`).
- `DAWAI_API_PREFIX`: fixed `/api/v1`.
- `DAWAI_RATE_LIMIT_PER_MINUTE`: default `120` (`1..1000`).
- `DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE`: default `10` (`1..100`, for `/rx/extract` and `/chat`).
- `DAWAI_TRUSTED_PROXY_IPS`: comma-separated trusted reverse-proxy peer IPs (default: empty).
- `DAWAI_EXPOSE_IMAGE_URLS`: default `false`. Drug images (hosted on the Cloudflare R2 bucket) are hidden unless this is set to `true`, and `DAWAI_ALLOWED_IMAGE_HOSTS` must then contain the R2 host.
- `DAWAI_ALLOWED_IMAGE_HOSTS`: comma-separated exact HTTPS hostname allowlist (default: `pub-843223ddc562452ba36cfb7886363622.r2.dev`; never `*`).
- `DAWAI_LOG_LEVEL`: default `INFO`.

## Local Setup, Build & Run (Windows PowerShell)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m scripts.normalize_db --input ..\data\processed --out ..\data\dawai.db --version 2026-11-28
uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-server-header
```

> In development, bind strictly to `127.0.0.1` (never `0.0.0.0`) and always disable uvicorn's default access log and server header (`--no-access-log --no-server-header`) so `?q=` search queries are never logged.

## Tests & Checks

```powershell
cd backend
pytest
ruff check .
bandit -q -r app scripts -ll
```
