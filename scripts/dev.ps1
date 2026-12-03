param([ValidateSet("setup","load","index","test","run")][string]$Task = "setup")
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
  "index" {
    Push-Location $backend
    & $py -m scripts.build_index --cards ../data/knowledge_cards --out rag.db --embedder hash
    Pop-Location
  }
  "test" { Push-Location $backend; & $py -m pytest; Pop-Location }
  "run"  { Push-Location $backend; & $py -m uvicorn app.main:app --reload; Pop-Location }
}
