#!/usr/bin/env bash
set -euo pipefail

# Dawai Backend Production Startup Script (Azure App Service Linux / Containers)
# - Unpacks compressed read-only SQLite database into local container SSD (/tmp/dawai.db)
#   to avoid slow SMB/CIFS reads on Azure App Service /home storage.
# - Automatically skips SQLite unpacking if DAWAI_DATABASE_URL points to PostgreSQL.

PORT="${PORT:-${WEBSITES_PORT:-8000}}"
DB_TARGET="/tmp/dawai.db"

# The flat App Service bundle keeps reviewed data beside app/, whereas the
# source checkout keeps it above backend/. Preserve explicitly configured paths.
APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -d "$APP_DIR/data/triage" ]]; then
  export DAWAI_TRIAGE_DIR="${DAWAI_TRIAGE_DIR:-$APP_DIR/data/triage}"
fi
if [[ -f "$APP_DIR/data/safety/otc_ingredients.csv" ]]; then
  export DAWAI_OTC_WHITELIST_PATH="${DAWAI_OTC_WHITELIST_PATH:-$APP_DIR/data/safety/otc_ingredients.csv}"
fi

if [[ "${DAWAI_DATABASE_URL:-}" == postgresql* || "${DAWAI_DATABASE_URL:-}" == postgres* ]]; then
  echo "[dawai] Using external PostgreSQL database."
else
  # Resolve target path from DAWAI_DATABASE_URL if explicitly configured for SQLite
  if [[ -z "${DAWAI_DATABASE_URL:-}" ]]; then
    export DAWAI_DATABASE_URL="sqlite:////${DB_TARGET#/}"
  fi

  # Locate compressed or uncompressed database in deployment layout
  GZ_SOURCE=""
  if [[ -f "./data/processed/dawai.db.gz" ]]; then
    GZ_SOURCE="./data/processed/dawai.db.gz"
  elif [[ -f "../data/processed/dawai.db.gz" ]]; then
    GZ_SOURCE="../data/processed/dawai.db.gz"
  fi

  if [[ -n "$GZ_SOURCE" && "$DAWAI_DATABASE_URL" == *"/tmp/dawai.db"* ]]; then
    if [[ ! -f "$DB_TARGET" || "$GZ_SOURCE" -nt "$DB_TARGET" ]]; then
      echo "[dawai] Unpacking read-only SQLite catalog to ${DB_TARGET}..."
      python - "$GZ_SOURCE" "$DB_TARGET" <<'PY'
import gzip
import os
import shutil
import sqlite3
import sys

src, dst = sys.argv[1], sys.argv[2]
tmp = f"{dst}.tmp.{os.getpid()}"
with gzip.open(src, "rb") as f_in, open(tmp, "wb") as f_out:
    shutil.copyfileobj(f_in, f_out, length=1024 * 1024)

# Verify SQLite file readability before atomic publish
conn = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
try:
    count = conn.execute("SELECT COUNT(*) FROM drugs_normalized").fetchone()[0]
finally:
    conn.close()

os.chmod(tmp, 0o444)
os.replace(tmp, dst)
print(f"[dawai] Catalog ready at {dst} ({count} products, read-only).")
PY
    else
      echo "[dawai] Reusing existing read-only catalog at ${DB_TARGET}."
    fi
  fi
fi

WORKERS="${WEB_CONCURRENCY:-1}"
echo "[dawai] Starting Uvicorn on 0.0.0.0:${PORT} (env=${DAWAI_ENV:-development}, workers=${WORKERS})..."
exec python -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT}" \
  --workers "${WORKERS}" \
  --no-access-log \
  --no-server-header
