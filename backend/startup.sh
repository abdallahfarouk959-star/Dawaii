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
cd "$APP_DIR"
if [[ -d "$APP_DIR/data/triage" ]]; then
  export DAWAI_TRIAGE_DIR="${DAWAI_TRIAGE_DIR:-$APP_DIR/data/triage}"
fi
if [[ -f "$APP_DIR/data/safety/otc_ingredients.csv" ]]; then
  export DAWAI_OTC_WHITELIST_PATH="${DAWAI_OTC_WHITELIST_PATH:-$APP_DIR/data/safety/otc_ingredients.csv}"
fi

RAG_ENABLED="${DAWAI_RAG_ENABLED:-true}"
RAG_ENABLED_LOWER="${RAG_ENABLED,,}"
if [[ "$RAG_ENABLED_LOWER" == "true" || "$RAG_ENABLED_LOWER" == "1" || "$RAG_ENABLED_LOWER" == "yes" ]]; then
  RAG_SOURCE="$APP_DIR/rag.db"
  RAG_TARGET="${DAWAI_RAG_DB_PATH:-/tmp/rag.db}"
  export DAWAI_RAG_DB_PATH="$RAG_TARGET"

  if [[ ! -s "$RAG_SOURCE" ]]; then
    echo "[dawai] ERROR: RAG is enabled but the deployment bundle is missing $RAG_SOURCE."
    exit 1
  fi

  mkdir -p "$(dirname -- "$RAG_TARGET")"
  RAG_TMP="${RAG_TARGET}.tmp.$$"
  if ! cp "$RAG_SOURCE" "$RAG_TMP"; then
    rm -f "$RAG_TMP"
    echo "[dawai] ERROR: Could not copy the RAG index to $RAG_TARGET."
    exit 1
  fi

  if ! python - "$RAG_TMP" <<'PY'
import sqlite3
import sys
from pathlib import Path

path = Path(sys.argv[1]).resolve()
connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
try:
    metadata = dict(connection.execute("SELECT key, value FROM meta"))
    chunks = connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
finally:
    connection.close()

if not metadata.get("embedder") or not metadata.get("dim"):
    raise SystemExit("[dawai] ERROR: RAG index is missing embedder metadata.")
if metadata.get("has_unreviewed") != "0" or chunks < 1:
    raise SystemExit("[dawai] ERROR: RAG index is empty or contains unreviewed content.")
print(f"[dawai] Verified RAG index ({chunks} reviewed chunks, {metadata['embedder']}).")
PY
  then
    rm -f "$RAG_TMP"
    exit 1
  fi

  if ! mv -f "$RAG_TMP" "$RAG_TARGET"; then
    rm -f "$RAG_TMP"
    echo "[dawai] ERROR: Could not publish the RAG index at $RAG_TARGET."
    exit 1
  fi
  echo "[dawai] RAG index ready at $RAG_TARGET."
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
