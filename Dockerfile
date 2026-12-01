# Production container image for Dawai Backend (FastAPI + Read-Only SQLite / PostgreSQL)
# Build from repository root:
#   docker build -t dawai-backend .
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    DAWAI_ENV=production \
    DAWAI_DATABASE_URL=sqlite:////app/data/dawai.db

WORKDIR /app

# Install pinned backend dependencies
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy backend application code and startup script
COPY backend/app ./app
COPY backend/startup.sh ./startup.sh

# Unpack read-only SQLite catalog at image build time onto container filesystem for instant cold starts
COPY data/processed/dawai.db.gz /tmp/dawai.db.gz
RUN mkdir -p /app/data \
    && python -c "import gzip, shutil, sqlite3, os; \
with gzip.open('/tmp/dawai.db.gz', 'rb') as fin, open('/app/data/dawai.db', 'wb') as fout: shutil.copyfileobj(fin, fout, 1048576); \
conn = sqlite3.connect('file:/app/data/dawai.db?mode=ro', uri=True); \
assert conn.execute('SELECT COUNT(*) FROM drugs_normalized').fetchone()[0] > 0; \
conn.close(); \
os.chmod('/app/data/dawai.db', 0o444); \
os.remove('/tmp/dawai.db.gz')" \
    && chmod +x /app/startup.sh \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); r = urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health', timeout=4); assert r.status == 200"

CMD ["bash", "/app/startup.sh"]
