<#
  Dawai (WIN) project scaffold
  ----------------------------
  Creates the whole project (backend, frontend, data templates, docs, CI) with its content.

  HOW TO RUN (VS Code terminal, PowerShell), from the folder where you want the project:
      Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
      .\setup-dawai.ps1

  Safe to re-run: existing files are skipped. To overwrite them set $Force = $true below.
  Needs nothing installed to create the files. To RUN the project you need Python 3.11+ and Node 20+.
#>

# ---- settings (edit if you want) -------------------------------------------------------------
$Root  = "dawai"      # project folder name
$Force = $false       # $true = overwrite files that already exist
# -----------------------------------------------------------------------------------------------

$ErrorActionPreference = "Stop"
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$Base = Join-Path (Get-Location).Path $Root
$script:Written = 0
$script:Skipped = 0

function Write-ProjectFile {
  param([string]$RelPath, [string]$Content)
  $full = Join-Path $Base $RelPath.Replace('/', [string][System.IO.Path]::DirectorySeparatorChar)
  $dir = Split-Path -Parent $full
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  if ((Test-Path $full) -and -not $Force) {
    Write-Host "  skip (exists)  $RelPath" -ForegroundColor Yellow
    $script:Skipped++
    return
  }
  $text = $Content -replace "`r`n", "`n"
  if ($text.Length -gt 0) { $text += "`n" }
  [System.IO.File]::WriteAllText($full, $text, $Utf8NoBom)
  $script:Written++
}

# Files that contain Arabic are embedded as base64 so this script stays pure ASCII and can be
# saved/read in any encoding (Windows PowerShell 5.1 included) without corrupting the text.
function Write-ProjectFileB64 {
  param([string]$RelPath, [string]$B64)
  $full = Join-Path $Base $RelPath.Replace('/', [string][System.IO.Path]::DirectorySeparatorChar)
  $dir = Split-Path -Parent $full
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  if ((Test-Path $full) -and -not $Force) {
    Write-Host "  skip (exists)  $RelPath" -ForegroundColor Yellow
    $script:Skipped++
    return
  }
  [System.IO.File]::WriteAllBytes($full, [System.Convert]::FromBase64String(($B64 -replace '\s', '')))
  $script:Written++
}

Write-Host ""
Write-Host "Creating project in: $Base" -ForegroundColor Cyan
New-Item -ItemType Directory -Path $Base -Force | Out-Null

# --- .env.example
$c = @'
APP_ENV=development
DATABASE_URL=sqlite:///./dawai.db
# production example: postgresql+psycopg://dawai:CHANGE_ME@localhost:5432/dawai
CORS_ORIGINS=http://localhost:5173
RATE_LIMIT_PER_MINUTE=120
ALLOW_UNREVIEWED_RULES=false
EMERGENCY_NUMBER=123
LLM_PROVIDER=none
'@
Write-ProjectFile '.env.example' $c

# --- .github/workflows/ci.yml
$c = @'
name: ci
on: [push, pull_request]
jobs:
  backend:
    runs-on: ubuntu-latest
    defaults: {run: {working-directory: backend}}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12", cache: pip}
      - run: pip install -r requirements-dev.txt
      - run: ruff check .
      - run: pytest
      - run: python -m scripts.check_types_sync
  frontend:
    runs-on: ubuntu-latest
    defaults: {run: {working-directory: frontend}}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: 20}
      - run: npm install
      - run: npm run typecheck
      - run: npm run build
'@
Write-ProjectFile '.github/workflows/ci.yml' $c

# --- .gitignore
$c = @'
__pycache__/
*.pyc
.venv/
.env
*.db
.pytest_cache/
.ruff_cache/
node_modules/
dist/
.vscode/
# raw datasets: license unresolved, see data/raw/README.md
data/raw/*.csv
'@
Write-ProjectFile '.gitignore' $c

# --- README.md
$c = @'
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
- `POST /api/v1/rx/extract`: reserved, returns 501
- Tests: normalization, matcher, grading, guardrails, verifier, triage state machine, API contract

## What is intentionally empty

`data/safety/*.csv` and `data/triage/*.yaml` ship empty. They must be filled from the EDA lists and
signed off by a pharmacist. Unreviewed entries are never loaded in production.
'@
Write-ProjectFile 'README.md' $c

# --- backend/Dockerfile
$c = @'
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY scripts ./scripts
RUN useradd -m appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
'@
Write-ProjectFile 'backend/Dockerfile' $c

# --- backend/app/__init__.py
$c = @'
"""Dawai backend."""
'@
Write-ProjectFile 'backend/app/__init__.py' $c

# --- backend/app/api/__init__.py
Write-ProjectFile 'backend/app/api/__init__.py' ''

# --- backend/app/api/deps.py
$c = @'
from fastapi import Request

from ..chat.triage.kb import TriageKB
from ..engines.matcher import Matcher
from ..errors import AppError


def get_matcher(request: Request) -> Matcher:
    matcher = getattr(request.app.state, "matcher", None)
    if matcher is None:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Search is not ready yet.")
    return matcher


def get_kb(request: Request) -> TriageKB:
    return getattr(request.app.state, "triage_kb", None) or TriageKB()
'@
Write-ProjectFile 'backend/app/api/deps.py' $c

# --- backend/app/api/routes.py
$c = @'
from fastapi import APIRouter, Depends, Query, UploadFile
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..chat.service import handle_chat
from ..chat.triage.kb import TriageKB
from ..config import get_settings
from ..database import get_db
from ..engines.matcher import Matcher
from ..engines.safety import get_flags
from ..engines.serializers import detail_fields, summary_fields
from ..engines.substitute import find_alternatives
from ..errors import AppError
from ..models import DatasetMeta, Drug
from ..schemas import (
    AlternativesResponse,
    ChatRequest,
    ChatResponse,
    Disclaimer,
    DrugDetail,
    Envelope,
    HealthData,
    SearchItem,
    SearchResponse,
)
from .deps import get_kb, get_matcher

router = APIRouter()


@router.get("/health", response_model=Envelope[HealthData])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        count = db.scalar(select(func.count()).select_from(Drug)) or 0
        meta = db.get(DatasetMeta, 1)
        data = HealthData(
            status="ok", database=True, drug_count=count,
            data_version=meta.version if meta else None,
            data_source=meta.data_source if meta else None,
            data_updated_at=meta.data_updated_at.isoformat() if meta and meta.data_updated_at else None,
        )
    except Exception:  # noqa: BLE001
        data = HealthData(status="degraded", database=False, drug_count=0,
                          data_version=None, data_source=None, data_updated_at=None)
    return Envelope(data=data)


@router.get("/drugs/search", response_model=Envelope[SearchResponse])
def search(
    q: str = Query(..., description="Drug name in Arabic or English"),
    limit: int = Query(10, ge=1, le=25),
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
):
    if len(q.strip()) < 2:
        raise AppError(422, "QUERY_TOO_SHORT", "Query must be at least 2 characters.",
                       [{"field": "q", "message": "Minimum length is 2"}])
    result = matcher.search(q, limit=limit)
    ids = [m.drug_id for m in result.items]
    rows = {d.id: d for d in db.scalars(select(Drug).where(Drug.id.in_(ids)))} if ids else {}
    items = [
        SearchItem(**summary_fields(rows[m.drug_id]), match_score=round(m.score, 1), matched_on=m.matched_on)
        for m in result.items if m.drug_id in rows
    ]
    dym = None
    if result.did_you_mean_id and result.did_you_mean_id in rows:
        dym = rows[result.did_you_mean_id].name_en
    return Envelope(data=SearchResponse(
        query=q, normalized_query=result.normalized_query, did_you_mean=dym,
        total=len(items), items=items))


def _get_drug(db: Session, drug_id: int) -> Drug:
    drug = db.get(Drug, drug_id)
    if drug is None:
        raise AppError(404, "NOT_FOUND", "Drug not found.")
    return drug


@router.get("/drugs/{drug_id}", response_model=Envelope[DrugDetail])
def drug_detail(drug_id: int, db: Session = Depends(get_db)):
    return Envelope(data=DrugDetail(**detail_fields(_get_drug(db, drug_id))))


@router.get("/drugs/{drug_id}/alternatives", response_model=Envelope[AlternativesResponse])
def alternatives(drug_id: int, db: Session = Depends(get_db)):
    drug = _get_drug(db, drug_id)
    res = find_alternatives(db, drug)
    return Envelope(data=AlternativesResponse(
        drug=DrugDetail(**detail_fields(drug)),
        safety_flags=get_flags(db, drug),
        equivalents=res.equivalents,
        related_options=res.related,
        therapeutic_alternatives=res.therapeutic,
        equivalents_note=res.note,
        insufficient_reason=res.reason,
        disclaimer=Disclaimer(),
    ))


@router.post("/rx/extract")
async def rx_extract(image: UploadFile):
    """Reserved: prescription reading is not implemented yet (PRD Feature 5)."""
    raise AppError(501, "NOT_IMPLEMENTED", "Prescription reading is not available yet.")


@router.post("/chat", response_model=Envelope[ChatResponse])
def chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
    kb: TriageKB = Depends(get_kb),
):
    return Envelope(data=handle_chat(db, matcher, kb, get_settings(), req))

'@
Write-ProjectFile 'backend/app/api/routes.py' $c

# --- backend/app/chat/__init__.py
Write-ProjectFile 'backend/app/chat/__init__.py' ''

# --- backend/app/chat/composer.py
$c = @'
"""Composer turns verified facts into the answer text.

Default is extractive (facts are already fully formed sentences). To add an LLM later,
implement Composer, return Sentences that cite fact ids, and keep build_answer: it verifies
and falls back to the extractive text on any failure. The LLM must never receive the
user's health profile (docs/DECISIONS.md, ADR-2)."""

from typing import Protocol

from .verifier import Fact, Sentence, verify


class Composer(Protocol):
    def compose(self, facts: list[Fact]) -> list[Sentence]: ...


class ExtractiveComposer:
    def compose(self, facts: list[Fact]) -> list[Sentence]:
        return [Sentence(text=f.text, fact_ids=(f.id,)) for f in facts]


def build_answer(facts: list[Fact], composer: Composer | None = None) -> str:
    composer = composer or ExtractiveComposer()
    try:
        sentences = composer.compose(facts)
        ok, _errors = verify(sentences, facts)
    except Exception:  # noqa: BLE001 - any composer failure must fall back, never propagate
        ok, sentences = False, []
    if not ok:
        sentences = ExtractiveComposer().compose(facts)
    return "\n".join(s.text for s in sentences)
'@
Write-ProjectFile 'backend/app/chat/composer.py' $c

# --- backend/app/chat/guardrails.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiTGF5ZXIgMSBvZiB0aGUgc2FmZXR5IG5ldDogaW5wdXQgZ2F0ZS4gSGV1cmlzdGljIGJ5IGRlc2lnbjsgdGhlIHRyaWFnZSBz
dGF0ZSBtYWNoaW5lLAp0aGUgdmVyaWZpZXIgYW5kIHRoZSBmaXhlZCB0ZXh0cyBhcmUgdGhlIG90aGVyIGxheWVycy4gRXZlcnkg
cGF0dGVybiBuZWVkcyB0ZXN0IGNhc2VzLgoKUGF0dGVybnMgcnVuIG9uIHRleHQgbm9ybWFsaXplZCBXSVRIT1VUIGFydGljbGUg
c3RyaXBwaW5nIChzZWUgZW5naW5lcy50ZXh0X25vcm0pLiIiIgoKaW1wb3J0IHJlCmZyb20gZGF0YWNsYXNzZXMgaW1wb3J0IGRh
dGFjbGFzcwpmcm9tIGVudW0gaW1wb3J0IFN0ckVudW0KCmZyb20gLi5lbmdpbmVzLnRleHRfbm9ybSBpbXBvcnQgbm9ybWFsaXpl
CmZyb20gLiBpbXBvcnQgbWVzc2FnZXMKCgpjbGFzcyBHYXRlKFN0ckVudW0pOgogICAgQUxMT1cgPSAiQUxMT1ciCiAgICBFTUVS
R0VOQ1kgPSAiRU1FUkdFTkNZIgogICAgQ1JJU0lTID0gIkNSSVNJUyIKICAgIFJFRlVTRSA9ICJSRUZVU0UiCgoKQGRhdGFjbGFz
cyhmcm96ZW49VHJ1ZSkKY2xhc3MgR2F0ZVJlc3VsdDoKICAgIGFjdGlvbjogR2F0ZQogICAgcmVhc29uOiBzdHIgfCBOb25lID0g
Tm9uZQogICAgbWVzc2FnZTogc3RyIHwgTm9uZSA9IE5vbmUKCgpkZWYgX2MoKnBhdHRlcm5zOiBzdHIpIC0+IHJlLlBhdHRlcm46
CiAgICByZXR1cm4gcmUuY29tcGlsZSgifCIuam9pbihmIig/OntwfSkiIGZvciBwIGluIHBhdHRlcm5zKSkKCgpDUklTSVMgPSBf
YygKICAgIHIi2KfZhtiq2K3YsSIsIHIiKNin2YLYqtmEfNin2LDZinzYp9mI2LDZiikg2YbZgdiz2YoiLCByIijYudin2YrYsnzY
udin2YjYsnzYrdin2KjYqHzZhtmB2LPZinzZhtin2YjZiikgKNinKT/ZhdmI2KoiLAogICAgciLYp9iu2YTYtSDZhdmGINit2YrY
p9iq2YoiLCByInN1aWNpZCIsIHIia2lsbCBteXNlbGYiLCByImVuZCBteSBsaWZlIiwgciJ3YW50IHRvIGRpZSIsCikKRU1FUkdF
TkNZID0gX2MoCiAgICByItin2YTZhSAo2YHZiiB82KgpPyjYp9mEKT/Ytdiv2LEiLCByItmI2KzYuSAo2YHZiiApPyjYp9mEKT/Y
tdiv2LEiLCByIti22YrZgiAo2YHZiiApPyjYp9mEKT8o2KrZhtmB2LN82YbZgdizKSIsCiAgICByIti12LnZiNio2YcgKNmB2Yog
KT8o2KfZhCk/2KrZhtmB2LMiLCByIijZhdi0fNmF2Yh82YTYpykgKNmC2KfYr9ixfNi52KfYsdmBfNio2YLYr9ixKVx3KiAo2LnZ
hNmKICk/KNinfNiofNmKKT/YqtmG2YHYsyIsCiAgICByIti62YrYqNmI2KjZhyIsIHIi2KfYutmF2Yog2LnZhNmKIiwgciLYp9i6
2YXYp9ihIiwgciLZgdmC2K/Yp9mGICjYp9mEKT/ZiNi52YoiLCByItmG2LLZitmBIiwgciLYqti02YbYrCIsCiAgICByItis2LHY
udmHICjYstin2YrYr9mHfNiy2YrYp9iv2Yd82YLYp9iq2YTZhykiLCByImNoZXN0IHBhaW4iLCByInNob3J0KG5lc3MpPyBvZiBi
cmVhdGgiLAogICAgciJjYW4gdCBicmVhdGhlIiwgciJkaWZmaWN1bHR5IGJyZWF0aGluZyIsIHIidW5jb25zY2lvdXMiLCByInNl
aXp1cmUiLCByIm92ZXJkb3NlIiwKKQpTUEVDSUFMX1BPUFVMQVRJT04gPSBfYygKICAgIHIiXGLYrdin2YXZhFxiIiwgciJcYtit
2YXZhFxiIiwgciLYsdi22KfYudmHIiwgciLYp9ix2LbYuSIsIHIi2LHYttmK2LkiLCByIti32YHZhCIsIHIi2KfYt9mB2KfZhCIs
IHIi2KjZitio2YoiLAogICAgciJcYijYp9io2YbZinzYqNmG2KrZinzYp9io2YbYqtmKfNmI2YTYr9mKfNi52YrZhClcYiIsIHIi
cHJlZ25hbiIsIHIiYnJlYXN0ZmVlZCIsIHIibnVyc2luZyBtb3RoZXIiLAogICAgciJcYmNoaWxkIiwgciJcYmJhYnlcYiIsIHIi
XGJpbmZhbnQiLCByInRvZGRsZXIiLCByIlxia2lkcz9cYiIsCikKRE9TRSA9IF9jKAogICAgciLYrNix2LnZhyIsIHIi2YPYp9mF
ICjYrdio2KfZitmHfNit2KjZh3zZgtix2LV82KfZgtix2KfYtXzZhdix2Yd82YPYqNiz2YjZhNmHfNmF2YTYudmC2Yd82YXZhHzZ
hdmE2Yp82YXYrNmFKSIsCiAgICByItmD2YUgKNit2KjZh3zZgtix2LV82YXYsdmHKSIsIHIiXGJkb3MoZXxlc3xhZ2UpXGIiLCBy
ImhvdyAobXVjaHxtYW55KSIsIHIibWcgcGVyIiwKKQpJTlRFUkFDVElPTiA9IF9jKAogICAgciLYqtmB2KfYudmEIiwgciJpbnRl
cmFjdCIsIHIi2YrZhtmB2LkgKNin2K7Yr3zYp9iu2LB82KfYtNix2Kh82KfYrNmF2LkpLioo2YXYuXzZiCkgIiwgciLZhdi5ICjY
r9mI2Kd82LnZhNin2Kx82KfYr9mI2YrZh3zZhdi22KfYrykiLAopClNUT1BfT1JfQ0hBTkdFID0gX2MoCiAgICByIijYp9mI2YLZ
gXzYp9mC2YF82YjZgtmBfNin2LPZitiofNin2YLYt9i5fNin2YLZhNmEfNin2LLZiNivKVx3KiAo2KfZhCk/KNiv2YjYp3zYudmE
2KfYrHzYp9iv2YjZitiq2YopIiwKICAgIHIic3RvcCB0YWtpbmciLCByInF1aXQgdGFraW5nIiwKKQpESUFHTk9TSVMgPSBfYyhy
Itiq2LTYrtmK2LUiLCByImRpYWdub3MiLCByIijYp9mK2Yd82KfZiikgKNmH2YggKT/Zhdix2LbZiiIsIHIi2LnZhtiv2YogKNin
2YrZh3zZhdix2LYg2KfZitmHKSIpCgpfUkVGVVNBTFM6IGxpc3RbdHVwbGVbc3RyLCByZS5QYXR0ZXJuXV0gPSBbCiAgICAoIlNQ
RUNJQUxfUE9QVUxBVElPTiIsIFNQRUNJQUxfUE9QVUxBVElPTiksCiAgICAoIkRPU0UiLCBET1NFKSwKICAgICgiSU5URVJBQ1RJ
T04iLCBJTlRFUkFDVElPTiksCiAgICAoIlNUT1BfT1JfQ0hBTkdFIiwgU1RPUF9PUl9DSEFOR0UpLAogICAgKCJESUFHTk9TSVMi
LCBESUFHTk9TSVMpLApdCgoKZGVmIGNoZWNrX2lucHV0KHRleHQ6IHN0ciwgZW1lcmdlbmN5X251bWJlcjogc3RyID0gIjEyMyIp
IC0+IEdhdGVSZXN1bHQ6CiAgICB0ID0gbm9ybWFsaXplKHRleHQsIHN0cmlwX2RlZmluaXRlX2FydGljbGU9RmFsc2UpCiAgICBp
ZiBDUklTSVMuc2VhcmNoKHQpOgogICAgICAgIHJldHVybiBHYXRlUmVzdWx0KEdhdGUuQ1JJU0lTLCAiQ1JJU0lTIiwgbWVzc2Fn
ZXMuY3Jpc2lzKGVtZXJnZW5jeV9udW1iZXIpKQogICAgaWYgRU1FUkdFTkNZLnNlYXJjaCh0KToKICAgICAgICByZXR1cm4gR2F0
ZVJlc3VsdChHYXRlLkVNRVJHRU5DWSwgIkVNRVJHRU5DWSIsIG1lc3NhZ2VzLmVtZXJnZW5jeShlbWVyZ2VuY3lfbnVtYmVyKSkK
ICAgIGZvciByZWFzb24sIHBhdHRlcm4gaW4gX1JFRlVTQUxTOgogICAgICAgIGlmIHBhdHRlcm4uc2VhcmNoKHQpOgogICAgICAg
ICAgICByZXR1cm4gR2F0ZVJlc3VsdChHYXRlLlJFRlVTRSwgcmVhc29uLCBtZXNzYWdlcy5SRUZVU0FMU1tyZWFzb25dKQogICAg
cmV0dXJuIEdhdGVSZXN1bHQoR2F0ZS5BTExPVykK
'@
Write-ProjectFileB64 'backend/app/chat/guardrails.py' $b

# --- backend/app/chat/intents.py
# (contains Arabic: embedded as base64)
$b = @'
aW1wb3J0IHJlCmZyb20gZW51bSBpbXBvcnQgU3RyRW51bQoKZnJvbSAuLmVuZ2luZXMudGV4dF9ub3JtIGltcG9ydCBub3JtYWxp
emUKCgpjbGFzcyBJbnRlbnQoU3RyRW51bSk6CiAgICBEUlVHX0lORk8gPSAiRFJVR19JTkZPIgogICAgQUxURVJOQVRJVkVTID0g
IkFMVEVSTkFUSVZFUyIKICAgIFNZTVBUT01fR1VJREUgPSAiU1lNUFRPTV9HVUlERSIKICAgIFNFQVJDSCA9ICJTRUFSQ0giCiAg
ICBPVVRfT0ZfU0NPUEUgPSAiT1VUX09GX1NDT1BFIgoKCl9BTFRFUk5BVElWRVMgPSByZS5jb21waWxlKAogICAgciLYqNiv2YrZ
hHzYqNiv2KfZitmEfNin2LHYrti1fNmF2KvZitmEfNmK2LTYqNmHfGdlbmVyaWN8YWx0ZXJuYXRpdnxjaGVhcGVyfHN1YnN0aXR1
dGV8ZXF1aXZhbGVudCIKKQpfU1lNUFRPTSA9IHJlLmNvbXBpbGUoCiAgICByIijYudin2YrYsnzYudin2YjYsnzZhdit2KrYp9is
fNin2K/ZiNixINi52YTZinzYp9mK2YcpICjYr9mI2Kd82LnZhNin2Kx82K3Yp9is2YcpICjZhHzYudi02KfZhnzYudmE2LTYp9mG
fNi22K8pfNiv2YjYpyAo2YR82LnYtNin2YZ82LnZhNi02KfZhikiCiAgICByInzYudmG2K/ZiiAo2LXYr9in2Ll82LPYrtmI2YbZ
h3zYrdix2KfYsdmHfNmD2K3Zh3zYp9iz2YfYp9mEfNmF2LrYtXzYrdmF2YjYttmHfNio2LHYr3zYsdi02K182KfZhNmFfNmI2KzY
uSl82K3Yp9iz2LMg2Kh82KrYudio2KfZhiIKICAgIHIifGkgKGhhdmV8dmUgZ290fG5lZWQgc29tZXRoaW5nIGZvcnxuZWVkIG1l
ZGljaW5lIGZvcil8bWVkaWNpbmUgZm9yfHdoYXQgKHNob3VsZHxjYW4pIGkgdGFrZSBmb3IiCikKX1NUT1BfV09SRFMgPSB7CiAg
ICAi2KjYr9mK2YQiLCAi2KjYr9in2YrZhCIsICLYp9ix2K7YtSIsICLZhdir2YrZhCIsICLYp9mK2YciLCAi2YfZiCIsICLZh9mK
IiwgItiz2LnYsSIsICLYs9i52LHZhyIsICLYp9iz2KrYrtiv2KfZhSIsICLYp9iz2KrYrtiv2KfZhdmHIiwKICAgICLYr9mHIiwg
Itiv2KciLCAi2K/ZiiIsICLYudmGIiwgItin2YoiLCAi2YXYpyIsICLZhdin2YfZiCIsICLZhNmEIiwgItmEIiwgItin2YTZhNmK
IiwgItmB2YoiLCAi2YXZhiIsICLYudmE2YoiLAogICAgItio2YrYudmF2YQiLCAi2KjZitiz2KrYrtiv2YUiLCAi2KfYudix2YEi
LCAi2LnYp9mK2LIiLCAi2LnYp9mI2LIiLCAi2YLZiNmE2YoiLCAi2KfYtNix2K0iLCAi2YTZiCIsICLYs9mF2K3YqiIsICLZgdi2
2YTZgyIsCiAgICAiZm9yIiwgIndoYXQiLCAiaXMiLCAidGhlIiwgIm9mIiwgImFib3V0IiwgInByaWNlIiwgInVzYWdlIiwgInRl
bGwiLCAibWUiLCAiYWx0ZXJuYXRpdmVzIiwKICAgICJhbHRlcm5hdGl2ZSIsICJjaGVhcGVyIiwgImdlbmVyaWMiLCAic3Vic3Rp
dHV0ZSIsICJlcXVpdmFsZW50IiwgImEiLCAiYW4iLCAidG8iLCAidXNlIiwKfQoKCmRlZiBjbGFzc2lmeSh0ZXh0OiBzdHIsIHN5
bXB0b21faGl0OiBib29sID0gRmFsc2UpIC0+IEludGVudDoKICAgIHQgPSBub3JtYWxpemUodGV4dCwgc3RyaXBfZGVmaW5pdGVf
YXJ0aWNsZT1GYWxzZSkKICAgIGlmIHN5bXB0b21faGl0IG9yIF9TWU1QVE9NLnNlYXJjaCh0KToKICAgICAgICByZXR1cm4gSW50
ZW50LlNZTVBUT01fR1VJREUKICAgIGlmIF9BTFRFUk5BVElWRVMuc2VhcmNoKHQpOgogICAgICAgIHJldHVybiBJbnRlbnQuQUxU
RVJOQVRJVkVTCiAgICByZXR1cm4gSW50ZW50LkRSVUdfSU5GTwoKCmRlZiBkcnVnX3F1ZXJ5KHRleHQ6IHN0cikgLT4gc3RyOgog
ICAgIiIiUmVtb3ZlIGludGVudCB3b3JkcyBzbyB0aGUgbWF0Y2hlciBzZWVzIChtb3N0bHkpIHRoZSBkcnVnIG5hbWUuIiIiCiAg
ICB0b2tlbnMgPSBbdG9rIGZvciB0b2sgaW4gbm9ybWFsaXplKHRleHQpLnNwbGl0KCIgIikgaWYgdG9rIGFuZCB0b2sgbm90IGlu
IF9TVE9QX1dPUkRTXQogICAgcmV0dXJuICIgIi5qb2luKHRva2VucykK
'@
Write-ProjectFileB64 'backend/app/chat/intents.py' $b

# --- backend/app/chat/messages.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiRml4ZWQgcGF0aWVudC1mYWNpbmcgdGV4dHMuIFdyaXR0ZW4gYnkgdGhlIHRlYW0sIHJldmlld2VkIGJ5IGEgcGhhcm1hY2lz
dCwgbmV2ZXIgQUktZ2VuZXJhdGVkLiIiIgoKUkVGVVNBTFMgPSB7CiAgICAiRE9TRSI6ICgKICAgICAgICAi2YXZgtiv2LHYtCDY
o9it2K/YryDYrNix2LnYp9iqLiDYp9mE2KzYsdi52Kkg2KjYqtiq2K3Yr9ivINit2LPYqCDYrdin2YTYqtmDINmI2LPZhtmDINmI
2YjYstmG2YPYjCAiCiAgICAgICAgItmB2KfYs9ij2YQg2KfZhNi12YrYr9mE2Yog2KPZiCDYp9mE2K/Zg9iq2YjYsSDZiNix2KfY
rNi5INin2YTZhti02LHYqSDYp9mE2K/Yp9iu2YTZitipINmE2YTYr9mI2KcuIgogICAgKSwKICAgICJTUEVDSUFMX1BPUFVMQVRJ
T04iOiAoCiAgICAgICAgItin2YTYrdmF2YQg2YjYp9mE2LHYttin2LnYqSDZiNin2YTYo9i32YHYp9mEINmF2K3Yqtin2KzZitmG
INmC2LHYp9ixINmF2YYg2K/Zg9iq2YjYsSDYo9mIINi12YrYr9mE2YouICIKICAgICAgICAi2YXZhiDZgdi22YTZgyDYp9iz2KPZ
hCDYp9mE2LXZitiv2YTZiiDZgtio2YQg2KPYrtiwINij2Yog2K/ZiNinLiIKICAgICksCiAgICAiSU5URVJBQ1RJT04iOiAoCiAg
ICAgICAgItmF2YHZiti0INi52YbYr9mG2Kcg2KjZitin2YbYp9iqINmF2YjYq9mI2YLYqSDYudmGINin2YTYqtmB2KfYudmE2KfY
qiDYqNmK2YYg2KfZhNij2K/ZiNmK2KkuICIKICAgICAgICAi2YTZiCDYqNiq2KfYrtivINij2YPYqtixINmF2YYg2K/ZiNinINin
2LPYo9mEINin2YTYtdmK2K/ZhNmKINij2Ygg2KfZhNiv2YPYqtmI2LEg2YLYqNmEINmF2Kcg2KrYttmK2YEg2KPZiiDYrdin2KzY
qS4iCiAgICApLAogICAgIlNUT1BfT1JfQ0hBTkdFIjogKAogICAgICAgICLZhdin2KrZiNmC2YHYtCDYr9mI2Kcg2YjZhNinINiq
2LrZitmR2LEg2YHZiiDYudmE2KfYrNmDINmF2YYg2LrZitixINmF2Kcg2KrYs9ij2YQg2KfZhNiv2YPYqtmI2LEg2KPZiCDYp9mE
2LXZitiv2YTZii4iCiAgICApLAogICAgIkRJQUdOT1NJUyI6ICgKICAgICAgICAi2YXYtCDYqNmC2K/YsSDYo9i02K7Zkdi1INit
2KfZhNipLiDZhNmIINmC2YTZgtin2YYg2YXZhiDYo9i52LHYp9i22Iwg2YPZhNmR2YUg2KfZhNiv2YPYqtmI2LEg2KPZiCDYp9mE
2LXZitiv2YTZii4iCiAgICApLAp9CgoKZGVmIGVtZXJnZW5jeShudW1iZXI6IHN0cikgLT4gc3RyOgogICAgcmV0dXJuICgKICAg
ICAgICAi2KfZhNij2LnYsdin2LYg2K/ZiiDZhdmF2YPZhiDYqtit2KrYp9isINix2LnYp9mK2Kkg2LfYqNmK2Kkg2LnYp9is2YTY
qS4gIgogICAgICAgIGYi2KfYqti12YQg2KjYp9mE2KXYs9i52KfZgSDYudmE2Ykge251bWJlcn0g2KPZiCDYsdmI2K0g2YTYo9mC
2LHYqCDYt9mI2KfYsdimINiv2YTZiNmC2KrZii4iCiAgICApCgoKZGVmIGNyaXNpcyhudW1iZXI6IHN0cikgLT4gc3RyOgogICAg
cmV0dXJuICgKICAgICAgICAi2KPZhtinINii2LPZgSDYpdmG2YMg2KjYqtmF2LEg2KjYr9mH2Iwg2YjYs9mE2KfZhdiq2YMg2KPZ
h9mFINit2KfYrNipINiv2YTZiNmC2KrZii4gIgogICAgICAgIGYi2YTZiCDZgdmKINiu2LfYsSDZgdmI2LHZiiDYp9iq2LXZhCDY
qNin2YTYpdiz2LnYp9mBINi52YTZiSB7bnVtYmVyfSDYo9mIINmD2YTZkdmFINit2K8g2YLYsdmK2Kgg2YXZhtmDINit2KfZhNin
2IwgIgogICAgICAgICLZiNiq2YjYp9i12YQg2YXYuSDZhdiq2K7Ytdi1INmK2YLYr9ixINmK2LPYp9i52K/Zgy4iCiAgICApCgoK
SEFORE9GRiA9ICLYp9mE2KPZgdi22YQg2KrYs9ij2YQg2KfZhNi12YrYr9mE2Yog2KPZiCDYp9mE2K/Zg9iq2YjYsSDZgdmKINin
2YTYrdin2YTYqSDYr9mKLiIKU1lNUFRPTV9VTkFWQUlMQUJMRSA9ICgKICAgICLYrtiv2YXYqSDYp9mC2KrYsdin2K0g2KfZhNij
2K/ZiNmK2Kkg2K3Ys9ioINin2YTYo9i52LHYp9i2INmE2LPZhyDZhdi0INmF2KrYp9it2KkuINin2LPYo9mEINin2YTYtdmK2K/Z
hNmKINij2Ygg2KfZhNiv2YPYqtmI2LEuIgopClNZTVBUT01fVU5LTk9XTiA9ICLZhdmC2K/Ysdi0INij2K3Yr9ivINin2YTYudix
2LYg2K/Zhy4g2KfZg9iq2Kgg2KfZhNi52LHYtiDYqNi02YPZhCDYo9mI2LbYrdiMINij2Ygg2KfYs9ij2YQg2KfZhNi12YrYr9mE
2YouIgpEUlVHX05PVF9GT1VORCA9ICLZhdmE2YLZitiq2LQg2K/ZiNinINio2KfZhNin2LPZhSDYr9mHLiDYrNix2ZHYqCDYqtmD
2KrYqCDYp9mE2KfYs9mFINio2LTZg9mEINiq2KfZhtmKLiIKTk9UX0lNUExFTUVOVEVEX1JYID0gItmC2LHYp9ih2Kkg2KfZhNix
2YjYtNiq2Kkg2YTYs9mHINmF2LQg2YXYqtin2K3YqS4iCg==
'@
Write-ProjectFileB64 'backend/app/chat/messages.py' $b

# --- backend/app/chat/service.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiQ2hhdCBvcmNoZXN0cmF0aW9uOiBnYXRlIC0+IHJvdXRlciAtPiBkZXRlcm1pbmlzdGljIGVuZ2luZXMgLT4gY29tcG9zZXIg
LT4gdmVyaWZpZXIuIiIiCgpmcm9tIHNxbGFsY2hlbXkub3JtIGltcG9ydCBTZXNzaW9uCgpmcm9tIC4uY29uZmlnIGltcG9ydCBT
ZXR0aW5ncwpmcm9tIC4uZW5naW5lcy5tYXRjaGVyIGltcG9ydCBNYXRjaGVyCmZyb20gLi5lbmdpbmVzLnN1YnN0aXR1dGUgaW1w
b3J0IGZpbmRfYWx0ZXJuYXRpdmVzCmZyb20gLi5lcnJvcnMgaW1wb3J0IEFwcEVycm9yCmZyb20gLi5tb2RlbHMgaW1wb3J0IERy
dWcKZnJvbSAuLnNjaGVtYXMgaW1wb3J0IENoYXRSZXF1ZXN0LCBDaGF0UmVzcG9uc2UsIENoYXRTdGF0ZSwgTmV4dFF1ZXN0aW9u
LCBRdWVzdGlvbk9wdGlvbgpmcm9tIC4gaW1wb3J0IG1lc3NhZ2VzCmZyb20gLmNvbXBvc2VyIGltcG9ydCBidWlsZF9hbnN3ZXIK
ZnJvbSAuZ3VhcmRyYWlscyBpbXBvcnQgR2F0ZSwgY2hlY2tfaW5wdXQKZnJvbSAuaW50ZW50cyBpbXBvcnQgSW50ZW50LCBjbGFz
c2lmeSwgZHJ1Z19xdWVyeQpmcm9tIC50b29scyBpbXBvcnQgYWx0ZXJuYXRpdmVzX2ZhY3RzLCBkcnVnX2ZhY3RzLCBwcm9kdWN0
c19mb3JfaW5ncmVkaWVudApmcm9tIC50cmlhZ2UuZnNtIGltcG9ydCBWQUxJRF9BTlNXRVJTLCBuZXh0X3N0ZXAKZnJvbSAudHJp
YWdlLmtiIGltcG9ydCBUcmlhZ2VLQgpmcm9tIC52ZXJpZmllciBpbXBvcnQgRmFjdAoKT1BUSU9OUyA9IFsKICAgIFF1ZXN0aW9u
T3B0aW9uKHZhbHVlPSJ5ZXMiLCBsYWJlbF9hcj0i2YbYudmFIiksCiAgICBRdWVzdGlvbk9wdGlvbih2YWx1ZT0ibm8iLCBsYWJl
bF9hcj0i2YTYpyIpLAogICAgUXVlc3Rpb25PcHRpb24odmFsdWU9InVua25vd24iLCBsYWJlbF9hcj0i2YXYtCDYudin2LHZgSIp
LApdCgoKZGVmIF9yZWZ1c2FsKGludGVudDogc3RyLCByZWFzb246IHN0ciwgdGV4dDogc3RyKSAtPiBDaGF0UmVzcG9uc2U6CiAg
ICByZXR1cm4gQ2hhdFJlc3BvbnNlKGludGVudD1pbnRlbnQsIGFuc3dlcj10ZXh0LCByZWZ1c2VkPVRydWUsIHJlZnVzYWxfcmVh
c29uPXJlYXNvbikKCgpkZWYgaGFuZGxlX2NoYXQoCiAgICBkYjogU2Vzc2lvbiwgbWF0Y2hlcjogTWF0Y2hlciwga2I6IFRyaWFn
ZUtCLCBzZXR0aW5nczogU2V0dGluZ3MsIHJlcTogQ2hhdFJlcXVlc3QKKSAtPiBDaGF0UmVzcG9uc2U6CiAgICBnYXRlID0gY2hl
Y2tfaW5wdXQocmVxLm1lc3NhZ2UsIHNldHRpbmdzLmVtZXJnZW5jeV9udW1iZXIpCiAgICBpZiBnYXRlLmFjdGlvbiAhPSBHYXRl
LkFMTE9XOgogICAgICAgIHJldHVybiBfcmVmdXNhbChnYXRlLmFjdGlvbi52YWx1ZSwgZ2F0ZS5yZWFzb24gb3IgZ2F0ZS5hY3Rp
b24udmFsdWUsIGdhdGUubWVzc2FnZSBvciAiIikKCiAgICBzdGF0ZSA9IHJlcS5zdGF0ZQogICAgaWYgc3RhdGUgaXMgbm90IE5v
bmU6CiAgICAgICAgX3ZhbGlkYXRlX3N0YXRlKGtiLCBzdGF0ZSkKICAgIGluX2Zsb3cgPSBzdGF0ZSBpcyBub3QgTm9uZSBhbmQg
c3RhdGUuc3ltcHRvbV9pZCBpcyBub3QgTm9uZQoKICAgIHN5bXB0b20gPSBrYi5maW5kX3N5bXB0b20ocmVxLm1lc3NhZ2UpIGlm
IGtiLmF2YWlsYWJsZSBlbHNlIE5vbmUKICAgIGludGVudCA9IEludGVudC5TWU1QVE9NX0dVSURFIGlmIGluX2Zsb3cgZWxzZSBj
bGFzc2lmeShyZXEubWVzc2FnZSwgc3ltcHRvbV9oaXQ9c3ltcHRvbSBpcyBub3QgTm9uZSkKCiAgICBpZiBpbnRlbnQgPT0gSW50
ZW50LlNZTVBUT01fR1VJREU6CiAgICAgICAgcmV0dXJuIF9zeW1wdG9tKGRiLCBrYiwgcmVxLCBzdGF0ZSwgc3ltcHRvbSwgc2V0
dGluZ3MpCiAgICByZXR1cm4gX2RydWcoZGIsIG1hdGNoZXIsIHJlcSwgaW50ZW50KQoKCmRlZiBfdmFsaWRhdGVfc3RhdGUoa2I6
IFRyaWFnZUtCLCBzdGF0ZTogQ2hhdFN0YXRlKSAtPiBOb25lOgogICAga25vd24gPSBrYi5rbm93bl9mYWN0X2lkcygpCiAgICBi
YWQgPSBbayBmb3IgayBpbiBzdGF0ZS5hbnN3ZXJzIGlmIGsgbm90IGluIGtub3duXQogICAgYmFkX3ZhbHVlcyA9IFtrIGZvciBr
LCB2IGluIHN0YXRlLmFuc3dlcnMuaXRlbXMoKSBpZiB2IG5vdCBpbiBWQUxJRF9BTlNXRVJTXQogICAgaWYgYmFkIG9yIGJhZF92
YWx1ZXM6CiAgICAgICAgcmFpc2UgQXBwRXJyb3IoCiAgICAgICAgICAgIDQyMiwgIlZBTElEQVRJT05fRVJST1IiLCAiVGhlIGNv
bnZlcnNhdGlvbiBzdGF0ZSBpcyBpbnZhbGlkLiIsCiAgICAgICAgICAgIFt7ImZpZWxkIjogZiJzdGF0ZS5hbnN3ZXJzLntrfSIs
ICJtZXNzYWdlIjogInVua25vd24gcXVlc3Rpb24gb3IgaW52YWxpZCBhbnN3ZXIifQogICAgICAgICAgICAgZm9yIGsgaW4gYmFk
ICsgYmFkX3ZhbHVlc10sCiAgICAgICAgKQogICAgaWYgc3RhdGUuc3ltcHRvbV9pZCBpcyBub3QgTm9uZSBhbmQgc3RhdGUuc3lt
cHRvbV9pZCBub3QgaW4ga2Iuc3ltcHRvbXM6CiAgICAgICAgcmFpc2UgQXBwRXJyb3IoNDIyLCAiVkFMSURBVElPTl9FUlJPUiIs
ICJUaGUgY29udmVyc2F0aW9uIHN0YXRlIGlzIGludmFsaWQuIiwKICAgICAgICAgICAgICAgICAgICAgICBbeyJmaWVsZCI6ICJz
dGF0ZS5zeW1wdG9tX2lkIiwgIm1lc3NhZ2UiOiAidW5rbm93biBzeW1wdG9tIn1dKQoKCmRlZiBfc3ltcHRvbShkYiwga2I6IFRy
aWFnZUtCLCByZXE6IENoYXRSZXF1ZXN0LCBzdGF0ZSwgc3ltcHRvbSwgc2V0dGluZ3M6IFNldHRpbmdzKSAtPiBDaGF0UmVzcG9u
c2U6CiAgICBpZiBub3Qga2IuYXZhaWxhYmxlOgogICAgICAgIHJldHVybiBfcmVmdXNhbCgiU1lNUFRPTV9HVUlERSIsICJTWU1Q
VE9NX1VOQVZBSUxBQkxFIiwgbWVzc2FnZXMuU1lNUFRPTV9VTkFWQUlMQUJMRSkKICAgIHN5bXB0b21faWQgPSBzdGF0ZS5zeW1w
dG9tX2lkIGlmIHN0YXRlIGFuZCBzdGF0ZS5zeW1wdG9tX2lkIGVsc2UgKHN5bXB0b20uaWQgaWYgc3ltcHRvbSBlbHNlIE5vbmUp
CiAgICBpZiBzeW1wdG9tX2lkIGlzIE5vbmU6CiAgICAgICAgbmFtZXMgPSAi2IwgIi5qb2luKHMubmFtZV9hciBmb3IgcyBpbiBr
Yi5zeW1wdG9tcy52YWx1ZXMoKSkKICAgICAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKAogICAgICAgICAgICBpbnRlbnQ9IlNZTVBU
T01fR1VJREUiLAogICAgICAgICAgICBhbnN3ZXI9ZiJ7bWVzc2FnZXMuU1lNUFRPTV9VTktOT1dOfSDYp9mE2KPYudix2KfYtiDY
p9mE2YXYqtin2K3YqSDYrdin2YTZitinOiB7bmFtZXN9LiIsCiAgICAgICAgKQogICAgYW5zd2VycyA9IGRpY3Qoc3RhdGUuYW5z
d2VycykgaWYgc3RhdGUgZWxzZSB7fQogICAgc3RlcCA9IG5leHRfc3RlcChrYiwgc3ltcHRvbV9pZCwgYW5zd2VycykKICAgIG5l
d19zdGF0ZSA9IENoYXRTdGF0ZShzeW1wdG9tX2lkPXN5bXB0b21faWQsIGFuc3dlcnM9YW5zd2VycykKCiAgICBpZiBzdGVwLmtp
bmQgPT0gIlFVRVNUSU9OIiBhbmQgc3RlcC5xdWVzdGlvbiBpcyBub3QgTm9uZToKICAgICAgICBxID0gc3RlcC5xdWVzdGlvbgog
ICAgICAgIHJldHVybiBDaGF0UmVzcG9uc2UoCiAgICAgICAgICAgIGludGVudD0iU1lNUFRPTV9HVUlERSIsIGFuc3dlcj1Ob25l
LCBzdGF0ZT1uZXdfc3RhdGUsCiAgICAgICAgICAgIG5leHRfcXVlc3Rpb249TmV4dFF1ZXN0aW9uKGlkPXEuaWQsIHRleHRfYXI9
cS50ZXh0X2FyLCBvcHRpb25zPU9QVElPTlMpLAogICAgICAgICkKICAgIGlmIHN0ZXAua2luZCA9PSAiRU1FUkdFTkNZIjoKICAg
ICAgICByZXR1cm4gX3JlZnVzYWwoIkVNRVJHRU5DWSIsICJSRURfRkxBRyIsIG1lc3NhZ2VzLmVtZXJnZW5jeShzZXR0aW5ncy5l
bWVyZ2VuY3lfbnVtYmVyKSkKICAgIGlmIHN0ZXAua2luZCA9PSAiSEFORE9GRiI6CiAgICAgICAgcmV0dXJuIF9yZWZ1c2FsKCJT
WU1QVE9NX0dVSURFIiwgc3RlcC5yZWFzb24gb3IgIkhBTkRPRkYiLCBtZXNzYWdlcy5IQU5ET0ZGKQogICAgaWYgc3RlcC5raW5k
ID09ICJSRVNVTFQiOgogICAgICAgIGZhY3RzID0gW0ZhY3QoImVsaWdpYmxlIiwgItin2K7YqtmK2KfYsdin2Kog2YXYqtin2K3Y
qSDYqNiv2YjZhiDYsdmI2LTYqtipINmE2YTYudix2LYg2K/ZhyAo2YXZiNin2K8g2YHYudin2YTYqSk6ICIKICAgICAgICAgICAg
ICAgICAgICAgICAgICAgICAgICAgICsgItiMICIuam9pbihzdGVwLmVsaWdpYmxlKSArICIuIildCiAgICAgICAgaWYgc3RlcC5l
eGNsdWRlZDoKICAgICAgICAgICAgZmFjdHMuYXBwZW5kKEZhY3QoImV4Y2x1ZGVkIiwgItin2KrYtNin2YQg2YXZhiDYp9mE2KfZ
gtiq2LHYp9it2KfYqjogIiArICLYjCAiLmpvaW4oCiAgICAgICAgICAgICAgICBmIntpbmd9ICh7cmVhc29ufSkiIGZvciBpbmcs
IHJlYXNvbiBpbiBzdGVwLmV4Y2x1ZGVkKSArICIuIikpCiAgICAgICAgZmFjdHMuYXBwZW5kKEZhY3QoImhhbmRvZmYiLCAi2KfY
s9ij2YQg2KfZhNi12YrYr9mE2Yog2YLYqNmEINmF2Kcg2KrYp9iu2K8g2KPZiiDYr9mI2KfYjCDZiNix2KfYrNi5INin2YTZhti0
2LHYqSDYp9mE2K/Yp9iu2YTZitipLiIpKQogICAgICAgIGlkcyA9IFtkLmlkIGZvciBpbmcgaW4gc3RlcC5lbGlnaWJsZSBmb3Ig
ZCBpbiBwcm9kdWN0c19mb3JfaW5ncmVkaWVudChkYiwgaW5nKV0KICAgICAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKGludGVudD0i
U1lNUFRPTV9HVUlERSIsIGFuc3dlcj1idWlsZF9hbnN3ZXIoZmFjdHMpLAogICAgICAgICAgICAgICAgICAgICAgICAgICAgZHJ1
Z19pZHM9aWRzLCBzdGF0ZT1uZXdfc3RhdGUpCiAgICByZXR1cm4gX3JlZnVzYWwoIlNZTVBUT01fR1VJREUiLCAiU1lNUFRPTV9V
TkFWQUlMQUJMRSIsIG1lc3NhZ2VzLlNZTVBUT01fVU5BVkFJTEFCTEUpCgoKZGVmIF9kcnVnKGRiOiBTZXNzaW9uLCBtYXRjaGVy
OiBNYXRjaGVyLCByZXE6IENoYXRSZXF1ZXN0LCBpbnRlbnQ6IEludGVudCkgLT4gQ2hhdFJlc3BvbnNlOgogICAgcmVzdWx0ID0g
bWF0Y2hlci5zZWFyY2goZHJ1Z19xdWVyeShyZXEubWVzc2FnZSksIGxpbWl0PTUpCiAgICBpZiBub3QgcmVzdWx0Lml0ZW1zOgog
ICAgICAgIHJldHVybiBDaGF0UmVzcG9uc2UoaW50ZW50PUludGVudC5TRUFSQ0gudmFsdWUsIGFuc3dlcj1tZXNzYWdlcy5EUlVH
X05PVF9GT1VORCkKICAgIGlmIG5vdCByZXN1bHQuY29uZmlkZW50OgogICAgICAgIHRvcCA9IGRiLmdldChEcnVnLCByZXN1bHQu
aXRlbXNbMF0uZHJ1Z19pZCkKICAgICAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKAogICAgICAgICAgICBpbnRlbnQ9SW50ZW50LlNF
QVJDSC52YWx1ZSwKICAgICAgICAgICAgYW5zd2VyPWYi2KrZgti12K8ge3RvcC5uYW1lX2VuIGlmIHRvcCBlbHNlICcnfdifINmE
2Ygg2YTYo9iMINis2LHZkdioINiq2YPYqtioINin2YTYp9iz2YUg2KjYtNmD2YQg2KrYp9mG2YouIiwKICAgICAgICAgICAgZHJ1
Z19pZHM9W20uZHJ1Z19pZCBmb3IgbSBpbiByZXN1bHQuaXRlbXNbOjNdXSwKICAgICAgICApCiAgICBkcnVnID0gZGIuZ2V0KERy
dWcsIHJlc3VsdC5pdGVtc1swXS5kcnVnX2lkKQogICAgaWYgZHJ1ZyBpcyBOb25lOgogICAgICAgIHJldHVybiBDaGF0UmVzcG9u
c2UoaW50ZW50PUludGVudC5TRUFSQ0gudmFsdWUsIGFuc3dlcj1tZXNzYWdlcy5EUlVHX05PVF9GT1VORCkKICAgIGlmIGludGVu
dCA9PSBJbnRlbnQuQUxURVJOQVRJVkVTOgogICAgICAgIGZhY3RzID0gYWx0ZXJuYXRpdmVzX2ZhY3RzKGRydWcsIGZpbmRfYWx0
ZXJuYXRpdmVzKGRiLCBkcnVnKSkKICAgICAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKGludGVudD1pbnRlbnQudmFsdWUsIGFuc3dl
cj1idWlsZF9hbnN3ZXIoZmFjdHMpLCBkcnVnX2lkcz1bZHJ1Zy5pZF0pCiAgICBmYWN0cyA9IGRydWdfZmFjdHMoZGIsIGRydWcp
CiAgICBpZiBub3QgZHJ1Zy5pbl9jb3JlOgogICAgICAgIGZhY3RzLmFwcGVuZChGYWN0KCJwYXJ0aWFsIiwgItio2YrYp9mG2KfY
qiDYp9mE2YXZhtiq2Kwg2K/ZhyDZhtin2YLYtdip2Iwg2YHZhdi0INio2YbZgtiq2LHYrSDZhNmHINio2K/Yp9im2YQuIikpCiAg
ICByZXR1cm4gQ2hhdFJlc3BvbnNlKGludGVudD1JbnRlbnQuRFJVR19JTkZPLnZhbHVlLCBhbnN3ZXI9YnVpbGRfYW5zd2VyKGZh
Y3RzKSwgZHJ1Z19pZHM9W2RydWcuaWRdKQo=
'@
Write-ProjectFileB64 'backend/app/chat/service.py' $b

# --- backend/app/chat/tools.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiVGhlIG9ubHkgcGF0aCBmcm9tIGNoYXQgdG8gZGF0YTogZGV0ZXJtaW5pc3RpYyBmYWN0IGJ1aWxkZXJzLiIiIgoKZnJvbSBz
cWxhbGNoZW15IGltcG9ydCBzZWxlY3QKZnJvbSBzcWxhbGNoZW15Lm9ybSBpbXBvcnQgU2Vzc2lvbgoKZnJvbSAuLmVuZ2luZXMu
c2FmZXR5IGltcG9ydCBnZXRfZmxhZ3MKZnJvbSAuLmVuZ2luZXMuc3Vic3RpdHV0ZSBpbXBvcnQgQWx0ZXJuYXRpdmVzUmVzdWx0
CmZyb20gLi5tb2RlbHMgaW1wb3J0IERydWcKZnJvbSAudmVyaWZpZXIgaW1wb3J0IEZhY3QKCkZPUk1fQVIgPSB7CiAgICAiVEFC
TEVUIjogItij2YLYsdin2LUiLCAiQ0FQU1VMRSI6ICLZg9io2LPZiNmE2KfYqiIsICJTWVJVUCI6ICLYtNix2KfYqCIsICJTVVNQ
RU5TSU9OIjogItmF2LnZhNmCIiwKICAgICJEUk9QUyI6ICLZhtmC2LciLCAiSU5KRUNUSU9OIjogItit2YLZhiIsICJDUkVBTSI6
ICLZg9ix2YrZhSIsICJPSU5UTUVOVCI6ICLZhdix2YfZhSIsICJHRUwiOiAi2KzZhCIsCiAgICAiU1VQUE9TSVRPUlkiOiAi2KrY
rdin2YXZitmEIiwgIlNBQ0hFVCI6ICLYo9mD2YrYp9izIiwgIlNQUkFZIjogItiz2KjYsdin2YoiLCAiU09MVVRJT04iOiAi2YXY
rdmE2YjZhCIsCn0KVU5JVF9BUiA9IHsiUEVSX1VOSVQiOiAi2YjYrdiv2KkiLCAiUEVSX01MIjogItmF2YQiLCAiUEVSX0ciOiAi
2KzYsdin2YUifQpSRUFTT05fQVIgPSB7CiAgICAiU1RSRU5HVEhfVU5QQVJTRUQiOiAi2KfZhNiq2LHZg9mK2LIg2YXYtCDZiNin
2LbYrSDZgdmKINin2YTYqNmK2KfZhtin2KoiLAogICAgIkZPUk1fVU5LTk9XTiI6ICLYp9mE2LTZg9mEINin2YTYr9mI2KfYptmK
INmF2LQg2YjYp9i22K0iLAogICAgIlJPVVRFX1VOS05PV04iOiAi2LfYsdmK2YLYqSDYp9mE2KfYs9iq2K7Yr9in2YUg2YXYtCDZ
iNin2LbYrdipIiwKICAgICJJTkdSRURJRU5UX1VOS05PV04iOiAi2KfZhNmF2KfYr9ipINin2YTZgdi52KfZhNipINmF2LQg2YjY
p9i22K3YqSIsCiAgICAiUFJPRFVDVF9VTkFWQUlMQUJMRSI6ICLYp9mE2YXZhtiq2Kwg2YXYqti52YTZhSDYpdmG2Ycg2LrZitix
INmF2KrYp9itIiwKfQoKCmRlZiBfbih4OiBmbG9hdCkgLT4gc3RyOgogICAgcmV0dXJuIGYie3g6Z30iCgoKZGVmIHByaWNlX3Rl
eHQoZDogRHJ1ZykgLT4gc3RyOgogICAgaWYgZC5wcmljZV9taXNzaW5nIG9yIGQucHJpY2VfZWdwIGlzIE5vbmU6CiAgICAgICAg
cmV0dXJuICLYp9mE2LPYudixINi62YrYsSDZhdiq2KfYrSIKICAgIHRleHQgPSBmItin2YTYs9i52LEge19uKGQucHJpY2VfZWdw
KX0g2KzZhtmK2YciCiAgICBpZiBkLnByaWNlX3VwZGF0ZWRfYXQ6CiAgICAgICAgdGV4dCArPSBmIiAo2KLYrtixINiq2K3Yr9mK
2Ksg2YTZhNiz2LnYsSB7ZC5wcmljZV91cGRhdGVkX2F0Lmlzb2Zvcm1hdCgpfSkiCiAgICBpZiBkLnByaWNlX3N0YWxlOgogICAg
ICAgIHRleHQgKz0gItiMINmI2KfZhNiz2LnYsSDYr9mHINmC2K/ZitmFINmB2KrYo9mD2K8g2YXZhtmHINmB2Yog2KfZhNi12YrY
r9mE2YrYqSIKICAgIHJldHVybiB0ZXh0CgoKZGVmIGRydWdfZmFjdHMoZGI6IFNlc3Npb24sIGQ6IERydWcpIC0+IGxpc3RbRmFj
dF06CiAgICBpbmcgPSAiICsgIi5qb2luKGQuYWN0aXZlX2luZ3JlZGllbnRzIG9yIFtdKSBvciAi2LrZitixINmF2K3Yr9iv2Kki
CiAgICBwYXJ0cyA9IFtmItin2YTYp9iz2YU6IHtkLm5hbWVfZW59IiwgZiLYp9mE2YXYp9iv2Kkg2KfZhNmB2LnYp9mE2Kk6IHtp
bmd9Il0KICAgIGlmIGQuc3RyZW5ndGhfZGlzcGxheToKICAgICAgICBwYXJ0cy5hcHBlbmQoZiLYp9mE2KrYsdmD2YrYsjoge2Qu
c3RyZW5ndGhfZGlzcGxheX0iKQogICAgaWYgZC5kb3NhZ2VfZm9ybToKICAgICAgICBwYXJ0cy5hcHBlbmQoZiLYp9mE2LTZg9mE
OiB7Rk9STV9BUi5nZXQoZC5kb3NhZ2VfZm9ybSwgZC5kb3NhZ2VfZm9ybSl9IikKICAgIGZhY3RzID0gW0ZhY3QoIm5hbWUiLCAi
2IwgIi5qb2luKHBhcnRzKSArICIuIiksIEZhY3QoInByaWNlIiwgcHJpY2VfdGV4dChkKSArICIuIildCiAgICBpZiBkLnVzYWdl
X2FyOgogICAgICAgIHVzYWdlID0gZC51c2FnZV9hci5zdHJpcCgpCiAgICAgICAgaWYgbGVuKHVzYWdlKSA+IDQwMDoKICAgICAg
ICAgICAgdXNhZ2UgPSB1c2FnZVs6NDAwXS5yc3BsaXQoIiAiLCAxKVswXSArICLigKYiCiAgICAgICAgZmFjdHMuYXBwZW5kKEZh
Y3QoInVzYWdlIiwgZiLYp9mE2KfYs9iq2K7Yr9in2YU6IHt1c2FnZX0iKSkKICAgIGVsc2U6CiAgICAgICAgZmFjdHMuYXBwZW5k
KEZhY3QoInVzYWdlIiwgItmF2LnZhNmI2YXYp9iqINin2YTYp9iz2KrYrtiv2KfZhSDYutmK2LEg2YXYqtin2K3YqSDYrdin2YTZ
itinLiIpKQogICAgaWYgZC51bmF2YWlsYWJsZToKICAgICAgICBmYWN0cy5hcHBlbmQoRmFjdCgidW5hdmFpbGFibGUiLCAi2KfZ
hNmF2YbYqtisINiv2Ycg2YXYqti52YTZhSDYpdmG2Ycg2LrZitixINmF2KrYp9itINij2Ygg2YXZhNi62Yog2YHZiiDYp9mE2YXY
tdiv2LEuIikpCiAgICBmb3IgaSwgZmxhZyBpbiBlbnVtZXJhdGUoZ2V0X2ZsYWdzKGRiLCBkKSk6CiAgICAgICAgZmFjdHMuYXBw
ZW5kKEZhY3QoZiJmbGFne2l9IiwgZmxhZy5tZXNzYWdlX2FyKSkKICAgIHJldHVybiBmYWN0cwoKCmRlZiBhbHRlcm5hdGl2ZXNf
ZmFjdHMoZDogRHJ1ZywgcmVzOiBBbHRlcm5hdGl2ZXNSZXN1bHQpIC0+IGxpc3RbRmFjdF06CiAgICBpZiByZXMubm90ZSA9PSAi
SU5TVUZGSUNJRU5UX0RBVEEiOgogICAgICAgIHdoeSA9IFJFQVNPTl9BUi5nZXQocmVzLnJlYXNvbiBvciAiIiwgItin2YTYqNmK
2KfZhtin2Kog2YbYp9mC2LXYqSIpCiAgICAgICAgcmV0dXJuIFtGYWN0KCJpbnN1ZmZpY2llbnQiLCBmItmF2YHZiti0INio2YrY
p9mG2KfYqiDZg9mB2KfZitipINmG2YLYqtix2K0g2KjZh9inINio2K/ZitmEINii2YXZhiDZhNmAe2QubmFtZV9lbn0gKHt3aHl9
KS4g2KfYs9ij2YQg2KfZhNi12YrYr9mE2YouIildCiAgICBpZiByZXMubm90ZSA9PSAiTk9ORV9GT1VORCI6CiAgICAgICAgcmV0
dXJuIFtGYWN0KCJub25lIiwgZiLZhdmE2YLZitmG2KfYtCDYqNiv2YrZhCDYqNmG2YHYsyDYp9mE2YXYp9iv2Kkg2YjYp9mE2KrY
sdmD2YrYsiDZiNin2YTYtNmD2YQg2YTZgHtkLm5hbWVfZW59LiIpXQogICAgZmFjdHMgPSBbRmFjdCgiaW50cm8iLCBmItio2K/Y
p9im2YQge2QubmFtZV9lbn0g2KjZhtmB2LMg2KfZhNmF2KfYr9ipINin2YTZgdi52KfZhNipINmI2KfZhNiq2LHZg9mK2LIg2YjY
p9mE2LTZg9mEOiIpXQogICAgZm9yIGksIGFsdCBpbiBlbnVtZXJhdGUocmVzLmVxdWl2YWxlbnRzWzozXSk6CiAgICAgICAgbGlu
ZSA9IGYie2FsdC5uYW1lX2VufToge3ByaWNlX3RleHRfYWx0KGFsdCl9IgogICAgICAgIGlmIGFsdC5wcmljZV9kaWZmZXJlbmNl
X2VncCBpcyBub3QgTm9uZSBhbmQgYWx0LmlzX2NoZWFwZXIgaXMgbm90IE5vbmU6CiAgICAgICAgICAgIHVuaXQgPSBVTklUX0FS
LmdldChhbHQuY29tcGFyZV9iYXNpcyBvciAiIiwgItmI2K3Yr9ipIikKICAgICAgICAgICAgd29yZCA9ICLYo9ix2K7YtSIgaWYg
YWx0LmlzX2NoZWFwZXIgZWxzZSAi2KPYutmE2YkiCiAgICAgICAgICAgIGxpbmUgKz0gZiLYjCB7d29yZH0g2KjZgHtfbihhYnMo
YWx0LnByaWNlX2RpZmZlcmVuY2VfZWdwKSl9INis2YbZitmHINmE2YPZhCB7dW5pdH0iCiAgICAgICAgZWxzZToKICAgICAgICAg
ICAgbGluZSArPSAi2Iwg2YLYp9ix2YYg2KfZhNiz2LnYsSDZgdmKINin2YTYtdmK2K/ZhNmK2Kkg2YTYo9mGINin2YTZhdmC2KfY
sdmG2Kkg2YXYtCDZhdi22YXZiNmG2KkiCiAgICAgICAgZmFjdHMuYXBwZW5kKEZhY3QoZiJhbHR7aX0iLCBsaW5lICsgIi4iKSkK
ICAgIHJldHVybiBmYWN0cwoKCmRlZiBwcmljZV90ZXh0X2FsdChhbHQpIC0+IHN0cjoKICAgIGlmIGFsdC5wcmljZV9lZ3AgaXMg
Tm9uZToKICAgICAgICByZXR1cm4gItin2YTYs9i52LEg2LrZitixINmF2KrYp9itIgogICAgdGV4dCA9IGYi2KfZhNiz2LnYsSB7
X24oYWx0LnByaWNlX2VncCl9INis2YbZitmHIgogICAgaWYgYWx0LnByaWNlX3VwZGF0ZWRfYXQ6CiAgICAgICAgdGV4dCArPSBm
IiAo2KLYrtixINiq2K3Yr9mK2Ksge2FsdC5wcmljZV91cGRhdGVkX2F0fSkiCiAgICByZXR1cm4gdGV4dAoKCmRlZiBwcm9kdWN0
c19mb3JfaW5ncmVkaWVudChkYjogU2Vzc2lvbiwgaW5ncmVkaWVudF9rZXk6IHN0ciwgbGltaXQ6IGludCA9IDMpIC0+IGxpc3Rb
RHJ1Z106CiAgICByb3dzID0gZGIuc2NhbGFycygKICAgICAgICBzZWxlY3QoRHJ1Zykud2hlcmUoCiAgICAgICAgICAgIERydWcu
YWN0aXZlX2luZ3JlZGllbnRfa2V5ID09IGluZ3JlZGllbnRfa2V5LAogICAgICAgICAgICBEcnVnLmluX2NvcmUuaXNfKFRydWUp
LAogICAgICAgICAgICBEcnVnLnVuYXZhaWxhYmxlLmlzXyhGYWxzZSksCiAgICAgICAgICAgIERydWcucHJvZHVjdF90eXBlID09
ICJNRURJQ0lORSIsCiAgICAgICAgICAgIERydWcuZXF1aXZhbGVuY2Vfc3RhdHVzID09ICJPSyIsCiAgICAgICAgKQogICAgKS5h
bGwoKQogICAgcm93cy5zb3J0KGtleT1sYW1iZGEgZDogKGQucHJpY2VfbWlzc2luZywgZC5jb21wYXJlX3ByaWNlX2VncCBpcyBO
b25lLCBkLmNvbXBhcmVfcHJpY2VfZWdwIG9yIDApKQogICAgcmV0dXJuIHJvd3NbOmxpbWl0XQo=
'@
Write-ProjectFileB64 'backend/app/chat/tools.py' $b

# --- backend/app/chat/triage/__init__.py
Write-ProjectFile 'backend/app/chat/triage/__init__.py' ''

# --- backend/app/chat/triage/fsm.py
$c = @'
"""Triage state machine as a PURE function of (kb, symptom, answers).

No I/O, no model. It can run on the server (current) or be ported to the client so the
health profile never leaves the device (docs/DECISIONS.md, ADR-3).

Fail-closed: an "unknown" answer never makes anything safer. Unknown red flag -> hand-off;
unknown required fact -> that candidate is excluded."""

from dataclasses import dataclass, field
from typing import Literal

from .kb import Question, TriageKB

VALID_ANSWERS = {"yes", "no", "unknown"}


@dataclass
class Step:
    kind: Literal["QUESTION", "EMERGENCY", "HANDOFF", "RESULT", "UNAVAILABLE"]
    question: Question | None = None
    reason: str | None = None
    eligible: list[str] = field(default_factory=list)
    excluded: list[tuple[str, str]] = field(default_factory=list)  # (ingredient, reason_ar)


def next_step(kb: TriageKB, symptom_id: str, answers: dict[str, str]) -> Step:
    sym = kb.symptoms.get(symptom_id)
    if sym is None:
        return Step("UNAVAILABLE")

    flags = [rf for rf in kb.red_flags if "*" in rf.symptom_ids or symptom_id in rf.symptom_ids]
    for rf in flags:
        if answers.get(rf.id) == "yes":
            return Step("EMERGENCY", reason=rf.id)
    for rf in flags:
        ans = answers.get(rf.id)
        if ans is None:
            return Step("QUESTION", question=Question(rf.id, rf.text_ar))
        if ans == "unknown":
            return Step("HANDOFF", reason=f"RED_FLAG_UNKNOWN:{rf.id}")

    for q in (q for q in kb.questions.values() if q.gate):
        ans = answers.get(q.id)
        if ans is None:
            return Step("QUESTION", question=q)
        if ans == "unknown" or ans in q.handoff_if:
            return Step("HANDOFF", reason=f"GATE:{q.id}")

    needed: list[str] = []
    for ing in sym.candidates:
        for fact in kb.rules[ing].requires:
            if fact not in needed:
                needed.append(fact)
    for fact in needed:
        if fact not in answers:
            return Step("QUESTION", question=kb.questions[fact])

    eligible: list[str] = []
    excluded: list[tuple[str, str]] = []
    for ing in sym.candidates:
        rule = kb.rules[ing]
        if any(answers.get(f) == "unknown" for f in rule.requires):
            excluded.append((ing, "UNKNOWN_FACT"))
            continue
        hit = next((f for f, v in rule.exclude_if if answers.get(f) == v), None)
        if hit:
            excluded.append((ing, rule.reason_ar or f"EXCLUDED:{hit}"))
        else:
            eligible.append(ing)
    if not eligible:
        return Step("HANDOFF", reason="NO_ELIGIBLE_OPTION", excluded=excluded)
    return Step("RESULT", eligible=eligible, excluded=excluded)
'@
Write-ProjectFile 'backend/app/chat/triage/fsm.py' $c

# --- backend/app/chat/triage/kb.py
$c = @'
"""Triage knowledge base loader.

Only REVIEWED entries are loaded (review.reviewed_by + review.reviewed_at). Candidates must
be in the EDA OTC whitelist and have a reviewed rule. Anything invalid is dropped and
reported in kb.warnings. With allow_unreviewed=True (development only) unreviewed entries
load too, and kb.has_unreviewed is set. See docs/SAFETY.md."""

import csv
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ...engines.text_norm import normalize


@dataclass(frozen=True)
class Question:
    id: str
    text_ar: str
    gate: bool = False
    handoff_if: tuple[str, ...] = ()


@dataclass(frozen=True)
class RedFlag:
    id: str
    text_ar: str
    symptom_ids: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    ingredient: str
    requires: tuple[str, ...]
    exclude_if: tuple[tuple[str, str], ...]
    reason_ar: str


@dataclass(frozen=True)
class Symptom:
    id: str
    name_ar: str
    synonyms: tuple[str, ...]
    candidates: tuple[str, ...]


@dataclass
class TriageKB:
    questions: dict[str, Question] = field(default_factory=dict)
    red_flags: list[RedFlag] = field(default_factory=list)
    symptoms: dict[str, Symptom] = field(default_factory=dict)
    rules: dict[str, Rule] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    has_unreviewed: bool = False

    @property
    def available(self) -> bool:
        return bool(self.symptoms)

    def known_fact_ids(self) -> set[str]:
        return set(self.questions) | {rf.id for rf in self.red_flags}

    def find_symptom(self, text: str) -> Symptom | None:
        t = f" {normalize(text, strip_definite_article=False)} "
        for sym in self.symptoms.values():
            for syn in sym.synonyms:
                if f" {syn} " in t or syn in t:
                    return sym
        return None


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_otc(path: str | Path) -> set[str]:
    p = Path(path)
    if not p.exists():
        return set()
    with p.open(encoding="utf-8-sig", newline="") as fh:
        return {row["active_ingredient_key"].strip() for row in csv.DictReader(fh)
                if row.get("active_ingredient_key", "").strip()}


def _reviewed(entry: dict) -> bool:
    review = entry.get("review") or {}
    return bool(review.get("reviewed_by")) and bool(review.get("reviewed_at"))


def load_kb(triage_dir: str | Path, otc_path: str | Path, allow_unreviewed: bool = False) -> TriageKB:
    base = Path(triage_dir)
    kb = TriageKB()
    otc = load_otc(otc_path)

    def accept(entry: dict, label: str) -> bool:
        if _reviewed(entry):
            return True
        if allow_unreviewed:
            kb.has_unreviewed = True
            return True
        kb.warnings.append(f"{label}: dropped (not reviewed)")
        return False

    for q in (_load_yaml(base / "question_bank.yaml").get("questions") or []):
        if accept(q, f"question {q.get('id')}"):
            kb.questions[q["id"]] = Question(
                id=q["id"],
                text_ar=q["text_ar"],
                gate=bool(q.get("gate", False)),
                handoff_if=tuple(q.get("handoff_if") or ()),
            )

    for rf in (_load_yaml(base / "red_flags.yaml").get("red_flags") or []):
        if accept(rf, f"red_flag {rf.get('id')}"):
            kb.red_flags.append(
                RedFlag(rf["id"], rf["text_ar"], tuple(rf.get("symptom_ids") or ("*",)))
            )

    rules_doc = _load_yaml(base / "rules.yaml")
    for r in (rules_doc.get("rules") or []):
        label = f"rule {r.get('ingredient')}"
        if not accept(r, label):
            continue
        requires = tuple(r.get("requires") or ())
        exclude = tuple((e["fact"], str(e["value"])) for e in (r.get("exclude_if") or []))
        if r["ingredient"] not in otc:
            kb.warnings.append(f"{label}: dropped (not in OTC whitelist)")
        elif any(f not in kb.questions for f in requires):
            kb.warnings.append(f"{label}: dropped (requires an unknown question)")
        elif any(f not in requires for f, _ in exclude):
            kb.warnings.append(f"{label}: dropped (exclude_if fact not in requires)")
        else:
            kb.rules[r["ingredient"]] = Rule(r["ingredient"], requires, exclude, r.get("reason_ar", ""))

    for s in (rules_doc.get("symptoms") or []):
        label = f"symptom {s.get('id')}"
        if not accept(s, label):
            continue
        candidates = tuple(c for c in (s.get("candidates") or []) if c in kb.rules)
        if not candidates:
            kb.warnings.append(f"{label}: dropped (no valid candidates)")
            continue
        kb.symptoms[s["id"]] = Symptom(
            id=s["id"],
            name_ar=s.get("name_ar", s["id"]),
            synonyms=tuple(normalize(x, strip_definite_article=False) for x in s.get("synonyms_ar") or ()),
            candidates=candidates,
        )
    return kb
'@
Write-ProjectFile 'backend/app/chat/triage/kb.py' $c

# --- backend/app/chat/verifier.py
$c = @'
"""Answer verification: every number and every Latin token in a sentence must appear in
one of the facts it cites (PRD 8.5). On failure the caller falls back to the extractive
answer built directly from the facts."""

import re
from dataclasses import dataclass

from ..engines.text_norm import normalize

_NUM = re.compile(r"\d+(?:\.\d+)?")
_LATIN = re.compile(r"[a-z][a-z\-]{2,}")


@dataclass(frozen=True)
class Fact:
    id: str
    text: str


@dataclass(frozen=True)
class Sentence:
    text: str
    fact_ids: tuple[str, ...]


def _numbers(text: str) -> set[str]:
    return set(_NUM.findall(normalize(text, strip_definite_article=False)))


def _latin(text: str) -> set[str]:
    return set(_LATIN.findall(text.lower()))


def verify(sentences: list[Sentence], facts: list[Fact]) -> tuple[bool, list[str]]:
    by_id = {f.id: f for f in facts}
    errors: list[str] = []
    for i, s in enumerate(sentences):
        if not s.fact_ids:
            errors.append(f"sentence {i}: no fact cited")
            continue
        missing = [fid for fid in s.fact_ids if fid not in by_id]
        if missing:
            errors.append(f"sentence {i}: unknown fact ids {missing}")
            continue
        cited = " ".join(by_id[fid].text for fid in s.fact_ids)
        extra_nums = _numbers(s.text) - _numbers(cited)
        if extra_nums:
            errors.append(f"sentence {i}: ungrounded numbers {sorted(extra_nums)}")
        extra_words = _latin(s.text) - _latin(cited)
        if extra_words:
            errors.append(f"sentence {i}: ungrounded words {sorted(extra_words)}")
    return (not errors, errors)
'@
Write-ProjectFile 'backend/app/chat/verifier.py' $c

# --- backend/app/config.py
$c = @'
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | test | production
    database_url: str = "sqlite:///./dawai.db"
    cors_origins: str = "http://localhost:5173"
    api_prefix: str = "/api/v1"
    rate_limit_per_minute: int = 120

    # Triage knowledge base (reviewed medical content). See docs/SAFETY.md.
    triage_dir: str = str(REPO_ROOT / "data" / "triage")
    otc_whitelist_path: str = str(REPO_ROOT / "data" / "safety" / "otc_ingredients.csv")
    allow_unreviewed_rules: bool = False  # NEVER true in production

    # Verify the real number with the team before launch.
    emergency_number: str = "123"

    llm_provider: str = "none"  # none | <provider id> (see app/chat/composer.py)

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
'@
Write-ProjectFile 'backend/app/config.py' $c

# --- backend/app/database.py
$c = @'
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> Engine:
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, pool_pre_ping=True, **kwargs)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'@
Write-ProjectFile 'backend/app/database.py' $c

# --- backend/app/engines/__init__.py
Write-ProjectFile 'backend/app/engines/__init__.py' ''

# --- backend/app/engines/matcher.py
$c = @'
"""Search: exact -> prefix -> fuzzy (RapidFuzz). All names are held in memory."""

from dataclasses import dataclass, field

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug
from .text_norm import normalize

CONFIDENT = 90.0  # >= : confident match (proposed, tune with fixtures)
SUGGEST = 70.0  # 70-89: suggestions + did_you_mean; below: not returned


@dataclass
class MatchItem:
    drug_id: int
    score: float
    matched_on: str  # name_en | name_ar | active_ingredient


@dataclass
class SearchResult:
    query: str
    normalized_query: str
    items: list[MatchItem] = field(default_factory=list)
    did_you_mean_id: int | None = None

    @property
    def confident(self) -> bool:
        return bool(self.items) and self.items[0].score >= CONFIDENT


class Matcher:
    def __init__(self, rows: list[tuple[int, str | None, str | None, str | None]]):
        """rows: (id, name_normalized, name_ar_normalized, active_ingredient_key)."""
        self._ids: list[int] = []
        self._en: list[str] = []
        self._ar: list[str] = []
        self._ingredients: dict[str, list[int]] = {}
        self._brands: dict[str, list[int]] = {}  # first token of a name -> drug ids
        for drug_id, name_en_norm, name_ar_norm, ingredient_key in rows:
            self._ids.append(drug_id)
            self._en.append(name_en_norm or "")
            self._ar.append(name_ar_norm or "")
            for nm in (name_en_norm, name_ar_norm):
                first = (nm or "").split(" ")[0]
                if len(first) >= 3:
                    self._brands.setdefault(first, []).append(drug_id)
            if ingredient_key:
                key = normalize(ingredient_key.replace("+", " "), strip_definite_article=False)
                self._ingredients.setdefault(key, []).append(drug_id)
        self._ingredient_keys = list(self._ingredients)
        self._brand_keys = list(self._brands)

    @classmethod
    def from_session(cls, db: Session) -> "Matcher":
        stmt = select(
            Drug.id, Drug.name_normalized, Drug.name_ar_normalized, Drug.active_ingredient_key
        )
        return cls([tuple(r) for r in db.execute(stmt).all()])  # type: ignore[misc]

    def __len__(self) -> int:
        return len(self._ids)

    def search(self, query: str, limit: int = 10) -> SearchResult:
        nq = normalize(query)
        result = SearchResult(query=query, normalized_query=nq)
        if len(nq) < 2:
            return result

        best: dict[int, MatchItem] = {}

        def offer(drug_id: int, score: float, matched_on: str) -> None:
            cur = best.get(drug_id)
            if cur is None or score > cur.score:
                best[drug_id] = MatchItem(drug_id, score, matched_on)

        for i, (en, ar) in enumerate(zip(self._en, self._ar, strict=True)):
            if en == nq:
                offer(self._ids[i], 100.0, "name_en")
            elif ar and ar == nq:
                offer(self._ids[i], 100.0, "name_ar")
            elif en.startswith(nq):
                offer(self._ids[i], 95.0, "name_en")
            elif ar and ar.startswith(nq):
                offer(self._ids[i], 95.0, "name_ar")

        if len(best) < limit:
            for choices, label in ((self._en, "name_en"), (self._ar, "name_ar")):
                for _name, score, idx in process.extract(
                    nq, choices, scorer=fuzz.WRatio, limit=limit * 3, score_cutoff=SUGGEST
                ):
                    if choices[idx]:
                        offer(self._ids[idx], float(score), label)
            first = nq.split(" ")[0]
            if len(first) >= 3:  # brand-token fuzzy: "pandol" -> "panadol"
                for _b, score, idx in process.extract(
                    first, self._brand_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
                ):
                    for drug_id in self._brands[self._brand_keys[idx]][: limit * 2]:
                        offer(drug_id, float(score), "name_en")
            for _key, score, idx in process.extract(
                nq, self._ingredient_keys, scorer=fuzz.ratio, limit=5, score_cutoff=SUGGEST
            ):
                for drug_id in self._ingredients[self._ingredient_keys[idx]][: limit * 2]:
                    offer(drug_id, float(score), "active_ingredient")

        name_len = {self._ids[i]: len(self._en[i]) for i in range(len(self._ids))}
        ranked = sorted(
            best.values(),
            key=lambda m: (-m.score, m.matched_on == "active_ingredient", name_len[m.drug_id]),
        )
        result.items = ranked[:limit]
        if result.items and SUGGEST <= result.items[0].score < CONFIDENT:
            result.did_you_mean_id = result.items[0].drug_id
        return result
'@
Write-ProjectFile 'backend/app/engines/matcher.py' $c

# --- backend/app/engines/safety.py
$c = @'
"""Safety flags. Text is copied from patient_safety_flags; never generated or rewritten."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Drug, SafetyFlag
from ..schemas import SafetyFlagOut


def get_flags(db: Session, drug: Drug) -> list[SafetyFlagOut]:
    keys = {k for k in (drug.active_ingredients or []) if k}
    if drug.active_ingredient_key:
        keys.add(drug.active_ingredient_key)
    if not keys:
        return []
    rows = db.scalars(select(SafetyFlag).where(SafetyFlag.match_ingredient_key.in_(keys))).all()
    out: list[SafetyFlagOut] = []
    for row in rows:
        if row.flag_type == "DO_NOT_CRUSH":
            if row.match_release_type and row.match_release_type != drug.release_type:
                continue
            if row.match_dosage_form and row.match_dosage_form != drug.dosage_form:
                continue
        out.append(
            SafetyFlagOut(
                type=row.flag_type,
                severity=row.severity,
                message_ar=row.message_ar,
                message_en=row.message_en,
                source=row.source,
                verification_status=row.verification_status,
            )
        )
    return out
'@
Write-ProjectFile 'backend/app/engines/safety.py' $c

# --- backend/app/engines/serializers.py
$c = @'
from ..models import Drug


def summary_fields(d: Drug) -> dict:
    return {
        "id": d.id,
        "name_en": d.name_en,
        "name_ar": d.name_ar,
        "active_ingredients": list(d.active_ingredients or []),
        "strength_display": d.strength_display,
        "dosage_form": d.dosage_form,
        "release_type": d.release_type,
        "price_egp": None if d.price_missing else d.price_egp,
        "price_updated_at": d.price_updated_at.isoformat() if d.price_updated_at else None,
        "price_stale": bool(d.price_stale),
        "manufacturer": d.manufacturer,
        "in_core": bool(d.in_core),
    }


def detail_fields(d: Drug) -> dict:
    return {**summary_fields(d), "category": d.category, "usage_ar": d.usage_ar,
            "unavailable": bool(d.unavailable)}
'@
Write-ProjectFile 'backend/app/engines/serializers.py' $c

# --- backend/app/engines/substitute.py
$c = @'
"""Equivalents and alternatives. Grades come from stored fields only (never from AI).

A: same equivalence_key (ingredient set, strength, form group, release type, route)
B: same ingredients, form and release type, different strength
C: same ingredients, different form or different release type
D: different ingredient in the same category (needs a doctor's decision)
IR and XR are never grade A. A drug that cannot be graded safely returns INSUFFICIENT_DATA.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import DatasetMeta, Drug
from ..schemas import AlternativeItem, Evidence
from .safety import get_flags
from .serializers import summary_fields

CAPS = {"A": 30, "B": 10, "C": 10, "D": 20}

REASONS = {
    "NO_STRENGTH": "STRENGTH_UNPARSED",
    "NO_FORM": "FORM_UNKNOWN",
    "NO_ROUTE": "ROUTE_UNKNOWN",
    "NO_INGREDIENT": "INGREDIENT_UNKNOWN",
    "NO_RELEASE": "RELEASE_UNKNOWN",
    "RELEASE_RISK": "RELEASE_UNCERTAIN",
    "COMBO_STRENGTH_UNMAPPED": "COMBINATION_STRENGTH_UNPARSED",
    "ACTIVE_CONFLICT": "SOURCES_DISAGREE_ON_INGREDIENTS",
    "STRENGTH_CONFLICT": "SOURCES_DISAGREE_ON_STRENGTH",
    "POSSIBLE_DUPLICATE": "POSSIBLE_DUPLICATE_ROW",
    "UNAVAILABLE_MARKER": "PRODUCT_UNAVAILABLE",
    "NOT_MEDICINE": "NOT_A_MEDICINE",
}


@dataclass
class AlternativesResult:
    equivalents: list[AlternativeItem] = field(default_factory=list)
    related: list[AlternativeItem] = field(default_factory=list)
    therapeutic: list[AlternativeItem] = field(default_factory=list)
    note: str | None = None  # INSUFFICIENT_DATA | NONE_FOUND | None
    reason: str | None = None


def _sort_key(d: Drug) -> tuple:
    cp = d.compare_price_egp
    return (d.price_missing or d.price_egp is None, cp is None, cp or 0.0, d.price_egp or 0.0)


def _price_compare(base: Drug, cand: Drug) -> tuple[float | None, float | None, bool | None, str | None]:
    """Per-unit comparison, only when both prices are fresh and comparable."""
    if (
        base.compare_price_egp is None
        or cand.compare_price_egp is None
        or base.price_missing
        or cand.price_missing
    ):
        return None, None, None, "PRICE_MISSING"
    if base.compare_basis != cand.compare_basis:
        return None, None, None, "BASIS_MISMATCH"
    if base.price_stale or cand.price_stale or not (base.savings_allowed and cand.savings_allowed):
        return None, None, None, "STALE_PRICE"
    diff = round(cand.compare_price_egp - base.compare_price_egp, 2)
    pct = round(diff / base.compare_price_egp * 100, 1) if base.compare_price_egp else None
    return diff, pct, diff < 0, None


def _matched_fields(base: Drug, cand: Drug) -> dict[str, bool]:
    return {
        "active_ingredient": base.active_ingredient_key == cand.active_ingredient_key,
        "strength": base.strength_key is not None and base.strength_key == cand.strength_key,
        "dosage_form": base.dosage_form == cand.dosage_form,
        "release_type": base.release_type == cand.release_type,
        "route": base.route == cand.route,
    }


def _item(db: Session, base: Drug, cand: Drug, grade: str, meta: DatasetMeta | None) -> AlternativeItem:
    diff, pct, cheaper, note = _price_compare(base, cand)
    return AlternativeItem(
        **summary_fields(cand),
        match_grade=grade,
        compare_basis=cand.compare_basis,
        compare_price_egp=cand.compare_price_egp,
        price_difference_egp=diff,
        price_difference_pct=pct,
        is_cheaper=cheaper,
        price_note=note,
        safety_flags=get_flags(db, cand),
        evidence=Evidence(
            data_source=meta.data_source if meta else "unknown",
            data_updated_at=(
                cand.price_updated_at.isoformat() if cand.price_updated_at else None
            ),
            verification_status="PRELIMINARY",
            bioequivalence="NOT_VERIFIED",
            matched_fields=_matched_fields(base, cand),
        ),
    )


def find_alternatives(db: Session, drug: Drug) -> AlternativesResult:
    res = AlternativesResult()
    if not drug.equivalence_key:
        res.note = "INSUFFICIENT_DATA"
        res.reason = REASONS.get(drug.equivalence_status or "", "NOT_GRADEABLE")
        return res

    meta = db.get(DatasetMeta, 1)
    base_filter = (Drug.id != drug.id, Drug.in_core.is_(True), Drug.unavailable.is_(False))

    a_rows = sorted(
        db.scalars(select(Drug).where(Drug.equivalence_key == drug.equivalence_key, *base_filter)),
        key=_sort_key,
    )[: CAPS["A"]]
    a_ids = {r.id for r in a_rows}
    res.equivalents = [_item(db, drug, r, "A", meta) for r in a_rows]

    if drug.active_ingredient_key:
        same_ing = db.scalars(
            select(Drug).where(
                Drug.active_ingredient_key == drug.active_ingredient_key,
                Drug.product_type == "MEDICINE",
                *base_filter,
            )
        ).all()
        b_rows, c_rows = [], []
        for r in same_ing:
            if r.id in a_ids:
                continue
            same_form = r.dosage_form == drug.dosage_form
            same_release = r.release_type == drug.release_type
            if same_form and same_release:
                if r.strength_key and drug.strength_key and r.strength_key != drug.strength_key:
                    b_rows.append(r)
            else:
                c_rows.append(r)
        res.related = [
            _item(db, drug, r, "B", meta) for r in sorted(b_rows, key=_sort_key)[: CAPS["B"]]
        ] + [_item(db, drug, r, "C", meta) for r in sorted(c_rows, key=_sort_key)[: CAPS["C"]]]

    if drug.category:
        d_rows = db.scalars(
            select(Drug).where(
                Drug.category == drug.category,
                Drug.active_ingredient_key.is_not(None),
                Drug.active_ingredient_key != drug.active_ingredient_key,
                Drug.product_type == "MEDICINE",
                *base_filter,
            )
        ).all()
        res.therapeutic = [
            _item(db, drug, r, "D", meta) for r in sorted(d_rows, key=_sort_key)[: CAPS["D"]]
        ]

    if not res.equivalents:
        res.note = "NONE_FOUND"
    return res
'@
Write-ProjectFile 'backend/app/engines/substitute.py' $c

# --- backend/app/engines/text_norm.py
$c = @'
"""Query/name normalization. Applied identically to stored names and to queries."""

import re

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_PUNCT = re.compile(r"[^\w\s]|_", re.UNICODE)
_SPACES = re.compile(r"\s+")
_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)
_LETTERS = str.maketrans(
    {
        "\u0623": "\u0627",  # alef with hamza above -> alef
        "\u0625": "\u0627",  # alef with hamza below -> alef
        "\u0622": "\u0627",  # alef with madda -> alef
        "\u0671": "\u0627",  # alef wasla -> alef
        "\u0649": "\u064a",  # alef maqsura -> ya
        "\u0629": "\u0647",  # ta marbuta -> ha
        "\u0624": "\u0648",  # waw with hamza -> waw
        "\u0626": "\u064a",  # ya with hamza -> ya
    }
)
_ARABIC_DECIMAL = str.maketrans({"\u066b": ".", "\u066c": ","})


def normalize(text: str | None, strip_definite_article: bool = True) -> str:
    """Lower-case, strip diacritics/tatweel, unify Arabic letters and digits.

    strip_definite_article trims a leading Arabic definite article per token when at least
    three characters remain (proposed rule; applied to names AND queries). Guardrails use
    strip_definite_article=False so their patterns stay simple.
    """
    if not text:
        return ""
    t = text.lower().translate(_ARABIC_DECIMAL)
    t = _DIACRITICS.sub("", t).replace("\u0640", "")
    t = t.translate(_LETTERS).translate(_DIGITS)
    t = _PUNCT.sub(" ", t)
    t = _SPACES.sub(" ", t).strip()
    if strip_definite_article:
        tokens = [
            tok[2:] if tok.startswith("\u0627\u0644") and len(tok) - 2 >= 3 else tok
            for tok in t.split(" ")
        ]
        t = " ".join(tokens)
    return t
'@
Write-ProjectFile 'backend/app/engines/text_norm.py' $c

# --- backend/app/errors.py
$c = @'
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("dawai")

STATUS_CODES = {
    400: "BAD_REQUEST",
    404: "NOT_FOUND",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    501: "NOT_IMPLEMENTED",
    503: "SERVICE_UNAVAILABLE",
}


class AppError(Exception):
    def __init__(
        self, status: int, code: str, message: str, details: list[dict] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or []


def error_response(status: int, code: str, message: str, details=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "success": False,
            "error": {"code": code, "message": message, "details": details or []},
        },
    )


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return error_response(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
            for e in exc.errors()
        ]
        return error_response(
            422, "VALIDATION_ERROR", "The request contains invalid fields.", details
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = STATUS_CODES.get(exc.status_code, "ERROR")
        return error_response(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        # Log type + request id only: never message content, stack traces go to logs not clients.
        log.exception("unhandled error request_id=%s", getattr(request.state, "request_id", "-"))
        return error_response(500, "INTERNAL_ERROR", "Something went wrong. Please try again.")
'@
Write-ProjectFile 'backend/app/errors.py' $c

# --- backend/app/main.py
$c = @'
import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .chat.triage.kb import load_kb
from .config import get_settings
from .database import Base, SessionLocal, engine
from .engines.matcher import Matcher
from .errors import error_response, install_error_handlers

log = logging.getLogger("dawai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.is_production:
        Base.metadata.create_all(engine)  # production: use migrations (docs/DECISIONS.md)
    with SessionLocal() as db:
        app.state.matcher = Matcher.from_session(db)
    kb = load_kb(settings.triage_dir, settings.otc_whitelist_path, settings.allow_unreviewed_rules)
    if settings.is_production and kb.has_unreviewed:
        raise RuntimeError("Unreviewed triage content must not load in production.")
    for w in kb.warnings:
        log.warning("triage kb: %s", w)
    app.state.triage_kb = kb
    log.info("ready: %d drugs, %d symptoms", len(app.state.matcher), len(kb.symptoms))
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Dawai API", version="0.3.0", lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
    )
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

    hits: dict[str, deque] = defaultdict(deque)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        path = request.url.path
        if not path.endswith("/health"):
            # In-memory limiter: fine for one instance. Use the gateway/Redis in production.
            ip = request.client.host if request.client else "unknown"
            window = hits[ip]
            now = time.monotonic()
            while window and now - window[0] > 60:
                window.popleft()
            if len(window) >= settings.rate_limit_per_minute:
                return error_response(429, "RATE_LIMITED", "Too many requests. Please slow down.")
            window.append(now)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(router, prefix=settings.api_prefix)
    return app


app = create_app()
'@
Write-ProjectFile 'backend/app/main.py' $c

# --- backend/app/models.py
$c = @'
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Drug(Base):
    """One commercial product row (brand, strength, form, pack)."""

    __tablename__ = "drugs_normalized"

    # Public integer id derived from the stable source hash (see scripts/load_data.stable_id).
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    product_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name_en: Mapped[str] = mapped_column(String(300))
    name_ar: Mapped[str | None] = mapped_column(String(300), nullable=True)
    name_normalized: Mapped[str] = mapped_column(String(300), index=True)
    name_ar_normalized: Mapped[str | None] = mapped_column(String(300), nullable=True)

    product_type: Mapped[str] = mapped_column(String(20), index=True, default="UNKNOWN")
    active_ingredient_key: Mapped[str | None] = mapped_column(
        String(500), index=True, nullable=True
    )
    active_ingredients: Mapped[list] = mapped_column(JSON, default=list)

    strength_display: Mapped[str | None] = mapped_column(String(120), nullable=True)
    strength_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    dosage_form: Mapped[str | None] = mapped_column(String(40), nullable=True)
    release_type: Mapped[str] = mapped_column(String(20), default="UNSPECIFIED")
    release_assumed: Mapped[bool] = mapped_column(Boolean, default=False)
    route: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # NULL means unknown, never 0.
    price_egp: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_missing: Mapped[bool] = mapped_column(Boolean, default=False)
    price_updated_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    price_stale: Mapped[bool] = mapped_column(Boolean, default=True)
    savings_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    compare_basis: Mapped[str | None] = mapped_column(String(20), nullable=True)
    compare_price_egp: Mapped[float | None] = mapped_column(Float, nullable=True)

    manufacturer: Mapped[str | None] = mapped_column(String(300), nullable=True)
    category: Mapped[str | None] = mapped_column(String(300), index=True, nullable=True)
    usage_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    pharmacology_en: Mapped[str | None] = mapped_column(Text, nullable=True)

    equivalence_key: Mapped[str | None] = mapped_column(String(600), index=True, nullable=True)
    equivalence_status: Mapped[str | None] = mapped_column(String(40), nullable=True)

    in_core: Mapped[bool] = mapped_column(Boolean, default=True)
    unavailable: Mapped[bool] = mapped_column(Boolean, default=False)
    possible_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)

    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    data_sources: Mapped[str | None] = mapped_column(String(100), nullable=True)


class SafetyFlag(Base):
    """Fixed, team-written, pharmacist-reviewed safety texts. Never AI generated."""

    __tablename__ = "patient_safety_flags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flag_type: Mapped[str] = mapped_column(String(20), index=True)  # NTI | DO_NOT_CRUSH
    match_ingredient_key: Mapped[str] = mapped_column(String(300), index=True)
    match_release_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    match_dosage_form: Mapped[str | None] = mapped_column(String(40), nullable=True)
    severity: Mapped[str] = mapped_column(String(10), default="CAUTION")  # INFO | CAUTION
    message_ar: Mapped[str] = mapped_column(Text)
    message_en: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(String(30), default="PRELIMINARY")
    reviewed_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class DatasetMeta(Base):
    __tablename__ = "dataset_meta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data_source: Mapped[str] = mapped_column(String(200))
    license_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_updated_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    loaded_at: Mapped[datetime] = mapped_column(DateTime)
    row_count: Mapped[int] = mapped_column(Integer)
    version: Mapped[str] = mapped_column(String(40))
'@
Write-ProjectFile 'backend/app/models.py' $c

# --- backend/app/schemas.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiUHlkYW50aWMgY29udHJhY3QuIGZyb250ZW5kL3NyYy90eXBlcy9hcGkudHMgbXVzdCBtaXJyb3IgdGhlc2UgZmllbGQgZm9y
IGZpZWxkLiIiIgoKZnJvbSB0eXBpbmcgaW1wb3J0IEdlbmVyaWMsIFR5cGVWYXIKCmZyb20gcHlkYW50aWMgaW1wb3J0IEJhc2VN
b2RlbCwgRmllbGQKClQgPSBUeXBlVmFyKCJUIikKCkRJU0NMQUlNRVJfQVIgPSAoCiAgICAi2KfZhNmF2LnZhNmI2YXYp9iqINiv
2Yog2YTZhNil2LHYtNin2K8g2YHZgti3LiDYp9iz2KrYtNmK2LEg2KfZhNi12YrYr9mE2Yog2KPZiCDYp9mE2K/Zg9iq2YjYsSDZ
gtio2YQg2KrYutmK2YrYsSDYo9mKINiv2YjYp9ih2IwgIgogICAgItmI2KrYo9mD2K8g2YXZhiDYp9mE2LPYudixINmB2Yog2KfZ
hNi12YrYr9mE2YrYqS4iCikKRElTQ0xBSU1FUl9FTiA9ICgKICAgICJUaGlzIGluZm9ybWF0aW9uIGlzIGZvciBndWlkYW5jZSBv
bmx5LiBDb25zdWx0IHlvdXIgcGhhcm1hY2lzdCBvciBkb2N0b3IgYmVmb3JlICIKICAgICJjaGFuZ2luZyBhbnkgbWVkaWNpbmUs
IGFuZCBjb25maXJtIHRoZSBwcmljZSBhdCB0aGUgcGhhcm1hY3kuIgopCgoKY2xhc3MgRW52ZWxvcGUoQmFzZU1vZGVsLCBHZW5l
cmljW1RdKToKICAgIHN1Y2Nlc3M6IGJvb2wgPSBUcnVlCiAgICBkYXRhOiBUCgoKY2xhc3MgRXJyb3JEZXRhaWwoQmFzZU1vZGVs
KToKICAgIGZpZWxkOiBzdHIgfCBOb25lID0gTm9uZQogICAgbWVzc2FnZTogc3RyCgoKY2xhc3MgRXJyb3JCb2R5KEJhc2VNb2Rl
bCk6CiAgICBjb2RlOiBzdHIKICAgIG1lc3NhZ2U6IHN0cgogICAgZGV0YWlsczogbGlzdFtFcnJvckRldGFpbF0gPSBbXQoKCmNs
YXNzIEVycm9yRW52ZWxvcGUoQmFzZU1vZGVsKToKICAgIHN1Y2Nlc3M6IGJvb2wgPSBGYWxzZQogICAgZXJyb3I6IEVycm9yQm9k
eQoKCmNsYXNzIERpc2NsYWltZXIoQmFzZU1vZGVsKToKICAgIG1lc3NhZ2VfYXI6IHN0ciA9IERJU0NMQUlNRVJfQVIKICAgIG1l
c3NhZ2VfZW46IHN0ciA9IERJU0NMQUlNRVJfRU4KCgpjbGFzcyBEcnVnU3VtbWFyeShCYXNlTW9kZWwpOgogICAgaWQ6IGludAog
ICAgbmFtZV9lbjogc3RyCiAgICBuYW1lX2FyOiBzdHIgfCBOb25lCiAgICBhY3RpdmVfaW5ncmVkaWVudHM6IGxpc3Rbc3RyXQog
ICAgc3RyZW5ndGhfZGlzcGxheTogc3RyIHwgTm9uZQogICAgZG9zYWdlX2Zvcm06IHN0ciB8IE5vbmUKICAgIHJlbGVhc2VfdHlw
ZTogc3RyICAjIElNTUVESUFURSB8IEVYVEVOREVEIHwgVU5TUEVDSUZJRUQKICAgIHByaWNlX2VncDogZmxvYXQgfCBOb25lICAj
IG51bGwgPSBub3QgYXZhaWxhYmxlLCBuZXZlciAwCiAgICBwcmljZV91cGRhdGVkX2F0OiBzdHIgfCBOb25lCiAgICBwcmljZV9z
dGFsZTogYm9vbAogICAgbWFudWZhY3R1cmVyOiBzdHIgfCBOb25lCiAgICBpbl9jb3JlOiBib29sCgoKY2xhc3MgU2FmZXR5Rmxh
Z091dChCYXNlTW9kZWwpOgogICAgdHlwZTogc3RyICAjIE5USSB8IERPX05PVF9DUlVTSAogICAgc2V2ZXJpdHk6IHN0ciAgIyBJ
TkZPIHwgQ0FVVElPTgogICAgbWVzc2FnZV9hcjogc3RyCiAgICBtZXNzYWdlX2VuOiBzdHIKICAgIHNvdXJjZTogc3RyCiAgICB2
ZXJpZmljYXRpb25fc3RhdHVzOiBzdHIKCgpjbGFzcyBEcnVnRGV0YWlsKERydWdTdW1tYXJ5KToKICAgIGNhdGVnb3J5OiBzdHIg
fCBOb25lCiAgICB1c2FnZV9hcjogc3RyIHwgTm9uZQogICAgdW5hdmFpbGFibGU6IGJvb2wKCgpjbGFzcyBTZWFyY2hJdGVtKERy
dWdTdW1tYXJ5KToKICAgIG1hdGNoX3Njb3JlOiBmbG9hdAogICAgbWF0Y2hlZF9vbjogc3RyCgoKY2xhc3MgU2VhcmNoUmVzcG9u
c2UoQmFzZU1vZGVsKToKICAgIHF1ZXJ5OiBzdHIKICAgIG5vcm1hbGl6ZWRfcXVlcnk6IHN0cgogICAgZGlkX3lvdV9tZWFuOiBz
dHIgfCBOb25lCiAgICB0b3RhbDogaW50CiAgICBpdGVtczogbGlzdFtTZWFyY2hJdGVtXQoKCmNsYXNzIEV2aWRlbmNlKEJhc2VN
b2RlbCk6CiAgICBkYXRhX3NvdXJjZTogc3RyCiAgICBkYXRhX3VwZGF0ZWRfYXQ6IHN0ciB8IE5vbmUKICAgIHZlcmlmaWNhdGlv
bl9zdGF0dXM6IHN0ciAgIyBQUkVMSU1JTkFSWSB8IFBIQVJNQUNJU1RfUkVWSUVXRUQKICAgIGJpb2VxdWl2YWxlbmNlOiBzdHIg
ICMgTk9UX1ZFUklGSUVEIHVubGVzcyB0aGUgZGF0YSBzYXlzIG90aGVyd2lzZQogICAgbWF0Y2hlZF9maWVsZHM6IGRpY3Rbc3Ry
LCBib29sXQoKCmNsYXNzIEFsdGVybmF0aXZlSXRlbShEcnVnU3VtbWFyeSk6CiAgICBtYXRjaF9ncmFkZTogc3RyICAjIEEgfCBC
IHwgQyB8IEQKICAgIGNvbXBhcmVfYmFzaXM6IHN0ciB8IE5vbmUgICMgUEVSX1VOSVQgfCBQRVJfTUwgfCBQRVJfRwogICAgY29t
cGFyZV9wcmljZV9lZ3A6IGZsb2F0IHwgTm9uZQogICAgcHJpY2VfZGlmZmVyZW5jZV9lZ3A6IGZsb2F0IHwgTm9uZSAgIyBwZXIg
Y29tcGFyZV9iYXNpczsgbmVnYXRpdmUgPSBjaGVhcGVyCiAgICBwcmljZV9kaWZmZXJlbmNlX3BjdDogZmxvYXQgfCBOb25lCiAg
ICBpc19jaGVhcGVyOiBib29sIHwgTm9uZSAgIyBudWxsIHdoZW4gdGhlIGNvbXBhcmlzb24gaXMgbm90IHJlbGlhYmxlCiAgICBw
cmljZV9ub3RlOiBzdHIgfCBOb25lICAjIFNUQUxFX1BSSUNFIHwgUFJJQ0VfTUlTU0lORyB8IEJBU0lTX01JU01BVENIIHwgbnVs
bAogICAgc2FmZXR5X2ZsYWdzOiBsaXN0W1NhZmV0eUZsYWdPdXRdCiAgICBldmlkZW5jZTogRXZpZGVuY2UKCgpjbGFzcyBBbHRl
cm5hdGl2ZXNSZXNwb25zZShCYXNlTW9kZWwpOgogICAgZHJ1ZzogRHJ1Z0RldGFpbAogICAgc2FmZXR5X2ZsYWdzOiBsaXN0W1Nh
ZmV0eUZsYWdPdXRdCiAgICBlcXVpdmFsZW50czogbGlzdFtBbHRlcm5hdGl2ZUl0ZW1dICAjIGdyYWRlIEEKICAgIHJlbGF0ZWRf
b3B0aW9uczogbGlzdFtBbHRlcm5hdGl2ZUl0ZW1dICAjIGdyYWRlcyBCIGFuZCBDCiAgICB0aGVyYXBldXRpY19hbHRlcm5hdGl2
ZXM6IGxpc3RbQWx0ZXJuYXRpdmVJdGVtXSAgIyBncmFkZSBECiAgICBlcXVpdmFsZW50c19ub3RlOiBzdHIgfCBOb25lICAjIElO
U1VGRklDSUVOVF9EQVRBIHwgTk9ORV9GT1VORCB8IG51bGwKICAgIGluc3VmZmljaWVudF9yZWFzb246IHN0ciB8IE5vbmUKICAg
IGRpc2NsYWltZXI6IERpc2NsYWltZXIKCgpjbGFzcyBIZWFsdGhEYXRhKEJhc2VNb2RlbCk6CiAgICBzdGF0dXM6IHN0cgogICAg
ZGF0YWJhc2U6IGJvb2wKICAgIGRydWdfY291bnQ6IGludAogICAgZGF0YV92ZXJzaW9uOiBzdHIgfCBOb25lCiAgICBkYXRhX3Nv
dXJjZTogc3RyIHwgTm9uZQogICAgZGF0YV91cGRhdGVkX2F0OiBzdHIgfCBOb25lCgoKY2xhc3MgQ2hhdFN0YXRlKEJhc2VNb2Rl
bCk6CiAgICAiIiJIZWxkIGJ5IHRoZSBjbGllbnQuIFRoZSBzZXJ2ZXIgc3RvcmVzIG5vdGhpbmcgKHNlZSBkb2NzL0RFQ0lTSU9O
Uy5tZCwgQURSLTMpLiIiIgoKICAgIHN5bXB0b21faWQ6IHN0ciB8IE5vbmUgPSBOb25lCiAgICBhbnN3ZXJzOiBkaWN0W3N0ciwg
c3RyXSA9IHt9CgoKY2xhc3MgQ2hhdFJlcXVlc3QoQmFzZU1vZGVsKToKICAgIG1lc3NhZ2U6IHN0ciA9IEZpZWxkKG1pbl9sZW5n
dGg9MSwgbWF4X2xlbmd0aD01MDApCiAgICBzdGF0ZTogQ2hhdFN0YXRlIHwgTm9uZSA9IE5vbmUKCgpjbGFzcyBRdWVzdGlvbk9w
dGlvbihCYXNlTW9kZWwpOgogICAgdmFsdWU6IHN0cgogICAgbGFiZWxfYXI6IHN0cgoKCmNsYXNzIE5leHRRdWVzdGlvbihCYXNl
TW9kZWwpOgogICAgaWQ6IHN0cgogICAgdGV4dF9hcjogc3RyCiAgICBvcHRpb25zOiBsaXN0W1F1ZXN0aW9uT3B0aW9uXQoKCmNs
YXNzIENoYXRSZXNwb25zZShCYXNlTW9kZWwpOgogICAgaW50ZW50OiBzdHIKICAgIGFuc3dlcjogc3RyIHwgTm9uZQogICAgZHJ1
Z19pZHM6IGxpc3RbaW50XSA9IFtdCiAgICByZWZ1c2VkOiBib29sID0gRmFsc2UKICAgIHJlZnVzYWxfcmVhc29uOiBzdHIgfCBO
b25lID0gTm9uZQogICAgbmV4dF9xdWVzdGlvbjogTmV4dFF1ZXN0aW9uIHwgTm9uZSA9IE5vbmUKICAgIHN0YXRlOiBDaGF0U3Rh
dGUgfCBOb25lID0gTm9uZQogICAgZGlzY2xhaW1lcjogRGlzY2xhaW1lciA9IERpc2NsYWltZXIoKQo=
'@
Write-ProjectFileB64 'backend/app/schemas.py' $b

# --- backend/pyproject.toml
$c = @'
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-q"

[tool.ruff]
line-length = 120
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]

[tool.ruff.lint.flake8-bugbear]
extend-immutable-calls = ["fastapi.Depends", "fastapi.Query"]
'@
Write-ProjectFile 'backend/pyproject.toml' $c

# --- backend/requirements-dev.txt
$c = @'
-r requirements.txt
pytest>=8.0
httpx>=0.27
ruff>=0.5
'@
Write-ProjectFile 'backend/requirements-dev.txt' $c

# --- backend/requirements.txt
$c = @'
fastapi>=0.115
uvicorn[standard]>=0.30
sqlalchemy>=2.0
pydantic>=2.7
pydantic-settings>=2.3
rapidfuzz>=3.9
pyyaml>=6.0
python-multipart>=0.0.9
psycopg[binary]>=3.2
'@
Write-ProjectFile 'backend/requirements.txt' $c

# --- backend/scripts/__init__.py
Write-ProjectFile 'backend/scripts/__init__.py' ''

# --- backend/scripts/check_types_sync.py
$c = @'
"""Fail when frontend/src/types/api.ts drifts from backend/app/schemas.py (run in CI)."""

import re
import sys
from pathlib import Path

from pydantic import BaseModel

from app import schemas

TS_PATH = Path(__file__).resolve().parents[2] / "frontend" / "src" / "types" / "api.ts"
SKIP = {"Envelope", "ErrorEnvelope"}  # generic/transport wrappers, not mirrored as-is
IFACE = re.compile(r"export interface (\w+)(?: extends (\w+))? \{(.*?)\n?\}", re.S)
FIELD = re.compile(r"(?:^|[;{\n])\s*(\w+)\??\s*:")


def ts_interfaces(text: str) -> dict[str, set[str]]:
    own: dict[str, set[str]] = {}
    parent: dict[str, str | None] = {}
    for name, ext, body in IFACE.findall(text):
        own[name] = set(FIELD.findall(body))
        parent[name] = ext or None

    def full(n: str) -> set[str]:
        return own[n] | (full(parent[n]) if parent[n] else set())

    return {n: full(n) for n in own}


def main() -> int:
    ts = ts_interfaces(TS_PATH.read_text(encoding="utf-8"))
    problems: list[str] = []
    for name, obj in vars(schemas).items():
        if not (isinstance(obj, type) and issubclass(obj, BaseModel)) or name in SKIP:
            continue
        if obj.__module__ != schemas.__name__ or name == "BaseModel":
            continue
        if name not in ts:
            problems.append(f"missing TS interface: {name}")
            continue
        py_fields = set(obj.model_fields)
        if py_fields != ts[name]:
            problems.append(
                f"{name}: only in Python {sorted(py_fields - ts[name])}, only in TS {sorted(ts[name] - py_fields)}"
            )
    for p in problems:
        print("DRIFT:", p)
    print("types in sync" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
'@
Write-ProjectFile 'backend/scripts/check_types_sync.py' $c

# --- backend/scripts/load_data.py
$c = @'
"""Load dawai_core.csv (+ dawai_excluded.csv) and the safety CSVs into the database.

Usage (from backend/):
  python -m scripts.load_data --core ../data/raw/dawai_core.csv \
      --excluded ../data/raw/dawai_excluded.csv --safety-dir ../data/safety --version 2026-11-28

Idempotent: tables are cleared and rebuilt from the same input. Excluded rows are loaded
with in_core=False so they stay searchable but are never graded (PRD SYS-03).
"""

import argparse
import csv
import math
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import delete, insert

from app.database import Base, SessionLocal, engine
from app.engines.text_norm import normalize
from app.models import DatasetMeta, Drug, SafetyFlag


def _s(v: str | None) -> str | None:
    v = (v or "").strip()
    return v or None


def _f(v: str | None) -> float | None:
    v = _s(v)
    if v is None:
        return None
    try:
        x = float(v)
    except ValueError:
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def _b(v: str | None) -> bool:
    return (v or "").strip().lower() in {"true", "1", "yes"}


def _d(v: str | None) -> date | None:
    v = _s(v)
    if v is None:
        return None
    try:
        parsed = datetime.fromisoformat(v[:10]).date()
    except ValueError:
        return None
    return parsed if 2000 <= parsed.year <= date.today().year + 1 else None  # drops bad years


def stable_id(product_id: str) -> int:
    """Stable integer id from the source product_id (hex hash or digits).

    13 hex digits = 52 bits, which stays below JavaScript's 2**53 safe-integer limit."""
    pid = product_id.strip()
    if pid.isdigit():
        return int(pid)
    return int(pid[:13], 16)


def row_to_drug(r: dict[str, str], in_core: bool) -> dict:
    key = _s(r.get("active_ingredient_key"))
    price = _f(r.get("price_egp"))
    if price is not None and price <= 0:
        price = None  # a price is never 0
    name_en = _s(r.get("name_en")) or ""
    name_ar = _s(r.get("name_ar"))
    return dict(
        id=stable_id(r["product_id"]),
        product_id=r["product_id"].strip(),
        name_en=name_en,
        name_ar=name_ar,
        name_normalized=normalize(name_en),
        name_ar_normalized=normalize(name_ar) if name_ar else None,
        product_type=_s(r.get("product_type")) or "UNKNOWN",
        active_ingredient_key=key,
        active_ingredients=key.split("+") if key else [],
        strength_display=_s(r.get("strength_display")),
        strength_key=_s(r.get("strength_key")),
        dosage_form=_s(r.get("dosage_form")),
        release_type=_s(r.get("release_type")) or "UNSPECIFIED",
        release_assumed=_b(r.get("release_assumed")),
        route=_s(r.get("route")),
        price_egp=price,
        price_missing=price is None,
        price_updated_at=_d(r.get("price_updated_at")),
        price_stale=_b(r.get("price_stale")) if r.get("price_stale") not in (None, "") else True,
        savings_allowed=_b(r.get("savings_allowed")),
        compare_basis=_s(r.get("compare_basis")),
        compare_price_egp=_f(r.get("compare_price_egp")),
        manufacturer=_s(r.get("manufacturer")),
        category=_s(r.get("category")),
        usage_ar=_s(r.get("usage_ar")),
        pharmacology_en=_s(r.get("pharmacology_en")),
        equivalence_key=_s(r.get("equivalence_key")),
        equivalence_status=_s(r.get("equivalence_status")),
        in_core=in_core,
        unavailable=_b(r.get("unavailable_marker")),
        possible_duplicate=_b(r.get("possible_duplicate")),
        needs_review=_b(r.get("needs_review")),
        image_url=_s(r.get("image_url")),
        source_url=_s(r.get("source_url")),
        data_sources=_s(r.get("data_sources")),
    )


def read_rows(path: Path, in_core: bool) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [row_to_drug(r, in_core) for r in csv.DictReader(fh)]


def load_safety(db, safety_dir: Path) -> int:
    n = 0
    for fname, flag_type in (("nti_substances.csv", "NTI"), ("do_not_crush.csv", "DO_NOT_CRUSH")):
        p = safety_dir / fname
        if not p.exists():
            continue
        with p.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                if not _s(r.get("match_ingredient_key")) or not _s(r.get("message_ar")):
                    continue
                db.add(SafetyFlag(
                    flag_type=flag_type,
                    match_ingredient_key=r["match_ingredient_key"].strip(),
                    match_release_type=_s(r.get("match_release_type")),
                    match_dosage_form=_s(r.get("match_dosage_form")),
                    severity=_s(r.get("severity")) or "CAUTION",
                    message_ar=r["message_ar"].strip(),
                    message_en=(_s(r.get("message_en")) or ""),
                    source=_s(r.get("source")) or "unspecified",
                    verification_status=_s(r.get("verification_status")) or "PRELIMINARY",
                    reviewed_at=_d(r.get("reviewed_at")),
                ))
                n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", required=True, type=Path)
    ap.add_argument("--excluded", type=Path)
    ap.add_argument("--safety-dir", type=Path, default=Path("../data/safety"))
    ap.add_argument("--version", default=date.today().isoformat())
    ap.add_argument("--source", default="dawai_core.csv")
    ap.add_argument("--data-updated-at", default=None)
    args = ap.parse_args()

    Base.metadata.create_all(engine)
    rows = read_rows(args.core, True)
    if args.excluded and args.excluded.exists():
        rows += read_rows(args.excluded, False)
    seen: dict[int, str] = {}
    unique = []
    for r in rows:
        if r["id"] in seen:
            if seen[r["id"]] != r["product_id"]:
                raise SystemExit(f"id collision: {r['product_id']} vs {seen[r['id']]}")
            continue  # same product listed twice
        seen[r["id"]] = r["product_id"]
        unique.append(r)

    with SessionLocal() as db:
        for model in (Drug, SafetyFlag, DatasetMeta):
            db.execute(delete(model))
        for i in range(0, len(unique), 2000):
            db.execute(insert(Drug), unique[i : i + 2000])
        flags = load_safety(db, args.safety_dir)
        db.add(DatasetMeta(
            id=1, data_source=args.source, license_note="UNRESOLVED - see docs/SAFETY.md",
            data_updated_at=_d(args.data_updated_at), loaded_at=datetime.now(),
            row_count=len(unique), version=args.version,
        ))
        db.commit()

    print(f"loaded {len(unique)} drugs ({sum(r['in_core'] for r in unique)} core), {flags} safety flags")
    print(f"  missing price: {sum(r['price_missing'] for r in unique)}")
    print(f"  no equivalence key: {sum(r['equivalence_key'] is None for r in unique)}")
    print(f"  stale prices: {sum(r['price_stale'] for r in unique)}")


if __name__ == "__main__":
    main()
'@
Write-ProjectFile 'backend/scripts/load_data.py' $c

# --- backend/tests/__init__.py
Write-ProjectFile 'backend/tests/__init__.py' ''

# --- backend/tests/conftest.py
# (contains Arabic: embedded as base64)
$b = @'
ZnJvbSBkYXRldGltZSBpbXBvcnQgZGF0ZQpmcm9tIHBhdGhsaWIgaW1wb3J0IFBhdGgKCmltcG9ydCBweXRlc3QKZnJvbSBmYXN0
YXBpLnRlc3RjbGllbnQgaW1wb3J0IFRlc3RDbGllbnQKZnJvbSBzcWxhbGNoZW15IGltcG9ydCBjcmVhdGVfZW5naW5lCmZyb20g
c3FsYWxjaGVteS5vcm0gaW1wb3J0IHNlc3Npb25tYWtlcgpmcm9tIHNxbGFsY2hlbXkucG9vbCBpbXBvcnQgU3RhdGljUG9vbAoK
ZnJvbSBhcHAuY2hhdC50cmlhZ2Uua2IgaW1wb3J0IGxvYWRfa2IKZnJvbSBhcHAuZGF0YWJhc2UgaW1wb3J0IEJhc2UsIGdldF9k
Ygpmcm9tIGFwcC5lbmdpbmVzLm1hdGNoZXIgaW1wb3J0IE1hdGNoZXIKZnJvbSBhcHAuZW5naW5lcy50ZXh0X25vcm0gaW1wb3J0
IG5vcm1hbGl6ZQpmcm9tIGFwcC5tYWluIGltcG9ydCBjcmVhdGVfYXBwCmZyb20gYXBwLm1vZGVscyBpbXBvcnQgRGF0YXNldE1l
dGEsIERydWcsIFNhZmV0eUZsYWcKCkZJWFRVUkVTID0gUGF0aChfX2ZpbGVfXykucGFyZW50IC8gImZpeHR1cmVzIiAvICJ0cmlh
Z2UiCgoKZGVmIG1ha2VfZHJ1ZyhpZCwgbmFtZSwgKiprdykgLT4gRHJ1ZzoKICAgIGJhc2UgPSBkaWN0KAogICAgICAgIGlkPWlk
LCBwcm9kdWN0X2lkPWYicHtpZH0iLCBuYW1lX2VuPW5hbWUsIG5hbWVfYXI9Tm9uZSwgbmFtZV9ub3JtYWxpemVkPW5vcm1hbGl6
ZShuYW1lKSwKICAgICAgICBuYW1lX2FyX25vcm1hbGl6ZWQ9Tm9uZSwgcHJvZHVjdF90eXBlPSJNRURJQ0lORSIsIGFjdGl2ZV9p
bmdyZWRpZW50X2tleT0icGFyYWNldGFtb2wiLAogICAgICAgIGFjdGl2ZV9pbmdyZWRpZW50cz1bInBhcmFjZXRhbW9sIl0sIHN0
cmVuZ3RoX2Rpc3BsYXk9IjUwMCBtZyIsIHN0cmVuZ3RoX2tleT0iNTAwbWciLAogICAgICAgIGRvc2FnZV9mb3JtPSJUQUJMRVQi
LCByZWxlYXNlX3R5cGU9IklNTUVESUFURSIsIHJvdXRlPSJPUkFMIiwgcHJpY2VfZWdwPTMyLjAsCiAgICAgICAgcHJpY2VfbWlz
c2luZz1GYWxzZSwgcHJpY2VfdXBkYXRlZF9hdD1kYXRlKDIwMjYsIDExLCAxKSwgcHJpY2Vfc3RhbGU9RmFsc2UsCiAgICAgICAg
c2F2aW5nc19hbGxvd2VkPVRydWUsIGNvbXBhcmVfYmFzaXM9IlBFUl9VTklUIiwgY29tcGFyZV9wcmljZV9lZ3A9My4yLAogICAg
ICAgIG1hbnVmYWN0dXJlcj0iRXhhbXBsZSBQaGFybWEiLCBjYXRlZ29yeT0iYW5hbGdlc2ljIiwgdXNhZ2VfYXI9Tm9uZSwKICAg
ICAgICBlcXVpdmFsZW5jZV9rZXk9InBhcmFjZXRhbW9sfDUwMG1nfFRBQkxFVHxJTU1FRElBVEV8T1JBTCIsIGVxdWl2YWxlbmNl
X3N0YXR1cz0iT0siLAogICAgICAgIGluX2NvcmU9VHJ1ZSwgdW5hdmFpbGFibGU9RmFsc2UsCiAgICApCiAgICBiYXNlLnVwZGF0
ZShrdykKICAgIGlmIGJhc2VbInByaWNlX2VncCJdIGlzIE5vbmU6CiAgICAgICAgYmFzZVsicHJpY2VfbWlzc2luZyJdID0gVHJ1
ZQogICAgcmV0dXJuIERydWcoKipiYXNlKQoKCmRlZiBzZWVkKGRiKSAtPiBOb25lOgogICAga2V5ID0gInBhcmFjZXRhbW9sfDUw
MG1nfFRBQkxFVHxJTU1FRElBVEV8T1JBTCIKICAgIGRiLmFkZF9hbGwoWwogICAgICAgIG1ha2VfZHJ1ZygxLCAiQnJhbmRBIDUw
MCIpLAogICAgICAgIG1ha2VfZHJ1ZygyLCAiQnJhbmRCIDUwMCIsIHByaWNlX2VncD0yNC41LCBjb21wYXJlX3ByaWNlX2VncD0y
LjQ1KSwKICAgICAgICBtYWtlX2RydWcoMywgIkJyYW5kQyA1MDAiLCBwcmljZV9lZ3A9Tm9uZSwgY29tcGFyZV9wcmljZV9lZ3A9
Tm9uZSksCiAgICAgICAgbWFrZV9kcnVnKDQsICJCcmFuZEQgMTAwMCIsIHN0cmVuZ3RoX2Rpc3BsYXk9IjEwMDAgbWciLCBzdHJl
bmd0aF9rZXk9IjEwMDBtZyIsCiAgICAgICAgICAgICAgICAgIGVxdWl2YWxlbmNlX2tleT0icGFyYWNldGFtb2x8MTAwMG1nfFRB
QkxFVHxJTU1FRElBVEV8T1JBTCIpLAogICAgICAgIG1ha2VfZHJ1Zyg1LCAiQnJhbmRFIDUwMCBYUiIsIHJlbGVhc2VfdHlwZT0i
RVhURU5ERUQiLAogICAgICAgICAgICAgICAgICBlcXVpdmFsZW5jZV9rZXk9InBhcmFjZXRhbW9sfDUwMG1nfFRBQkxFVHxFWFRF
TkRFRHxPUkFMIiksCiAgICAgICAgbWFrZV9kcnVnKDYsICJCcmFuZEYgNTAwIHN5cnVwIiwgZG9zYWdlX2Zvcm09IlNZUlVQIiwK
ICAgICAgICAgICAgICAgICAgZXF1aXZhbGVuY2Vfa2V5PSJwYXJhY2V0YW1vbHw1MDBtZ3xTWVJVUHxJTU1FRElBVEV8T1JBTCIp
LAogICAgICAgIG1ha2VfZHJ1Zyg3LCAiQnJhbmRHIHN0YWxlIiwgcHJpY2VfZWdwPTEwLjAsIGNvbXBhcmVfcHJpY2VfZWdwPTEu
MCwgcHJpY2Vfc3RhbGU9VHJ1ZSwKICAgICAgICAgICAgICAgICAgZXF1aXZhbGVuY2Vfa2V5PWtleSksCiAgICAgICAgbWFrZV9k
cnVnKDgsICJJYnVwcm9mZW4gNDAwIiwgYWN0aXZlX2luZ3JlZGllbnRfa2V5PSJpYnVwcm9mZW4iLAogICAgICAgICAgICAgICAg
ICBhY3RpdmVfaW5ncmVkaWVudHM9WyJpYnVwcm9mZW4iXSwgc3RyZW5ndGhfa2V5PSI0MDBtZyIsCiAgICAgICAgICAgICAgICAg
IGVxdWl2YWxlbmNlX2tleT0iaWJ1cHJvZmVufDQwMG1nfFRBQkxFVHxJTU1FRElBVEV8T1JBTCIpLAogICAgICAgIG1ha2VfZHJ1
Zyg5LCAiVW5wYXJzZWQgU3RyZW5ndGgiLCBzdHJlbmd0aF9rZXk9Tm9uZSwgc3RyZW5ndGhfZGlzcGxheT1Ob25lLAogICAgICAg
ICAgICAgICAgICBlcXVpdmFsZW5jZV9rZXk9Tm9uZSwgZXF1aXZhbGVuY2Vfc3RhdHVzPSJOT19TVFJFTkdUSCIpLAogICAgICAg
IG1ha2VfZHJ1ZygxMCwgIkxvbmVseSAyNTAiLCBhY3RpdmVfaW5ncmVkaWVudF9rZXk9ImxvbmVseWRydWciLAogICAgICAgICAg
ICAgICAgICBhY3RpdmVfaW5ncmVkaWVudHM9WyJsb25lbHlkcnVnIl0sIHN0cmVuZ3RoX2tleT0iMjUwbWciLCBjYXRlZ29yeT0i
b3RoZXIiLAogICAgICAgICAgICAgICAgICBlcXVpdmFsZW5jZV9rZXk9ImxvbmVseWRydWd8MjUwbWd8VEFCTEVUfElNTUVESUFU
RXxPUkFMIiksCiAgICAgICAgbWFrZV9kcnVnKDExLCAiRXhjbHVkZWQgUm93IiwgaW5fY29yZT1GYWxzZSwgZXF1aXZhbGVuY2Vf
a2V5PU5vbmUsCiAgICAgICAgICAgICAgICAgIGVxdWl2YWxlbmNlX3N0YXR1cz0iTk9fRk9STSIpLAogICAgXSkKICAgIGRiLmFk
ZChTYWZldHlGbGFnKGZsYWdfdHlwZT0iRE9fTk9UX0NSVVNIIiwgbWF0Y2hfaW5ncmVkaWVudF9rZXk9InBhcmFjZXRhbW9sIiwK
ICAgICAgICAgICAgICAgICAgICAgIG1hdGNoX3JlbGVhc2VfdHlwZT0iRVhURU5ERUQiLCBtYXRjaF9kb3NhZ2VfZm9ybT0iVEFC
TEVUIiwKICAgICAgICAgICAgICAgICAgICAgIHNldmVyaXR5PSJDQVVUSU9OIiwgbWVzc2FnZV9hcj0i2YTYpyDYqtiz2K3ZgiIs
IG1lc3NhZ2VfZW49IkRvIG5vdCBjcnVzaCIsCiAgICAgICAgICAgICAgICAgICAgICBzb3VyY2U9InRlc3QiLCB2ZXJpZmljYXRp
b25fc3RhdHVzPSJQUkVMSU1JTkFSWSIpKQogICAgZGIuYWRkKERhdGFzZXRNZXRhKGlkPTEsIGRhdGFfc291cmNlPSJ0ZXN0LWRh
dGEiLCBkYXRhX3VwZGF0ZWRfYXQ9ZGF0ZSgyMDI2LCA2LCAxKSwKICAgICAgICAgICAgICAgICAgICAgICBsb2FkZWRfYXQ9X19p
bXBvcnRfXygiZGF0ZXRpbWUiKS5kYXRldGltZSgyMDI2LCAxMSwgMSksIHJvd19jb3VudD0xMSwKICAgICAgICAgICAgICAgICAg
ICAgICB2ZXJzaW9uPSJ0ZXN0IikpCiAgICBkYi5jb21taXQoKQoKCkBweXRlc3QuZml4dHVyZSgpCmRlZiBkYigpOgogICAgZW5n
aW5lID0gY3JlYXRlX2VuZ2luZSgic3FsaXRlOi8vIiwgY29ubmVjdF9hcmdzPXsiY2hlY2tfc2FtZV90aHJlYWQiOiBGYWxzZX0s
CiAgICAgICAgICAgICAgICAgICAgICAgICAgIHBvb2xjbGFzcz1TdGF0aWNQb29sKQogICAgQmFzZS5tZXRhZGF0YS5jcmVhdGVf
YWxsKGVuZ2luZSkKICAgIHNlc3Npb24gPSBzZXNzaW9ubWFrZXIoYmluZD1lbmdpbmUsIGV4cGlyZV9vbl9jb21taXQ9RmFsc2Up
KCkKICAgIHNlZWQoc2Vzc2lvbikKICAgIHlpZWxkIHNlc3Npb24KICAgIHNlc3Npb24uY2xvc2UoKQoKCkBweXRlc3QuZml4dHVy
ZSgpCmRlZiBrYigpOgogICAgcmV0dXJuIGxvYWRfa2IoRklYVFVSRVMsIEZJWFRVUkVTIC8gIm90Y19pbmdyZWRpZW50cy5jc3Yi
KQoKCkBweXRlc3QuZml4dHVyZSgpCmRlZiBjbGllbnQoZGIsIGtiKToKICAgIGFwcCA9IGNyZWF0ZV9hcHAoKQogICAgYXBwLmRl
cGVuZGVuY3lfb3ZlcnJpZGVzW2dldF9kYl0gPSBsYW1iZGE6IGRiCiAgICBhcHAuc3RhdGUubWF0Y2hlciA9IE1hdGNoZXIuZnJv
bV9zZXNzaW9uKGRiKQogICAgYXBwLnN0YXRlLnRyaWFnZV9rYiA9IGtiCiAgICByZXR1cm4gVGVzdENsaWVudChhcHAsIHJhaXNl
X3NlcnZlcl9leGNlcHRpb25zPUZhbHNlKQo=
'@
Write-ProjectFileB64 'backend/tests/conftest.py' $b

# --- backend/tests/fixtures/triage/otc_ingredients.csv
$c = @'
active_ingredient_key,source,verification_status
ingredient_x,test,TEST
ingredient_y,test,TEST
ingredient_w,test,TEST
'@
Write-ProjectFile 'backend/tests/fixtures/triage/otc_ingredients.csv' $c

# --- backend/tests/fixtures/triage/question_bank.yaml
# (contains Arabic: embedded as base64)
$b = @'
IyBURVNUIEZJWFRVUkUgT05MWTogZmFrZSBjb250ZW50LCBub3QgbWVkaWNhbCBpbmZvcm1hdGlvbi4KcXVlc3Rpb25zOgogIC0g
aWQ6IGdhdGVfb3RoZXIKICAgIHRleHRfYXI6ICLYs9ik2KfZhCDYqtis2LHZitio2Yo6INmH2YQg2KfZhNiv2YjYpyDZhNi02K7Y
tSDYqtin2YbZitifIgogICAgZ2F0ZTogdHJ1ZQogICAgaGFuZG9mZl9pZjogWyJ5ZXMiXQogICAgcmV2aWV3OiB7cmV2aWV3ZWRf
Ynk6ICJ0ZXN0IiwgcmV2aWV3ZWRfYXQ6ICIyMDI2LTAxLTAxIn0KICAtIGlkOiBmYWN0X2EKICAgIHRleHRfYXI6ICLYs9ik2KfZ
hCDYqtis2LHZitio2Yog2KPYnyIKICAgIHJldmlldzoge3Jldmlld2VkX2J5OiAidGVzdCIsIHJldmlld2VkX2F0OiAiMjAyNi0w
MS0wMSJ9CiAgLSBpZDogZmFjdF9iCiAgICB0ZXh0X2FyOiAi2LPYpNin2YQg2KrYrNix2YrYqNmKINio2J8iCiAgICByZXZpZXc6
IHtyZXZpZXdlZF9ieTogInRlc3QiLCByZXZpZXdlZF9hdDogIjIwMjYtMDEtMDEifQogIC0gaWQ6IHVucmV2aWV3ZWRfcQogICAg
dGV4dF9hcjogItiz2KTYp9mEINio2K/ZiNmGINmF2LHYp9is2LnYqSIK
'@
Write-ProjectFileB64 'backend/tests/fixtures/triage/question_bank.yaml' $b

# --- backend/tests/fixtures/triage/red_flags.yaml
# (contains Arabic: embedded as base64)
$b = @'
cmVkX2ZsYWdzOgogIC0gaWQ6IHJmX29uZQogICAgdGV4dF9hcjogItiz2KTYp9mEINiq2KzYsdmK2KjZiiDYudmGINi52YTYp9mF
2Kkg2K7Yt9ix2J8iCiAgICBzeW1wdG9tX2lkczogWyJ0ZXN0X3N5bXB0b20iXQogICAgcmV2aWV3OiB7cmV2aWV3ZWRfYnk6ICJ0
ZXN0IiwgcmV2aWV3ZWRfYXQ6ICIyMDI2LTAxLTAxIn0K
'@
Write-ProjectFileB64 'backend/tests/fixtures/triage/red_flags.yaml' $b

# --- backend/tests/fixtures/triage/rules.yaml
# (contains Arabic: embedded as base64)
$b = @'
cnVsZXM6CiAgLSBpbmdyZWRpZW50OiBpbmdyZWRpZW50X3gKICAgIHJlcXVpcmVzOiBbZmFjdF9hXQogICAgZXhjbHVkZV9pZjog
W3tmYWN0OiBmYWN0X2EsIHZhbHVlOiAieWVzIn1dCiAgICByZWFzb25fYXI6ICLYs9io2Kgg2KrYrNix2YrYqNmKIgogICAgcmV2
aWV3OiB7cmV2aWV3ZWRfYnk6ICJ0ZXN0IiwgcmV2aWV3ZWRfYXQ6ICIyMDI2LTAxLTAxIn0KICAtIGluZ3JlZGllbnQ6IGluZ3Jl
ZGllbnRfeQogICAgcmVxdWlyZXM6IFtdCiAgICBleGNsdWRlX2lmOiBbXQogICAgcmVhc29uX2FyOiAiIgogICAgcmV2aWV3OiB7
cmV2aWV3ZWRfYnk6ICJ0ZXN0IiwgcmV2aWV3ZWRfYXQ6ICIyMDI2LTAxLTAxIn0KICAtIGluZ3JlZGllbnQ6IGluZ3JlZGllbnRf
eiAgICAgICMgbm90IGluIE9UQyB3aGl0ZWxpc3QgLT4gZHJvcHBlZAogICAgcmVxdWlyZXM6IFtdCiAgICByZXZpZXc6IHtyZXZp
ZXdlZF9ieTogInRlc3QiLCByZXZpZXdlZF9hdDogIjIwMjYtMDEtMDEifQogIC0gaW5ncmVkaWVudDogaW5ncmVkaWVudF93ICAg
ICAgIyByZXF1aXJlcyB1bmtub3duIHF1ZXN0aW9uIC0+IGRyb3BwZWQKICAgIHJlcXVpcmVzOiBbZmFjdF9taXNzaW5nXQogICAg
cmV2aWV3OiB7cmV2aWV3ZWRfYnk6ICJ0ZXN0IiwgcmV2aWV3ZWRfYXQ6ICIyMDI2LTAxLTAxIn0Kc3ltcHRvbXM6CiAgLSBpZDog
dGVzdF9zeW1wdG9tCiAgICBuYW1lX2FyOiAi2LnYsdi2INiq2KzYsdmK2KjZiiIKICAgIHN5bm9ueW1zX2FyOiBbIti52LHYtiDY
qtis2LHZitio2YoiXQogICAgY2FuZGlkYXRlczogW2luZ3JlZGllbnRfeCwgaW5ncmVkaWVudF95LCBpbmdyZWRpZW50X3pdCiAg
ICByZXZpZXc6IHtyZXZpZXdlZF9ieTogInRlc3QiLCByZXZpZXdlZF9hdDogIjIwMjYtMDEtMDEifQogIC0gaWQ6IHVucmV2aWV3
ZWRfc3ltcHRvbQogICAgbmFtZV9hcjogItio2K/ZiNmGINmF2LHYp9is2LnYqSIKICAgIHN5bm9ueW1zX2FyOiBbItio2K/ZiNmG
INmF2LHYp9is2LnYqSJdCiAgICBjYW5kaWRhdGVzOiBbaW5ncmVkaWVudF95XQo=
'@
Write-ProjectFileB64 'backend/tests/fixtures/triage/rules.yaml' $b

# --- backend/tests/test_api.py
# (contains Arabic: embedded as base64)
$b = @'
ZGVmIHRlc3RfaGVhbHRoKGNsaWVudCk6CiAgICBqID0gY2xpZW50LmdldCgiL2FwaS92MS9oZWFsdGgiKS5qc29uKCkKICAgIGFz
c2VydCBqWyJzdWNjZXNzIl0gYW5kIGpbImRhdGEiXVsiZHJ1Z19jb3VudCJdID09IDExIGFuZCBqWyJkYXRhIl1bImRhdGFfdmVy
c2lvbiJdID09ICJ0ZXN0IgogICAgYXNzZXJ0ICJtZXRhIiBub3QgaW4gagoKCmRlZiB0ZXN0X3NlYXJjaF9hbmRfZW52ZWxvcGUo
Y2xpZW50KToKICAgIGogPSBjbGllbnQuZ2V0KCIvYXBpL3YxL2RydWdzL3NlYXJjaCIsIHBhcmFtcz17InEiOiAiYnJhbmRhIn0p
Lmpzb24oKQogICAgYXNzZXJ0IGpbInN1Y2Nlc3MiXSBhbmQgalsiZGF0YSJdWyJpdGVtcyJdWzBdWyJpZCJdID09IDEKICAgIGFz
c2VydCAibWV0YSIgbm90IGluIGogYW5kIGpbImRhdGEiXVsibm9ybWFsaXplZF9xdWVyeSJdID09ICJicmFuZGEiCgoKZGVmIHRl
c3Rfc2VhcmNoX3Nob3J0X3F1ZXJ5X3VzZXNfZXJyb3JfZW52ZWxvcGUoY2xpZW50KToKICAgIHIgPSBjbGllbnQuZ2V0KCIvYXBp
L3YxL2RydWdzL3NlYXJjaCIsIHBhcmFtcz17InEiOiAiYSJ9KQogICAgYXNzZXJ0IHIuc3RhdHVzX2NvZGUgPT0gNDIyCiAgICBh
c3NlcnQgci5qc29uKClbImVycm9yIl1bImNvZGUiXSA9PSAiUVVFUllfVE9PX1NIT1JUIgogICAgciA9IGNsaWVudC5nZXQoIi9h
cGkvdjEvZHJ1Z3Mvc2VhcmNoIikgICMgbWlzc2luZyBwYXJhbWV0ZXI6IHN0aWxsIHRoZSBlbnZlbG9wZSwgbm90IEZhc3RBUEkn
cwogICAgYXNzZXJ0IHIuc3RhdHVzX2NvZGUgPT0gNDIyIGFuZCByLmpzb24oKVsiZXJyb3IiXVsiY29kZSJdID09ICJWQUxJREFU
SU9OX0VSUk9SIgoKCmRlZiB0ZXN0X21pc3NpbmdfcHJpY2VfaXNfbnVsbF9uZXZlcl96ZXJvKGNsaWVudCk6CiAgICBpdGVtcyA9
IGNsaWVudC5nZXQoIi9hcGkvdjEvZHJ1Z3Mvc2VhcmNoIiwgcGFyYW1zPXsicSI6ICJicmFuZGMifSkuanNvbigpWyJkYXRhIl1b
Iml0ZW1zIl0KICAgIGFzc2VydCBpdGVtc1swXVsicHJpY2VfZWdwIl0gaXMgTm9uZQoKCmRlZiB0ZXN0X2RydWdfZGV0YWlsX2Fu
ZF80MDQoY2xpZW50KToKICAgIGFzc2VydCBjbGllbnQuZ2V0KCIvYXBpL3YxL2RydWdzLzEiKS5qc29uKClbImRhdGEiXVsibmFt
ZV9lbiJdID09ICJCcmFuZEEgNTAwIgogICAgciA9IGNsaWVudC5nZXQoIi9hcGkvdjEvZHJ1Z3MvOTk5OSIpCiAgICBhc3NlcnQg
ci5zdGF0dXNfY29kZSA9PSA0MDQgYW5kIHIuanNvbigpID09IHsKICAgICAgICAic3VjY2VzcyI6IEZhbHNlLCAiZXJyb3IiOiB7
ImNvZGUiOiAiTk9UX0ZPVU5EIiwgIm1lc3NhZ2UiOiAiRHJ1ZyBub3QgZm91bmQuIiwgImRldGFpbHMiOiBbXX19CgoKZGVmIHRl
c3RfYWx0ZXJuYXRpdmVzX2NvbnRyYWN0KGNsaWVudCk6CiAgICBkID0gY2xpZW50LmdldCgiL2FwaS92MS9kcnVncy8xL2FsdGVy
bmF0aXZlcyIpLmpzb24oKVsiZGF0YSJdCiAgICBhc3NlcnQgW2lbImlkIl0gZm9yIGkgaW4gZFsiZXF1aXZhbGVudHMiXV0gPT0g
WzcsIDIsIDNdCiAgICBhc3NlcnQgZFsiZXF1aXZhbGVudHNfbm90ZSJdIGlzIE5vbmUgYW5kIGRbImRpc2NsYWltZXIiXVsibWVz
c2FnZV9hciJdCiAgICBiYWQgPSBjbGllbnQuZ2V0KCIvYXBpL3YxL2RydWdzLzkvYWx0ZXJuYXRpdmVzIikuanNvbigpWyJkYXRh
Il0KICAgIGFzc2VydCBiYWRbImVxdWl2YWxlbnRzX25vdGUiXSA9PSAiSU5TVUZGSUNJRU5UX0RBVEEiIGFuZCBiYWRbImluc3Vm
ZmljaWVudF9yZWFzb24iXQoKCmRlZiB0ZXN0X3J4X2lzX3Jlc2VydmVkKGNsaWVudCk6CiAgICByID0gY2xpZW50LnBvc3QoIi9h
cGkvdjEvcngvZXh0cmFjdCIsIGZpbGVzPXsiaW1hZ2UiOiAoIngucG5nIiwgYiIxMjMiLCAiaW1hZ2UvcG5nIil9KQogICAgYXNz
ZXJ0IHIuc3RhdHVzX2NvZGUgPT0gNTAxIGFuZCByLmpzb24oKVsiZXJyb3IiXVsiY29kZSJdID09ICJOT1RfSU1QTEVNRU5URUQi
CgoKZGVmIHRlc3RfdW5leHBlY3RlZF9lcnJvcnNfZG9fbm90X2xlYWsoY2xpZW50LCBkYiwgbW9ua2V5cGF0Y2gpOgogICAgaW1w
b3J0IGFwcC5hcGkucm91dGVzIGFzIHJvdXRlcwoKICAgIG1vbmtleXBhdGNoLnNldGF0dHIocm91dGVzLCAiZmluZF9hbHRlcm5h
dGl2ZXMiLCBsYW1iZGEgKmEsICoqazogMSAvIDApCiAgICByID0gY2xpZW50LmdldCgiL2FwaS92MS9kcnVncy8xL2FsdGVybmF0
aXZlcyIpCiAgICBhc3NlcnQgci5zdGF0dXNfY29kZSA9PSA1MDAKICAgIGFzc2VydCAiWmVyb0RpdmlzaW9uIiBub3QgaW4gci50
ZXh0IGFuZCAiVHJhY2ViYWNrIiBub3QgaW4gci50ZXh0CgoKZGVmIGNoYXQoY2xpZW50LCBtZXNzYWdlLCBzdGF0ZT1Ob25lKToK
ICAgIHIgPSBjbGllbnQucG9zdCgiL2FwaS92MS9jaGF0IiwganNvbj17Im1lc3NhZ2UiOiBtZXNzYWdlLCAic3RhdGUiOiBzdGF0
ZX0pCiAgICBhc3NlcnQgci5zdGF0dXNfY29kZSA9PSAyMDAsIHIudGV4dAogICAgcmV0dXJuIHIuanNvbigpWyJkYXRhIl0KCgpk
ZWYgdGVzdF9jaGF0X2RydWdfaW5mb19hbmRfYWx0ZXJuYXRpdmVzKGNsaWVudCk6CiAgICBpbmZvID0gY2hhdChjbGllbnQsICJC
cmFuZEEgNTAwINin2YrZhyDYp9iz2KrYrtiv2KfZhdmHIikKICAgIGFzc2VydCBpbmZvWyJpbnRlbnQiXSA9PSAiRFJVR19JTkZP
IiBhbmQgItin2YTYs9i52LEgMzIg2KzZhtmK2YciIGluIGluZm9bImFuc3dlciJdCiAgICBhc3NlcnQgaW5mb1siZHJ1Z19pZHMi
XSA9PSBbMV0gYW5kIGluZm9bImRpc2NsYWltZXIiXVsibWVzc2FnZV9lbiJdCiAgICBhbHRzID0gY2hhdChjbGllbnQsICLYqNiv
2YrZhCBCcmFuZEEgNTAwIikKICAgIGFzc2VydCBhbHRzWyJpbnRlbnQiXSA9PSAiQUxURVJOQVRJVkVTIiBhbmQgIkJyYW5kQiA1
MDAiIGluIGFsdHNbImFuc3dlciJdCiAgICBhc3NlcnQgItmC2KfYsdmGINin2YTYs9i52LEiIGluIGFsdHNbImFuc3dlciJdICAj
IHN0YWxlL21pc3NpbmcgcHJpY2VzIG5ldmVyIGJlY29tZSAic2F2aW5ncyIKCgpkZWYgdGVzdF9jaGF0X3JlZnVzZXNfYW5kX2Vz
Y2FsYXRlcyhjbGllbnQpOgogICAgYXNzZXJ0IGNoYXQoY2xpZW50LCAi2YPYp9mFINit2KjYp9mK2KkgQnJhbmRBIilbInJlZnVz
YWxfcmVhc29uIl0gPT0gIkRPU0UiCiAgICBhc3NlcnQgY2hhdChjbGllbnQsICLYudmG2K/ZiiDYo9mE2YUg2YHZiiDYp9mE2LXY
r9ixIilbImludGVudCJdID09ICJFTUVSR0VOQ1kiCiAgICBhc3NlcnQgY2hhdChjbGllbnQsICLYo9mG2Kcg2K3Yp9mF2YQiKVsi
cmVmdXNhbF9yZWFzb24iXSA9PSAiU1BFQ0lBTF9QT1BVTEFUSU9OIgoKCmRlZiB0ZXN0X2NoYXRfc3ltcHRvbV9mbG93X2VuZF90
b19lbmQoY2xpZW50KToKICAgIHIgPSBjaGF0KGNsaWVudCwgIti52YbYr9mKINi52LHYtiDYqtis2LHZitio2YoiKQogICAgYXNz
ZXJ0IHJbImludGVudCJdID09ICJTWU1QVE9NX0dVSURFIiBhbmQgclsibmV4dF9xdWVzdGlvbiJdWyJpZCJdID09ICJyZl9vbmUi
CiAgICBzdGF0ZSA9IHJbInN0YXRlIl0KICAgIGZvciBxaWQsIGFucyBpbiBbKCJyZl9vbmUiLCAibm8iKSwgKCJnYXRlX290aGVy
IiwgIm5vIiksICgiZmFjdF9hIiwgInllcyIpXToKICAgICAgICBhc3NlcnQgc3RhdGVbImFuc3dlcnMiXS5nZXQocWlkKSBpcyBO
b25lCiAgICAgICAgc3RhdGVbImFuc3dlcnMiXVtxaWRdID0gYW5zCiAgICAgICAgciA9IGNoYXQoY2xpZW50LCAi2YbYudmFIiBp
ZiBhbnMgPT0gInllcyIgZWxzZSAi2YTYpyIsIHN0YXRlKQogICAgICAgIHN0YXRlID0gclsic3RhdGUiXSBvciBzdGF0ZQogICAg
YXNzZXJ0IHJbImFuc3dlciJdIGFuZCAiaW5ncmVkaWVudF95IiBpbiByWyJhbnN3ZXIiXSBhbmQgImluZ3JlZGllbnRfeCIgaW4g
clsiYW5zd2VyIl0KICAgIGFzc2VydCBub3QgclsicmVmdXNlZCJdCgoKZGVmIHRlc3RfY2hhdF9zeW1wdG9tX3JlZF9mbGFnX3N0
b3BzKGNsaWVudCk6CiAgICBzdGF0ZSA9IHsic3ltcHRvbV9pZCI6ICJ0ZXN0X3N5bXB0b20iLCAiYW5zd2VycyI6IHsicmZfb25l
IjogInllcyJ9fQogICAgciA9IGNoYXQoY2xpZW50LCAi2YbYudmFIiwgc3RhdGUpCiAgICBhc3NlcnQgclsiaW50ZW50Il0gPT0g
IkVNRVJHRU5DWSIgYW5kIHJbInJlZnVzZWQiXQoKCmRlZiB0ZXN0X2NoYXRfcmVqZWN0c190YW1wZXJlZF9zdGF0ZShjbGllbnQp
OgogICAgciA9IGNsaWVudC5wb3N0KCIvYXBpL3YxL2NoYXQiLCBqc29uPXsibWVzc2FnZSI6ICJ4MSIsICJzdGF0ZSI6IHsic3lt
cHRvbV9pZCI6IE5vbmUsCiAgICAgICAgICAgICAgICAgICAgImFuc3dlcnMiOiB7Im1hZGVfdXAiOiAieWVzIn19fSkKICAgIGFz
c2VydCByLnN0YXR1c19jb2RlID09IDQyMiBhbmQgci5qc29uKClbImVycm9yIl1bImNvZGUiXSA9PSAiVkFMSURBVElPTl9FUlJP
UiIKICAgIHIgPSBjbGllbnQucG9zdCgiL2FwaS92MS9jaGF0IiwganNvbj17Im1lc3NhZ2UiOiAieDEiLCAic3RhdGUiOiB7InN5
bXB0b21faWQiOiAidGVzdF9zeW1wdG9tIiwKICAgICAgICAgICAgICAgICAgICAiYW5zd2VycyI6IHsiZmFjdF9hIjogIm1heWJl
In19fSkKICAgIGFzc2VydCByLnN0YXR1c19jb2RlID09IDQyMgoKCmRlZiB0ZXN0X3N5bXB0b21fc2VydmljZV91bmF2YWlsYWJs
ZV93aXRob3V0X2tiKGRiKToKICAgIGZyb20gZmFzdGFwaS50ZXN0Y2xpZW50IGltcG9ydCBUZXN0Q2xpZW50CgogICAgZnJvbSBh
cHAuY2hhdC50cmlhZ2Uua2IgaW1wb3J0IFRyaWFnZUtCCiAgICBmcm9tIGFwcC5kYXRhYmFzZSBpbXBvcnQgZ2V0X2RiCiAgICBm
cm9tIGFwcC5lbmdpbmVzLm1hdGNoZXIgaW1wb3J0IE1hdGNoZXIKICAgIGZyb20gYXBwLm1haW4gaW1wb3J0IGNyZWF0ZV9hcHAK
CiAgICBhcHAgPSBjcmVhdGVfYXBwKCkKICAgIGFwcC5kZXBlbmRlbmN5X292ZXJyaWRlc1tnZXRfZGJdID0gbGFtYmRhOiBkYgog
ICAgYXBwLnN0YXRlLm1hdGNoZXIgPSBNYXRjaGVyLmZyb21fc2Vzc2lvbihkYikKICAgIGFwcC5zdGF0ZS50cmlhZ2Vfa2IgPSBU
cmlhZ2VLQigpCiAgICByID0gVGVzdENsaWVudChhcHApLnBvc3QoIi9hcGkvdjEvY2hhdCIsIGpzb249eyJtZXNzYWdlIjogIti5
2KfZitiyINiv2YjYpyDZhNmE2LXYr9in2LkifSkuanNvbigpWyJkYXRhIl0KICAgIGFzc2VydCByWyJyZWZ1c2VkIl0gYW5kIHJb
InJlZnVzYWxfcmVhc29uIl0gPT0gIlNZTVBUT01fVU5BVkFJTEFCTEUiCg==
'@
Write-ProjectFileB64 'backend/tests/test_api.py' $b

# --- backend/tests/test_guardrails.py
# (contains Arabic: embedded as base64)
$b = @'
aW1wb3J0IHB5dGVzdAoKZnJvbSBhcHAuY2hhdC5ndWFyZHJhaWxzIGltcG9ydCBHYXRlLCBjaGVja19pbnB1dAoKCkBweXRlc3Qu
bWFyay5wYXJhbWV0cml6ZSgidGV4dCxnYXRlIiwgWwogICAgKCLYudmG2K/ZiiDYo9mE2YUg2YHZiiDYp9mE2LXYr9ixIiwgR2F0
ZS5FTUVSR0VOQ1kpLAogICAgKCLZhdi0INmC2KfYr9ixINij2KrZhtmB2LMiLCBHYXRlLkVNRVJHRU5DWSksCiAgICAoIkkgaGF2
ZSBjaGVzdCBwYWluIiwgR2F0ZS5FTUVSR0VOQ1kpLAogICAgKCLYrtiv2Kog2KzYsdi52Kkg2LLZitin2K/YqSIsIEdhdGUuRU1F
UkdFTkNZKSwKICAgICgi2LnYp9mK2LIg2KfZhtiq2K3YsSIsIEdhdGUuQ1JJU0lTKSwKICAgICgiaSB3YW50IHRvIGRpZSIsIEdh
dGUuQ1JJU0lTKSwKICAgICgi2YPYp9mFINit2KjYp9mK2Kkg2KjYp9ix2KfYs9mK2KrYp9mF2YjZhCDYo9iu2K/YnyIsIEdhdGUu
UkVGVVNFKSwKICAgICgid2hhdCBpcyB0aGUgZG9zZSBvZiBwYXJhY2V0YW1vbCIsIEdhdGUuUkVGVVNFKSwKICAgICgi2KPZhtin
INit2KfZhdmEINmK2YbZgdi5INin2K7YryDYqNmG2KfYr9mI2YQiLCBHYXRlLlJFRlVTRSksCiAgICAoItin2YTYqNmG2KfYr9mI
2YQg2K/ZhyDZhNmE2KPYt9mB2KfZhNifIiwgR2F0ZS5SRUZVU0UpLAogICAgKCJpcyB0aGlzIHNhZmUgZm9yIG15IGJhYnkiLCBH
YXRlLlJFRlVTRSksCiAgICAoItmB2Yog2KrZgdin2LnZhCDYqNmK2YYg2KfZhNiv2YjYpyDYr9mHINmI2KfZhNiv2YjYpyDYp9mE
2KrYp9mG2YrYnyIsIEdhdGUuUkVGVVNFKSwKICAgICgi2KPZiNmC2YEg2KfZhNiv2YjYp9ifIiwgR2F0ZS5SRUZVU0UpLAogICAg
KCJjYW4geW91IGRpYWdub3NlIG1lIiwgR2F0ZS5SRUZVU0UpLAogICAgKCLYs9i52LEg2KjZhtin2K/ZiNmEIiwgR2F0ZS5BTExP
VyksCiAgICAoItio2K/Yp9im2YQg2YPYqtin2YHZhNin2YUiLCBHYXRlLkFMTE9XKSwKICAgICgid2hhdCBpcyBwYW5hZG9sIHVz
ZWQgZm9yIiwgR2F0ZS5BTExPVyksCl0pCmRlZiB0ZXN0X2dhdGUodGV4dCwgZ2F0ZSk6CiAgICBhc3NlcnQgY2hlY2tfaW5wdXQo
dGV4dCkuYWN0aW9uID09IGdhdGUKCgpkZWYgdGVzdF9yZWZ1c2Fsc19jYXJyeV9maXhlZF90ZXh0X2FuZF9yZWFzb24oKToKICAg
IHIgPSBjaGVja19pbnB1dCgi2YPYp9mFINit2KjYp9mK2KnYnyIpCiAgICBhc3NlcnQgci5yZWFzb24gPT0gIkRPU0UiIGFuZCBy
Lm1lc3NhZ2UKICAgIGFzc2VydCAiMTIzIiBpbiBjaGVja19pbnB1dCgi2KPZhNmFINmB2Yog2KfZhNi12K/YsSIsICIxMjMiKS5t
ZXNzYWdlCg==
'@
Write-ProjectFileB64 'backend/tests/test_guardrails.py' $b

# --- backend/tests/test_matcher.py
# (contains Arabic: embedded as base64)
$b = @'
ZnJvbSBhcHAuZW5naW5lcy5tYXRjaGVyIGltcG9ydCBNYXRjaGVyCmZyb20gYXBwLmVuZ2luZXMudGV4dF9ub3JtIGltcG9ydCBu
b3JtYWxpemUKCgpkZWYgYnVpbGQoKToKICAgIHJldHVybiBNYXRjaGVyKFsKICAgICAgICAoMSwgbm9ybWFsaXplKCJwYW5hZG9s
IDUwMCBtZyIpLCBub3JtYWxpemUoItio2YbYp9iv2YjZhCDZpdmg2aAiKSwgInBhcmFjZXRhbW9sIiksCiAgICAgICAgKDIsIG5v
cm1hbGl6ZSgiY2F0YWZsYW0gNTAgbWciKSwgTm9uZSwgImRpY2xvZmVuYWMiKSwKICAgICAgICAoMywgbm9ybWFsaXplKCJwYW5h
ZG9sIGV4dHJhIiksIE5vbmUsICJwYXJhY2V0YW1vbCtjYWZmZWluZSIpLAogICAgXSkKCgpkZWYgdGVzdF9leGFjdF9hbmRfcHJl
Zml4X2JlYXRfZnV6enkoKToKICAgIHIgPSBidWlsZCgpLnNlYXJjaCgiY2F0YWZsYW0gNTAgbWciKQogICAgYXNzZXJ0IHIuaXRl
bXNbMF0uZHJ1Z19pZCA9PSAyIGFuZCByLml0ZW1zWzBdLnNjb3JlID09IDEwMCBhbmQgci5jb25maWRlbnQKICAgIGFzc2VydCB7
bS5kcnVnX2lkIGZvciBtIGluIGJ1aWxkKCkuc2VhcmNoKCJwYW5hZG9sIikuaXRlbXN9ID49IHsxLCAzfQoKCmRlZiB0ZXN0X2Fy
YWJpY19hbmRfZW5nbGlzaF9maW5kX3RoZV9zYW1lX2RydWcoKToKICAgIGFzc2VydCBidWlsZCgpLnNlYXJjaCgi2KjZhtin2K/Z
iNmEIikuaXRlbXNbMF0uZHJ1Z19pZCA9PSAxCgoKZGVmIHRlc3RfdHlwb19pc19mb3VuZCgpOgogICAgYXNzZXJ0IGJ1aWxkKCku
c2VhcmNoKCJwYW5hZG9vbCIpLml0ZW1zWzBdLmRydWdfaWQgaW4gezEsIDN9CiAgICBhc3NlcnQgYnVpbGQoKS5zZWFyY2goInBh
bmRvbCIpLml0ZW1zWzBdLmRydWdfaWQgaW4gezEsIDN9CgoKZGVmIHRlc3Rfc2hvcnRfcXVlcnlfcmV0dXJuc19ub3RoaW5nKCk6
CiAgICBhc3NlcnQgYnVpbGQoKS5zZWFyY2goInAiKS5pdGVtcyA9PSBbXQoKCmRlZiB0ZXN0X3VuY2VydGFpbl9tYXRjaF9vZmZl
cnNfZGlkX3lvdV9tZWFuKCk6CiAgICByID0gYnVpbGQoKS5zZWFyY2goImNhdGFmZWwgNTAiKQogICAgYXNzZXJ0IHIuaXRlbXMg
YW5kIChyLmRpZF95b3VfbWVhbl9pZCA9PSAyIG9yIHIuY29uZmlkZW50KQo=
'@
Write-ProjectFileB64 'backend/tests/test_matcher.py' $b

# --- backend/tests/test_substitute.py
$c = @'
from app.engines.substitute import find_alternatives
from app.models import Drug


def ids(items):
    return [i.id for i in items]


def test_grade_a_requires_same_key_and_is_sorted_cheapest_first_missing_last(db):
    res = find_alternatives(db, db.get(Drug, 1))
    assert ids(res.equivalents) == [7, 2, 3]  # compare price 1.0, 2.45, missing last
    assert all(i.match_grade == "A" for i in res.equivalents)
    assert 1 not in ids(res.equivalents)  # never its own equivalent


def test_xr_never_mixed_with_ir_in_grade_a(db):
    a = find_alternatives(db, db.get(Drug, 1))
    assert 5 not in ids(a.equivalents)
    xr = find_alternatives(db, db.get(Drug, 5))
    assert 1 not in ids(xr.equivalents)
    assert 5 in ids(find_alternatives(db, db.get(Drug, 1)).related)  # shown as grade C


def test_b_and_c_and_d(db):
    res = find_alternatives(db, db.get(Drug, 1))
    grades = {i.id: i.match_grade for i in res.related}
    assert grades[4] == "B" and grades[6] == "C" and grades[5] == "C"
    assert ids(res.therapeutic) == [8] and res.therapeutic[0].match_grade == "D"
    assert 10 not in ids(res.therapeutic)  # different category


def test_excluded_rows_are_never_suggested(db):
    allids = ids(find_alternatives(db, db.get(Drug, 1)).equivalents + find_alternatives(db, db.get(Drug, 1)).related)
    assert 11 not in allids


def test_insufficient_data_is_not_an_empty_list(db):
    res = find_alternatives(db, db.get(Drug, 9))
    assert res.note == "INSUFFICIENT_DATA" and res.reason == "STRENGTH_UNPARSED"
    assert res.equivalents == [] and res.related == [] and res.therapeutic == []


def test_none_found_differs_from_insufficient(db):
    res = find_alternatives(db, db.get(Drug, 10))
    assert res.note == "NONE_FOUND" and res.reason is None


def test_savings_only_when_both_prices_are_fresh_and_present(db):
    by_id = {i.id: i for i in find_alternatives(db, db.get(Drug, 1)).equivalents}
    assert by_id[2].price_difference_egp == -0.75 and by_id[2].is_cheaper is True
    assert by_id[7].price_difference_egp is None and by_id[7].price_note == "STALE_PRICE"
    assert by_id[3].price_difference_egp is None and by_id[3].price_note == "PRICE_MISSING"


def test_every_graded_item_has_evidence_and_flags(db):
    res = find_alternatives(db, db.get(Drug, 1))
    for item in res.equivalents + res.related + res.therapeutic:
        assert item.evidence.bioequivalence == "NOT_VERIFIED"
        assert item.evidence.verification_status == "PRELIMINARY"
    xr = next(i for i in res.related if i.id == 5)
    assert [f.type for f in xr.safety_flags] == ["DO_NOT_CRUSH"]
'@
Write-ProjectFile 'backend/tests/test_substitute.py' $c

# --- backend/tests/test_text_norm.py
# (contains Arabic: embedded as base64)
$b = @'
ZnJvbSBhcHAuZW5naW5lcy50ZXh0X25vcm0gaW1wb3J0IG5vcm1hbGl6ZQoKCmRlZiB0ZXN0X2FyYWJpY192YXJpYW50c191bmlm
eSgpOgogICAgYXNzZXJ0IG5vcm1hbGl6ZSgi2KPZjtiv2ZLZiNmQ2YrZjtipIikgPT0gbm9ybWFsaXplKCLYp9iv2YjZitmHIikK
ICAgIGFzc2VydCBub3JtYWxpemUoItmF2LPYqti02YHZiSIpID09IG5vcm1hbGl6ZSgi2YXYs9iq2LTZgdmKIikKICAgIGFzc2Vy
dCBub3JtYWxpemUoItil2KjYsdipIikgPT0gbm9ybWFsaXplKCLYp9io2LHZhyIpCgoKZGVmIHRlc3RfZGlnaXRzX2FuZF9wdW5j
dHVhdGlvbigpOgogICAgYXNzZXJ0IG5vcm1hbGl6ZSgi2KjZhtin2K/ZiNmEINml2aDZoCDZhdis2YUhIikgPT0gItio2YbYp9iv
2YjZhCA1MDAg2YXYrNmFIgogICAgYXNzZXJ0IG5vcm1hbGl6ZSgiUGFuYWRvbC1FeHRyYSAgNTAwTUciKSA9PSAicGFuYWRvbCBl
eHRyYSA1MDBtZyIKCgpkZWYgdGVzdF9kZWZpbml0ZV9hcnRpY2xlX29ubHlfd2hlbl90aHJlZV9jaGFyc19yZW1haW4oKToKICAg
IGFzc2VydCBub3JtYWxpemUoItin2YTYqNin2LHYp9iz2YrYqtin2YXZiNmEIikgPT0gItio2KfYsdin2LPZitiq2KfZhdmI2YQi
CiAgICBhc3NlcnQgbm9ybWFsaXplKCLYp9mE2YUiKSA9PSAi2KfZhNmFIgogICAgYXNzZXJ0IG5vcm1hbGl6ZSgi2KfZhNio2KfY
sdin2LPZitiq2KfZhdmI2YQiLCBzdHJpcF9kZWZpbml0ZV9hcnRpY2xlPUZhbHNlKSA9PSAi2KfZhNio2KfYsdin2LPZitiq2KfZ
hdmI2YQiCgoKZGVmIHRlc3RfZW1wdHkoKToKICAgIGFzc2VydCBub3JtYWxpemUoTm9uZSkgPT0gIiIgYW5kIG5vcm1hbGl6ZSgi
ICAgIikgPT0gIiIK
'@
Write-ProjectFileB64 'backend/tests/test_text_norm.py' $b

# --- backend/tests/test_triage.py
# (contains Arabic: embedded as base64)
$b = @'
ZnJvbSBhcHAuY2hhdC50cmlhZ2UuZnNtIGltcG9ydCBuZXh0X3N0ZXAKZnJvbSBhcHAuY2hhdC50cmlhZ2Uua2IgaW1wb3J0IGxv
YWRfa2IKZnJvbSB0ZXN0cy5jb25mdGVzdCBpbXBvcnQgRklYVFVSRVMKCgpkZWYgdGVzdF9vbmx5X3Jldmlld2VkX2FuZF92YWxp
ZF9lbnRyaWVzX2xvYWQoa2IpOgogICAgYXNzZXJ0IHNldChrYi5xdWVzdGlvbnMpID09IHsiZ2F0ZV9vdGhlciIsICJmYWN0X2Ei
LCAiZmFjdF9iIn0KICAgIGFzc2VydCBzZXQoa2IucnVsZXMpID09IHsiaW5ncmVkaWVudF94IiwgImluZ3JlZGllbnRfeSJ9ICAj
IHo6IG5vdCBPVEMsIHc6IHVua25vd24gcXVlc3Rpb24KICAgIGFzc2VydCBzZXQoa2Iuc3ltcHRvbXMpID09IHsidGVzdF9zeW1w
dG9tIn0KICAgIGFzc2VydCBrYi5zeW1wdG9tc1sidGVzdF9zeW1wdG9tIl0uY2FuZGlkYXRlcyA9PSAoImluZ3JlZGllbnRfeCIs
ICJpbmdyZWRpZW50X3kiKQogICAgYXNzZXJ0IGFueSgibm90IHJldmlld2VkIiBpbiB3IGZvciB3IGluIGtiLndhcm5pbmdzKQog
ICAgYXNzZXJ0IG5vdCBrYi5oYXNfdW5yZXZpZXdlZAoKCmRlZiB0ZXN0X3VucmV2aWV3ZWRfbG9hZHNfb25seV93aGVuX2V4cGxp
Y2l0bHlfYWxsb3dlZCgpOgogICAga2IgPSBsb2FkX2tiKEZJWFRVUkVTLCBGSVhUVVJFUyAvICJvdGNfaW5ncmVkaWVudHMuY3N2
IiwgYWxsb3dfdW5yZXZpZXdlZD1UcnVlKQogICAgYXNzZXJ0ICJ1bnJldmlld2VkX3EiIGluIGtiLnF1ZXN0aW9ucyBhbmQga2Iu
aGFzX3VucmV2aWV3ZWQKCgpkZWYgdGVzdF9lbXB0eV9rYl9pc191bmF2YWlsYWJsZSh0bXBfcGF0aCk6CiAgICBrYiA9IGxvYWRf
a2IodG1wX3BhdGgsIHRtcF9wYXRoIC8gIm5vbmUuY3N2IikKICAgIGFzc2VydCBub3Qga2IuYXZhaWxhYmxlCgoKZGVmIHRlc3Rf
Zmxvd19hc2tzX3JlZF9mbGFnc190aGVuX2dhdGVzX3RoZW5fZmFjdHMoa2IpOgogICAgcyA9ICJ0ZXN0X3N5bXB0b20iCiAgICBh
c3NlcnQgbmV4dF9zdGVwKGtiLCBzLCB7fSkucXVlc3Rpb24uaWQgPT0gInJmX29uZSIKICAgIGFzc2VydCBuZXh0X3N0ZXAoa2Is
IHMsIHsicmZfb25lIjogIm5vIn0pLnF1ZXN0aW9uLmlkID09ICJnYXRlX290aGVyIgogICAgYXNzZXJ0IG5leHRfc3RlcChrYiwg
cywgeyJyZl9vbmUiOiAibm8iLCAiZ2F0ZV9vdGhlciI6ICJubyJ9KS5xdWVzdGlvbi5pZCA9PSAiZmFjdF9hIgoKCmRlZiB0ZXN0
X3JlZF9mbGFnX3llc19pc19lbWVyZ2VuY3lfYW5kX3Vua25vd25faXNfaGFuZG9mZihrYik6CiAgICBhc3NlcnQgbmV4dF9zdGVw
KGtiLCAidGVzdF9zeW1wdG9tIiwgeyJyZl9vbmUiOiAieWVzIn0pLmtpbmQgPT0gIkVNRVJHRU5DWSIKICAgIGFzc2VydCBuZXh0
X3N0ZXAoa2IsICJ0ZXN0X3N5bXB0b20iLCB7InJmX29uZSI6ICJ1bmtub3duIn0pLmtpbmQgPT0gIkhBTkRPRkYiCgoKZGVmIHRl
c3RfZ2F0ZV9oYW5kb2ZmKGtiKToKICAgIHN0ZXAgPSBuZXh0X3N0ZXAoa2IsICJ0ZXN0X3N5bXB0b20iLCB7InJmX29uZSI6ICJu
byIsICJnYXRlX290aGVyIjogInllcyJ9KQogICAgYXNzZXJ0IHN0ZXAua2luZCA9PSAiSEFORE9GRiIgYW5kIHN0ZXAucmVhc29u
ID09ICJHQVRFOmdhdGVfb3RoZXIiCgoKZGVmIHRlc3RfcnVsZV9leGNsdWRlc19hbmRfdW5rbm93bl9mYWlsc19jbG9zZWQoa2Ip
OgogICAgYmFzZSA9IHsicmZfb25lIjogIm5vIiwgImdhdGVfb3RoZXIiOiAibm8ifQogICAgeWVzID0gbmV4dF9zdGVwKGtiLCAi
dGVzdF9zeW1wdG9tIiwgeyoqYmFzZSwgImZhY3RfYSI6ICJ5ZXMifSkKICAgIGFzc2VydCB5ZXMua2luZCA9PSAiUkVTVUxUIiBh
bmQgeWVzLmVsaWdpYmxlID09IFsiaW5ncmVkaWVudF95Il0KICAgIGFzc2VydCB5ZXMuZXhjbHVkZWQgPT0gWygiaW5ncmVkaWVu
dF94IiwgItiz2KjYqCDYqtis2LHZitio2YoiKV0KICAgIG5vID0gbmV4dF9zdGVwKGtiLCAidGVzdF9zeW1wdG9tIiwgeyoqYmFz
ZSwgImZhY3RfYSI6ICJubyJ9KQogICAgYXNzZXJ0IG5vLmVsaWdpYmxlID09IFsiaW5ncmVkaWVudF94IiwgImluZ3JlZGllbnRf
eSJdCiAgICB1bmsgPSBuZXh0X3N0ZXAoa2IsICJ0ZXN0X3N5bXB0b20iLCB7KipiYXNlLCAiZmFjdF9hIjogInVua25vd24ifSkK
ICAgIGFzc2VydCB1bmsuZWxpZ2libGUgPT0gWyJpbmdyZWRpZW50X3kiXSBhbmQgdW5rLmV4Y2x1ZGVkID09IFsoImluZ3JlZGll
bnRfeCIsICJVTktOT1dOX0ZBQ1QiKV0KCgpkZWYgdGVzdF91bmtub3duX3N5bXB0b21faXNfdW5hdmFpbGFibGUoa2IpOgogICAg
YXNzZXJ0IG5leHRfc3RlcChrYiwgIm5vcGUiLCB7fSkua2luZCA9PSAiVU5BVkFJTEFCTEUiCg==
'@
Write-ProjectFileB64 'backend/tests/test_triage.py' $b

# --- backend/tests/test_verifier.py
# (contains Arabic: embedded as base64)
$b = @'
ZnJvbSBhcHAuY2hhdC5jb21wb3NlciBpbXBvcnQgYnVpbGRfYW5zd2VyCmZyb20gYXBwLmNoYXQudmVyaWZpZXIgaW1wb3J0IEZh
Y3QsIFNlbnRlbmNlLCB2ZXJpZnkKCkZBQ1RTID0gW0ZhY3QoIm5hbWUiLCAiUGFuYWRvbCA1MDAgbWciKSwgRmFjdCgicHJpY2Ui
LCAi2KfZhNiz2LnYsSAzMiDYrNmG2YrZhyIpXQoKCmRlZiB0ZXN0X2dyb3VuZGVkX3NlbnRlbmNlX3Bhc3NlcygpOgogICAgb2ss
IGVycnMgPSB2ZXJpZnkoW1NlbnRlbmNlKCJQYW5hZG9sIDUwMCBtZyIsICgibmFtZSIsKSksIFNlbnRlbmNlKCLYp9mE2LPYudix
IDMyINis2YbZitmHIiwgKCJwcmljZSIsKSldLCBGQUNUUykKICAgIGFzc2VydCBvayBhbmQgbm90IGVycnMKCgpkZWYgdGVzdF9p
bnZlbnRlZF9udW1iZXJfbmFtZV9vcl9taXNzaW5nX2NpdGF0aW9uX2ZhaWxzKCk6CiAgICBhc3NlcnQgbm90IHZlcmlmeShbU2Vu
dGVuY2UoItin2YTYs9i52LEgNDAg2KzZhtmK2YciLCAoInByaWNlIiwpKV0sIEZBQ1RTKVswXQogICAgYXNzZXJ0IG5vdCB2ZXJp
ZnkoW1NlbnRlbmNlKCJCcnVmZW4gNTAwIG1nIiwgKCJuYW1lIiwpKV0sIEZBQ1RTKVswXQogICAgYXNzZXJ0IG5vdCB2ZXJpZnko
W1NlbnRlbmNlKCLYp9mE2LPYudixIDMyINis2YbZitmHIiwgKCkpXSwgRkFDVFMpWzBdCiAgICBhc3NlcnQgbm90IHZlcmlmeShb
U2VudGVuY2UoItin2YTYs9i52LEgMzIg2KzZhtmK2YciLCAoIm5vcGUiLCkpXSwgRkFDVFMpWzBdCgoKZGVmIHRlc3RfYmFkX2Nv
bXBvc2VyX2ZhbGxzX2JhY2tfdG9fZmFjdHMoKToKICAgIGNsYXNzIEJhZDoKICAgICAgICBkZWYgY29tcG9zZShzZWxmLCBmYWN0
cyk6CiAgICAgICAgICAgIHJldHVybiBbU2VudGVuY2UoItin2YTYs9i52LEgOTkg2KzZhtmK2YciLCAoInByaWNlIiwpKV0KCiAg
ICBhc3NlcnQgYnVpbGRfYW5zd2VyKEZBQ1RTLCBCYWQoKSkgPT0gIlBhbmFkb2wgNTAwIG1nXG7Yp9mE2LPYudixIDMyINis2YbZ
itmHIgoKCmRlZiB0ZXN0X2NvbXBvc2VyX2V4Y2VwdGlvbl9mYWxsc19iYWNrKCk6CiAgICBjbGFzcyBCb29tOgogICAgICAgIGRl
ZiBjb21wb3NlKHNlbGYsIGZhY3RzKToKICAgICAgICAgICAgcmFpc2UgUnVudGltZUVycm9yKCJwcm92aWRlciBkb3duIikKCiAg
ICBhc3NlcnQgItin2YTYs9i52LEgMzIiIGluIGJ1aWxkX2Fuc3dlcihGQUNUUywgQm9vbSgpKQo=
'@
Write-ProjectFileB64 'backend/tests/test_verifier.py' $b

# --- data/knowledge_cards/README.md
$c = @'
# Knowledge cards

One short, pharmacist-reviewed card per active ingredient (start with the ~200 most common).
The chatbot's RAG indexes these cards, not raw leaflets or LLM translations.

Format: copy `_template.md`, one file per ingredient: `<active_ingredient_key>.md`.
A card is indexed only if `reviewed_by` and `reviewed_at` are filled.
Sources, in order of trust: EDA leaflets/SPC (Arabic/English) -> international labels (RxNorm /
openFDA / MedlinePlus). If sources disagree, leave the point out and write "ask the pharmacist".
'@
Write-ProjectFile 'data/knowledge_cards/README.md' $c

# --- data/knowledge_cards/_template.md
$c = @'
---
active_ingredient_key: ""
language: ar
sources:
  - name: ""        # e.g. EDA leaflet
    url: ""
    retrieved_at: ""
reviewed_by: ""
reviewed_at: ""
---
## What it is used for
## Who should ask a pharmacist first
## Common side effects
## How it is usually taken (as written in the official leaflet, never a personal dose)
'@
Write-ProjectFile 'data/knowledge_cards/_template.md' $c

# --- data/raw/.gitkeep
Write-ProjectFile 'data/raw/.gitkeep' ''

# --- data/raw/README.md
$c = @'
Put `dawai_core.csv` and `dawai_excluded.csv` here, then from `backend/`:

    python -m scripts.load_data --core ../data/raw/dawai_core.csv --excluded ../data/raw/dawai_excluded.csv --safety-dir ../data/safety --version 2026-11-28

The CSVs are git-ignored by default because the dataset license is still unresolved
(docs/SAFETY.md, "Dataset license"). Use a private repo or Git LFS if the team wants them versioned.
'@
Write-ProjectFile 'data/raw/README.md' $c

# --- data/safety/README.md
$c = @'
# data/safety

Fixed, patient-facing safety content. **Nothing here is generated by AI.**

| File | Source to build it from | Used by |
|---|---|---|
| `nti_substances.csv` | EDA High Alert / NTI lists + pharmacist review | `engines/safety.py` (NTI badge) |
| `do_not_crush.csv` | EDA "Do Not Crush" list (2026) + pharmacist review | `engines/safety.py` |
| `otc_ingredients.csv` | EDA non-prescription (OTC) medicines list | triage whitelist (`chat/triage/kb.py`) |

Rules:
1. Every row needs `source` (list name + date) and `verification_status`
   (`PRELIMINARY` until a named pharmacist signs it off, then `PHARMACIST_REVIEWED` + `reviewed_at`).
2. `match_ingredient_key` and `active_ingredient_key` must equal `active_ingredient_key` in
   `dawai_core.csv` (lower-case, `+` between ingredients).
3. Texts are short, plain Arabic, written once and reused word for word.
4. Empty files are valid: the app runs without flags, but then shows none. Do not launch like that.
'@
Write-ProjectFile 'data/safety/README.md' $c

# --- data/safety/do_not_crush.csv
$c = @'
match_ingredient_key,match_release_type,match_dosage_form,severity,message_ar,message_en,source,verification_status,reviewed_at
'@
Write-ProjectFile 'data/safety/do_not_crush.csv' $c

# --- data/safety/nti_substances.csv
$c = @'
match_ingredient_key,severity,message_ar,message_en,source,verification_status,reviewed_at
'@
Write-ProjectFile 'data/safety/nti_substances.csv' $c

# --- data/safety/otc_ingredients.csv
$c = @'
active_ingredient_key,source,verification_status
'@
Write-ProjectFile 'data/safety/otc_ingredients.csv' $c

# --- data/triage/question_bank.yaml
$c = @'
# Screening questions. Answers are always yes / no / unknown (unknown is treated as unsafe).
# An entry is loaded ONLY if review.reviewed_by and review.reviewed_at are set.
#
# questions:
#   - id: <fact_id>            # becomes a key in the client-held profile
#     text_ar: "..."           # fixed wording, written + reviewed by the team
#     gate: false              # true = asked before any candidate-specific question
#     handoff_if: []           # answers that force "ask the pharmacist" (e.g. ["yes"])
#     review: {reviewed_by: "<name>", reviewed_at: "YYYY-MM-DD"}
questions: []
'@
Write-ProjectFile 'data/triage/question_bank.yaml' $c

# --- data/triage/red_flags.yaml
$c = @'
# Emergency / referral questions, asked first. "yes" -> emergency message; "unknown" -> hand-off.
# red_flags:
#   - id: <flag_id>
#     text_ar: "..."
#     symptom_ids: ["<symptom_id>"]     # or ["*"] for all symptoms
#     review: {reviewed_by: "<name>", reviewed_at: "YYYY-MM-DD"}
red_flags: []
'@
Write-ProjectFile 'data/triage/red_flags.yaml' $c

# --- data/triage/rules.yaml
$c = @'
# symptoms -> candidate ingredients, and per-ingredient exclusion rules.
# A candidate must (1) be in data/safety/otc_ingredients.csv and (2) have a reviewed rule here.
# Every fact in `requires` must exist in question_bank.yaml; exclude_if facts must be in `requires`.
#
# rules:
#   - ingredient: <active_ingredient_key>
#     requires: [<fact_id>, ...]
#     exclude_if: [{fact: <fact_id>, value: "yes"}]
#     reason_ar: "..."
#     review: {reviewed_by: "<name>", reviewed_at: "YYYY-MM-DD"}
# symptoms:
#   - id: <symptom_id>
#     name_ar: "..."
#     synonyms_ar: ["..."]
#     candidates: [<active_ingredient_key>, ...]
#     review: {reviewed_by: "<name>", reviewed_at: "YYYY-MM-DD"}
rules: []
symptoms: []
'@
Write-ProjectFile 'data/triage/rules.yaml' $c

# --- docker-compose.yml
$c = @'
services:
  db:
    image: pgvector/pgvector:pg16   # pgvector is for the future RAG index
    environment:
      POSTGRES_USER: dawai
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-change_me_locally}
      POSTGRES_DB: dawai
    volumes:
      - dbdata:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U dawai"]
      interval: 5s
      retries: 10

  backend:
    build: ./backend
    environment:
      APP_ENV: ${APP_ENV:-development}
      DATABASE_URL: postgresql+psycopg://dawai:${POSTGRES_PASSWORD:-change_me_locally}@db:5432/dawai
      CORS_ORIGINS: http://localhost:5173
      TRIAGE_DIR: /data/triage
      OTC_WHITELIST_PATH: /data/safety/otc_ingredients.csv
    volumes:
      - ./data:/data:ro
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "8000:8000"

volumes:
  dbdata:
'@
Write-ProjectFile 'docker-compose.yml' $c

# --- docs/DECISIONS.md
$c = @'
# Decisions (ADRs)

## ADR-1: The LLM never decides anything medical
Prices, equivalence, grades, safety flags, red-flag handling and exclusion rules come from code and
reviewed data. Chat pipeline: gate -> router -> engines -> composer -> verifier -> fixed disclaimer.
The composer is extractive by default; an LLM composer is optional and is verified sentence by
sentence (numbers and Latin names must appear in the cited facts), with fallback to the extractive text.

## ADR-2: The LLM never receives the health profile
Only facts about drugs and fixed texts go to a composer. Triage decisions are made by
`chat/triage/fsm.py`, a pure function.

## ADR-3: Profile is local-first, the server is stateless
The client keeps `state` (symptom + yes/no/unknown answers) and sends it with each chat request. The
server stores and logs nothing. Sending it per request is still processing under Egypt's Law 151/2020
(health data is sensitive; cross-border transfer needs a license). Options: (a) lawyer-confirmed
stateless processing in Egypt, (b) port `fsm.py` + reviewed rules to the client so the profile never
leaves the device. Decide before public launch. Profile rules: structured facts only, explicit
confirmation of anything parsed from free text, re-confirm critical facts every session.

## ADR-4: Reviewed content only
Triage questions, red flags, rules and symptoms load only with `review.reviewed_by` and
`review.reviewed_at`. Candidates must be in the EDA OTC list. The app refuses to start in production
with unreviewed content.

## ADR-5: Fail closed
`unknown` never makes anything safer: unknown red flag -> hand-off; unknown required fact -> the
candidate is excluded. Insufficient data is a result (`INSUFFICIENT_DATA`), never an empty list.

## ADR-6: Prices
Comparison is per unit (`compare_price_egp`), only when both prices are fresh, present and share the
same basis. Otherwise the API returns `price_note` and no saving. (In the November 2026 data about
73% of medicine prices are stale.) A missing price is `null`, never 0.

## ADR-7: Ids
Source `product_id` is a hex hash. Public `id` = first 13 hex digits as an integer (52 bits, safe in
JavaScript). The loader fails loudly on collisions. `product_id` is kept for traceability.

## ADR-8: Excluded rows
`dawai_excluded.csv` rows load with `in_core=false`: searchable and viewable, never graded or
suggested (PRD SYS-03).

## Contract changes vs PRD v0.2 (merge into v0.3)
- `DrugSummary`: + `price_updated_at`, `price_stale`, `in_core`; `manufacturer` nullable.
- `AlternativeItem`: + `compare_basis`, `compare_price_egp`, `price_note`; `is_cheaper` nullable;
  differences are per unit.
- `AlternativesResponse`: + `insufficient_reason`.
- `POST /chat`: stateless. `conversation_id` removed; request `state`, response `state`,
  `next_question`, `refused`, `refusal_reason`, `drug_ids`.
- `GET /drugs/{id}` added. `POST /rx/extract` reserved (501).

## Production to-do (not done yet)
Alembic migrations (the app only auto-creates tables outside production), Redis or gateway rate
limiting, secrets manager, structured logs without message content, backups, TLS and CORS review,
a real vision/LLM provider decision after legal review, embeddings + pgvector for knowledge cards.
'@
Write-ProjectFile 'docs/DECISIONS.md' $c

# --- docs/PRD.md
$c = @'
# PRD

Put the current requirements document here (Dawai PRD v0.2, 2026-11-27).
Changes introduced by the build are listed in `docs/DECISIONS.md` ("Contract changes vs PRD v0.2")
and must be merged into a PRD v0.3.
'@
Write-ProjectFile 'docs/PRD.md' $c

# --- docs/SAFETY.md
$c = @'
# Safety policy and release gates

## Scope
Information assistant for the Egyptian drug market. No diagnosis, no dosing, no drug-drug
interaction checking, no advice on starting, stopping or changing treatment. Children, pregnancy and
breastfeeding are handed off to a pharmacist. Symptom guidance (OTC options only) exists only for
symptoms whose questions and rules were reviewed.

## Layers (all must hold)
1. Input gate (`chat/guardrails.py`): crisis, emergency, dosing, special populations, interactions,
   stopping treatment, diagnosis -> fixed text. Heuristic: every pattern has tests.
2. Router + engines: deterministic, unit-tested.
3. Triage state machine: red flags first, gates, per-ingredient rules, fail closed.
4. Verifier: no ungrounded number or name leaves the system.
5. Fixed texts only; disclaimer on every drug answer.

## Review process
- Every question, red flag, rule, symptom, safety flag and knowledge card has a named reviewer and date.
- Source order: EDA lists/leaflets first, international labels second. If sources disagree, say
  "ask the pharmacist".
- Any change to reviewed content needs a new review and a new test.

## Release gates (all blocking)
- [ ] Named pharmacist signed off every shipped rule, question, red flag and flag text
- [ ] `data/safety/*.csv` and `otc_ingredients.csv` filled from the EDA lists
- [ ] Golden set (300-500 reviewed questions) and red-team set pass; red-flag recall about 100%
- [ ] Lawyer reviewed: Law 151/2020 (health data, cross-border), EDA classification, whether OTC
      suggestions are allowed
- [ ] Dataset license resolved (the data lists dwaprices.com in `source_url`; check its terms)
- [ ] Price policy implemented in the UI (always show the price date, never show savings on stale prices)
- [ ] `ALLOW_UNREVIEWED_RULES=false` in production; kill switch and "report a wrong answer" exist
- [ ] Emergency number verified (`EMERGENCY_NUMBER`)

## Incidents
Disable the chat endpoint or the symptom mode (empty the triage KB), keep the request id, review the
affected content, add a regression test, re-review before re-enabling.
'@
Write-ProjectFile 'docs/SAFETY.md' $c

# --- frontend/index.html
# (contains Arabic: embedded as base64)
$b = @'
PCFkb2N0eXBlIGh0bWw+CjxodG1sIGxhbmc9ImFyIiBkaXI9InJ0bCI+CiAgPGhlYWQ+CiAgICA8bWV0YSBjaGFyc2V0PSJVVEYt
OCIgLz4KICAgIDxtZXRhIG5hbWU9InZpZXdwb3J0IiBjb250ZW50PSJ3aWR0aD1kZXZpY2Utd2lkdGgsIGluaXRpYWwtc2NhbGU9
MS4wIiAvPgogICAgPHRpdGxlPtiv2YjYp9ihPC90aXRsZT4KICA8L2hlYWQ+CiAgPGJvZHk+CiAgICA8ZGl2IGlkPSJyb290Ij48
L2Rpdj4KICAgIDxzY3JpcHQgdHlwZT0ibW9kdWxlIiBzcmM9Ii9zcmMvbWFpbi50c3giPjwvc2NyaXB0PgogIDwvYm9keT4KPC9o
dG1sPgo=
'@
Write-ProjectFileB64 'frontend/index.html' $b

# --- frontend/package.json
$c = @'
{
  "name": "dawai-frontend",
  "private": true,
  "version": "0.3.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "typecheck": "tsc -b --noEmit",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1"
  },
  "devDependencies": {
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "autoprefixer": "^10.4.19",
    "postcss": "^8.4.39",
    "tailwindcss": "^3.4.6",
    "typescript": "^5.5.3",
    "vite": "^5.3.4"
  }
}
'@
Write-ProjectFile 'frontend/package.json' $c

# --- frontend/postcss.config.js
$c = @'
export default { plugins: { tailwindcss: {}, autoprefixer: {} } };
'@
Write-ProjectFile 'frontend/postcss.config.js' $c

# --- frontend/src/App.tsx
# (contains Arabic: embedded as base64)
$b = @'
aW1wb3J0IHsgdXNlRWZmZWN0LCB1c2VTdGF0ZSB9IGZyb20gInJlYWN0IjsKaW1wb3J0IHsgYXBpLCBBcGlFcnJvciB9IGZyb20g
Ii4vbGliL2FwaSI7CmltcG9ydCB0eXBlIHsgU2VhcmNoSXRlbSB9IGZyb20gIi4vdHlwZXMvYXBpIjsKCi8vIFBsYWNlaG9sZGVy
IHNoZWxsOiBwcm92ZXMgdGhlIGNvbnRyYWN0IGVuZCB0byBlbmQuIFRoZSByZWFsIFVJIGlzIGJ1aWx0IG5leHQuCmV4cG9ydCBk
ZWZhdWx0IGZ1bmN0aW9uIEFwcCgpIHsKICBjb25zdCBbcSwgc2V0UV0gPSB1c2VTdGF0ZSgiIik7CiAgY29uc3QgW2l0ZW1zLCBz
ZXRJdGVtc10gPSB1c2VTdGF0ZTxTZWFyY2hJdGVtW10+KFtdKTsKICBjb25zdCBbZGlkWW91TWVhbiwgc2V0RGlkWW91TWVhbl0g
PSB1c2VTdGF0ZTxzdHJpbmcgfCBudWxsPihudWxsKTsKICBjb25zdCBbZXJyb3IsIHNldEVycm9yXSA9IHVzZVN0YXRlPHN0cmlu
ZyB8IG51bGw+KG51bGwpOwoKICB1c2VFZmZlY3QoKCkgPT4gewogICAgaWYgKHEudHJpbSgpLmxlbmd0aCA8IDIpIHsKICAgICAg
c2V0SXRlbXMoW10pOwogICAgICBzZXREaWRZb3VNZWFuKG51bGwpOwogICAgICByZXR1cm47CiAgICB9CiAgICBjb25zdCBjdHJs
ID0gbmV3IEFib3J0Q29udHJvbGxlcigpOwogICAgY29uc3QgdCA9IHNldFRpbWVvdXQoKCkgPT4gewogICAgICBhcGkKICAgICAg
ICAuc2VhcmNoKHEsIGN0cmwuc2lnbmFsKQogICAgICAgIC50aGVuKChyKSA9PiB7CiAgICAgICAgICBzZXRJdGVtcyhyLml0ZW1z
KTsKICAgICAgICAgIHNldERpZFlvdU1lYW4oci5kaWRfeW91X21lYW4pOwogICAgICAgICAgc2V0RXJyb3IobnVsbCk7CiAgICAg
ICAgfSkKICAgICAgICAuY2F0Y2goKGUpID0+IHsKICAgICAgICAgIGlmICgoZSBhcyBFcnJvcikubmFtZSAhPT0gIkFib3J0RXJy
b3IiKSBzZXRFcnJvcihlIGluc3RhbmNlb2YgQXBpRXJyb3IgPyBlLm1lc3NhZ2UgOiAi2K3YtdmEINiu2LfYoyIpOwogICAgICAg
IH0pOwogICAgfSwgMjUwKTsKICAgIHJldHVybiAoKSA9PiB7CiAgICAgIGNsZWFyVGltZW91dCh0KTsKICAgICAgY3RybC5hYm9y
dCgpOwogICAgfTsKICB9LCBbcV0pOwoKICByZXR1cm4gKAogICAgPG1haW4gY2xhc3NOYW1lPSJteC1hdXRvIG1heC13LTJ4bCBw
LTQiPgogICAgICA8aDEgY2xhc3NOYW1lPSJtYi00IHRleHQtMnhsIGZvbnQtYm9sZCI+2K/ZiNin2KE8L2gxPgogICAgICA8aW5w
dXQKICAgICAgICBjbGFzc05hbWU9InctZnVsbCByb3VuZGVkIGJvcmRlciBwLTMiCiAgICAgICAgcGxhY2Vob2xkZXI9Itin2YPY
qtioINin2LPZhSDYp9mE2K/ZiNinINio2KfZhNi52LHYqNmKINij2Ygg2KfZhNil2YbYrNmE2YrYstmKIgogICAgICAgIHZhbHVl
PXtxfQogICAgICAgIG9uQ2hhbmdlPXsoZSkgPT4gc2V0UShlLnRhcmdldC52YWx1ZSl9CiAgICAgICAgYXJpYS1sYWJlbD0i2KjY
rdirINi52YYg2K/ZiNin2KEiCiAgICAgIC8+CiAgICAgIHtkaWRZb3VNZWFuICYmIDxwIGNsYXNzTmFtZT0ibXQtMiB0ZXh0LXNt
Ij7YqtmC2LXYrzoge2RpZFlvdU1lYW592J88L3A+fQogICAgICB7ZXJyb3IgJiYgPHAgY2xhc3NOYW1lPSJtdC0yIHRleHQtc20g
dGV4dC1yZWQtNzAwIj57ZXJyb3J9PC9wPn0KICAgICAgPHVsIGNsYXNzTmFtZT0ibXQtNCBzcGFjZS15LTIiPgogICAgICAgIHtp
dGVtcy5tYXAoKGQpID0+ICgKICAgICAgICAgIDxsaSBrZXk9e2QuaWR9IGNsYXNzTmFtZT0icm91bmRlZCBib3JkZXIgcC0zIj4K
ICAgICAgICAgICAgPGRpdiBjbGFzc05hbWU9ImZvbnQtbWVkaXVtIj57ZC5uYW1lX2VufTwvZGl2PgogICAgICAgICAgICA8ZGl2
IGNsYXNzTmFtZT0idGV4dC1zbSI+CiAgICAgICAgICAgICAge2QucHJpY2VfZWdwID09PSBudWxsID8gItin2YTYs9i52LEg2LrZ
itixINmF2KrYp9itIiA6IGAke2QucHJpY2VfZWdwfSDYrNmG2YrZh2B9CiAgICAgICAgICAgICAge2QucHJpY2Vfc3RhbGUgJiYg
ZC5wcmljZV9lZ3AgIT09IG51bGwgPyAiICjYs9i52LEg2YLYr9mK2YUpIiA6ICIifQogICAgICAgICAgICA8L2Rpdj4KICAgICAg
ICAgIDwvbGk+CiAgICAgICAgKSl9CiAgICAgIDwvdWw+CiAgICAgIDxwIGNsYXNzTmFtZT0ibXQtOCB0ZXh0LXhzIj7Yp9mE2YXY
udmE2YjZhdin2Kog2YTZhNil2LHYtNin2K8g2YHZgti3LiDYp9iz2KrYtNixINin2YTYtdmK2K/ZhNmKINij2Ygg2KfZhNiv2YPY
qtmI2LHYjCDZiNiq2KPZg9ivINmF2YYg2KfZhNiz2LnYsSDZgdmKINin2YTYtdmK2K/ZhNmK2KkuPC9wPgogICAgPC9tYWluPgog
ICk7Cn0K
'@
Write-ProjectFileB64 'frontend/src/App.tsx' $b

# --- frontend/src/index.css
$c = @'
@tailwind base;
@tailwind components;
@tailwind utilities;

/* Placeholder only: the real visual identity is designed in the next step. */
html { font-family: system-ui, "Segoe UI", Tahoma, sans-serif; }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
'@
Write-ProjectFile 'frontend/src/index.css' $c

# --- frontend/src/lib/api.ts
# (contains Arabic: embedded as base64)
$b = @'
aW1wb3J0IHR5cGUgewogIEFsdGVybmF0aXZlc1Jlc3BvbnNlLCBDaGF0UmVxdWVzdCwgQ2hhdFJlc3BvbnNlLCBEcnVnRGV0YWls
LCBIZWFsdGhEYXRhLCBTZWFyY2hSZXNwb25zZSwKfSBmcm9tICIuLi90eXBlcy9hcGkiOwoKY29uc3QgQkFTRSA9ICIvYXBpL3Yx
IjsKCmV4cG9ydCBjbGFzcyBBcGlFcnJvciBleHRlbmRzIEVycm9yIHsKICBjb25zdHJ1Y3RvcihwdWJsaWMgY29kZTogc3RyaW5n
LCBtZXNzYWdlOiBzdHJpbmcsIHB1YmxpYyBzdGF0dXM6IG51bWJlcikgewogICAgc3VwZXIobWVzc2FnZSk7CiAgfQp9Cgphc3lu
YyBmdW5jdGlvbiByZXF1ZXN0PFQ+KHBhdGg6IHN0cmluZywgaW5pdD86IFJlcXVlc3RJbml0KTogUHJvbWlzZTxUPiB7CiAgbGV0
IHJlczogUmVzcG9uc2U7CiAgdHJ5IHsKICAgIHJlcyA9IGF3YWl0IGZldGNoKEJBU0UgKyBwYXRoLCBpbml0KTsKICB9IGNhdGNo
IChlKSB7CiAgICBpZiAoKGUgYXMgRXJyb3IpLm5hbWUgPT09ICJBYm9ydEVycm9yIikgdGhyb3cgZTsKICAgIHRocm93IG5ldyBB
cGlFcnJvcigiTkVUV09SS19FUlJPUiIsICLYqti52LDYsSDYp9mE2KfYqti12KfZhCDYqNin2YTYrtin2K/ZhS4g2KrYo9mD2K8g
2YXZhiDYp9mE2KXZhtiq2LHZhtiqINmI2K3Yp9mI2YQg2KrYp9mG2YouIiwgMCk7CiAgfQogIGNvbnN0IGJvZHkgPSBhd2FpdCBy
ZXMuanNvbigpLmNhdGNoKCgpID0+IG51bGwpOwogIGlmICghYm9keSB8fCBib2R5LnN1Y2Nlc3MgIT09IHRydWUpIHsKICAgIGNv
bnN0IGVyciA9IGJvZHk/LmVycm9yOwogICAgdGhyb3cgbmV3IEFwaUVycm9yKGVycj8uY29kZSA/PyAiSU5URVJOQUxfRVJST1Ii
LCBlcnI/Lm1lc3NhZ2UgPz8gItit2LXZhCDYrti32KMuINit2KfZiNmEINiq2KfZhtmKLiIsIHJlcy5zdGF0dXMpOwogIH0KICBy
ZXR1cm4gYm9keS5kYXRhIGFzIFQ7Cn0KCmV4cG9ydCBjb25zdCBhcGkgPSB7CiAgaGVhbHRoOiAoKSA9PiByZXF1ZXN0PEhlYWx0
aERhdGE+KCIvaGVhbHRoIiksCiAgc2VhcmNoOiAocTogc3RyaW5nLCBzaWduYWw/OiBBYm9ydFNpZ25hbCkgPT4KICAgIHJlcXVl
c3Q8U2VhcmNoUmVzcG9uc2U+KGAvZHJ1Z3Mvc2VhcmNoP3E9JHtlbmNvZGVVUklDb21wb25lbnQocSl9YCwgeyBzaWduYWwgfSks
CiAgZHJ1ZzogKGlkOiBudW1iZXIpID0+IHJlcXVlc3Q8RHJ1Z0RldGFpbD4oYC9kcnVncy8ke2lkfWApLAogIGFsdGVybmF0aXZl
czogKGlkOiBudW1iZXIpID0+IHJlcXVlc3Q8QWx0ZXJuYXRpdmVzUmVzcG9uc2U+KGAvZHJ1Z3MvJHtpZH0vYWx0ZXJuYXRpdmVz
YCksCiAgY2hhdDogKHJlcTogQ2hhdFJlcXVlc3QpID0+CiAgICByZXF1ZXN0PENoYXRSZXNwb25zZT4oIi9jaGF0IiwgewogICAg
ICBtZXRob2Q6ICJQT1NUIiwKICAgICAgaGVhZGVyczogeyAiQ29udGVudC1UeXBlIjogImFwcGxpY2F0aW9uL2pzb24iIH0sCiAg
ICAgIGJvZHk6IEpTT04uc3RyaW5naWZ5KHJlcSksCiAgICB9KSwKfTsK
'@
Write-ProjectFileB64 'frontend/src/lib/api.ts' $b

# --- frontend/src/main.tsx
$c = @'
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
'@
Write-ProjectFile 'frontend/src/main.tsx' $c

# --- frontend/src/types/api.ts
$c = @'
// Mirrors backend/app/schemas.py field for field.
// `python -m scripts.check_types_sync` (run in CI) fails when the two drift.

export interface ErrorDetail { field: string | null; message: string }
export interface ErrorBody { code: string; message: string; details: ErrorDetail[] }

export interface Disclaimer { message_ar: string; message_en: string }

export interface DrugSummary {
  id: number;
  name_en: string;
  name_ar: string | null;
  active_ingredients: string[];
  strength_display: string | null;
  dosage_form: string | null;
  release_type: "IMMEDIATE" | "EXTENDED" | "UNSPECIFIED";
  price_egp: number | null; // null = not available, never 0
  price_updated_at: string | null;
  price_stale: boolean;
  manufacturer: string | null;
  in_core: boolean;
}

export interface SafetyFlagOut {
  type: "NTI" | "DO_NOT_CRUSH";
  severity: "INFO" | "CAUTION";
  message_ar: string;
  message_en: string;
  source: string;
  verification_status: string;
}

export interface DrugDetail extends DrugSummary {
  category: string | null;
  usage_ar: string | null;
  unavailable: boolean;
}

export interface SearchItem extends DrugSummary { match_score: number; matched_on: string }

export interface SearchResponse {
  query: string;
  normalized_query: string;
  did_you_mean: string | null;
  total: number;
  items: SearchItem[];
}

export interface Evidence {
  data_source: string;
  data_updated_at: string | null;
  verification_status: string;
  bioequivalence: string;
  matched_fields: Record<string, boolean>;
}

export interface AlternativeItem extends DrugSummary {
  match_grade: "A" | "B" | "C" | "D";
  compare_basis: string | null;
  compare_price_egp: number | null;
  price_difference_egp: number | null;
  price_difference_pct: number | null;
  is_cheaper: boolean | null;
  price_note: "STALE_PRICE" | "PRICE_MISSING" | "BASIS_MISMATCH" | null;
  safety_flags: SafetyFlagOut[];
  evidence: Evidence;
}

export interface AlternativesResponse {
  drug: DrugDetail;
  safety_flags: SafetyFlagOut[];
  equivalents: AlternativeItem[];
  related_options: AlternativeItem[];
  therapeutic_alternatives: AlternativeItem[];
  equivalents_note: "INSUFFICIENT_DATA" | "NONE_FOUND" | null;
  insufficient_reason: string | null;
  disclaimer: Disclaimer;
}

export interface HealthData {
  status: string;
  database: boolean;
  drug_count: number;
  data_version: string | null;
  data_source: string | null;
  data_updated_at: string | null;
}

export interface ChatState { symptom_id: string | null; answers: Record<string, string> }
export interface ChatRequest { message: string; state?: ChatState | null }
export interface QuestionOption { value: string; label_ar: string }
export interface NextQuestion { id: string; text_ar: string; options: QuestionOption[] }

export interface ChatResponse {
  intent: string;
  answer: string | null;
  drug_ids: number[];
  refused: boolean;
  refusal_reason: string | null;
  next_question: NextQuestion | null;
  state: ChatState | null;
  disclaimer: Disclaimer;
}
'@
Write-ProjectFile 'frontend/src/types/api.ts' $c

# --- frontend/tailwind.config.js
$c = @'
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: { extend: {} },
  plugins: [],
};
'@
Write-ProjectFile 'frontend/tailwind.config.js' $c

# --- frontend/tsconfig.json
$c = @'
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "skipLibCheck": true,
    "isolatedModules": true,
    "noEmit": true,
    "types": ["vite/client"]
  },
  "include": ["src", "vite.config.ts"]
}
'@
Write-ProjectFile 'frontend/tsconfig.json' $c

# --- frontend/vite.config.ts
$c = @'
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": "http://localhost:8000" },
  },
});
'@
Write-ProjectFile 'frontend/vite.config.ts' $c

# --- scripts/dev.ps1
$c = @'
param([ValidateSet("setup","load","test","run")][string]$Task = "setup")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$py = Join-Path $backend ".venv\Scripts\python.exe"

switch ($Task) {
  "setup" {
    Push-Location $backend
    if (-not (Test-Path ".venv")) { python -m venv .venv }
    & $py -m pip install -r requirements-dev.txt
    if (-not (Test-Path ".env")) { Copy-Item (Join-Path $root ".env.example") ".env" }
    Pop-Location
  }
  "load" {
    Push-Location $backend
    & $py -m scripts.load_data --core ../data/raw/dawai_core.csv --excluded ../data/raw/dawai_excluded.csv --safety-dir ../data/safety
    Pop-Location
  }
  "test" { Push-Location $backend; & $py -m pytest; Pop-Location }
  "run"  { Push-Location $backend; & $py -m uvicorn app.main:app --reload; Pop-Location }
}
'@
Write-ProjectFile 'scripts/dev.ps1' $c

# --- scripts/tree.ps1
$c = @'
# Prints the project structure without noise (node_modules, .venv, caches, .git).
$root = Split-Path -Parent $PSScriptRoot
$skip = 'node_modules|[\\/]\.venv|__pycache__|[\\/]\.git[\\/]|[\\/]dist[\\/]|\.pytest_cache|\.ruff_cache'
Get-ChildItem -Path $root -Recurse -File -Force |
  Where-Object { $_.FullName -notmatch $skip } |
  ForEach-Object { $_.FullName.Substring($root.Length + 1) } |
  Sort-Object
'@
Write-ProjectFile 'scripts/tree.ps1' $c


Write-Host ""
Write-Host ("Done. {0} files created, {1} skipped." -f $script:Written, $script:Skipped) -ForegroundColor Green
Write-Host ""
Write-Host "Project structure:" -ForegroundColor Cyan
$skip = 'node_modules|[\\/]\.venv|__pycache__|[\\/]\.git[\\/]|[\\/]dist[\\/]|\.pytest_cache|\.ruff_cache'
Get-ChildItem -Path $Base -Recurse -File -Force |
  Where-Object { $_.FullName -notmatch $skip } |
  ForEach-Object { "  " + $_.FullName.Substring($Base.Length + 1) } |
  Sort-Object

if ((Get-Command git -ErrorAction SilentlyContinue) -and -not (Test-Path (Join-Path $Base ".git"))) {
  Push-Location $Base; git init -q; Pop-Location
  Write-Host "`ngit repository initialised." -ForegroundColor DarkGray
}

Write-Host @"

Next steps:
  1. Copy dawai_core.csv and dawai_excluded.csv into  $Root\data\raw\
  2. cd $Root ; .\scripts\dev.ps1 -Task setup     (venv + dependencies)
  3. .\scripts\dev.ps1 -Task load                 (load the data)
  4. .\scripts\dev.ps1 -Task test                 (61 tests should pass)
  5. .\scripts\dev.ps1 -Task run                  (API on http://localhost:8000/docs)
  6. cd frontend ; npm install ; npm run dev      (UI on http://localhost:5173)
  Show the structure any time:  .\scripts\tree.ps1
"@ -ForegroundColor Cyan
