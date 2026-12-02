<#
.SYNOPSIS
    Packages the Dawai FastAPI backend + compressed read-only SQLite catalog into a
    Linux-safe ZIP archive and deploys it to Azure App Service via Azure CLI.

.EXAMPLE
    .\scripts\deploy_azure.ps1 -ResourceGroup "dawai-rg" -AppName "dawai-api"
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroup,

    [Parameter(Mandatory = $true)]
    [string]$AppName,

    [string]$AzPath = "",

    [switch]$PackageOnly
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ZipPath = Join-Path $env:TEMP "dawai-backend-deploy.zip"

Write-Host "[1/3] Building Linux-safe deployment ZIP at $ZipPath ..." -ForegroundColor Cyan

$PyScript = @'
import os
import sys
import zipfile
from pathlib import Path

repo_root = Path(sys.argv[1])
zip_path = Path(sys.argv[2])

backend_app = repo_root / "backend" / "app"
req_file = repo_root / "backend" / "requirements.txt"
startup_file = repo_root / "backend" / "startup.sh"
db_gz = repo_root / "data" / "processed" / "dawai.db.gz"

for required in (backend_app, req_file, startup_file, db_gz):
    if not required.exists():
        raise FileNotFoundError(f"Missing required deployment artifact: {required}")

if zip_path.exists():
    zip_path.unlink()

def write_file(zf: zipfile.ZipFile, src: Path, arcname: str, *, force_lf: bool = False, executable: bool = False):
    data = src.read_bytes()
    if force_lf:
        data = data.replace(b"\r\n", b"\n")
    info = zipfile.ZipInfo(arcname)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3  # Unix
    info.external_attr = ((0o100755 if executable else 0o100644) << 16)
    zf.writestr(info, data)

with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for path in sorted(backend_app.rglob("*")):
        if path.is_dir():
            continue
        if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
            continue
        rel = path.relative_to(repo_root / "backend").as_posix()
        write_file(zf, path, rel)

    write_file(zf, req_file, "requirements.txt", force_lf=True)
    write_file(zf, startup_file, "startup.sh", force_lf=True, executable=True)
    write_file(zf, db_gz, "data/processed/dawai.db.gz")

size_mb = zip_path.stat().st_size / (1024 * 1024)
print(f"Created {zip_path} ({size_mb:.2f} MB)")
'@

$PyScript | python - $RepoRoot $ZipPath
if ($LASTEXITCODE -ne 0) {
    throw "Failed to package deployment ZIP."
}

if ($PackageOnly) {
    Write-Host "Package created successfully (skipping deploy due to -PackageOnly): $ZipPath" -ForegroundColor Green
    exit 0
}

if (-not $AzPath) {
    $azCmd = Get-Command az -ErrorAction SilentlyContinue
    if ($azCmd) {
        $AzPath = $azCmd.Source
    } elseif (Test-Path "$env:LOCALAPPDATA\AzureCLI\bin\az.cmd") {
        $AzPath = "$env:LOCALAPPDATA\AzureCLI\bin\az.cmd"
    } elseif (Test-Path "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd") {
        $AzPath = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
    } elseif (Test-Path "C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd") {
        $AzPath = "C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"
    } else {
        throw "Azure CLI (az) was not found. Install Azure CLI or pass -AzPath."
    }
}

Write-Host "[2/3] Deploying to Azure App Service '$AppName' in resource group '$ResourceGroup' ..." -ForegroundColor Cyan
& $AzPath webapp deploy `
    --resource-group $ResourceGroup `
    --name $AppName `
    --src-path $ZipPath `
    --type zip `
    --async false

if ($LASTEXITCODE -ne 0) {
    throw "Azure Web App deployment failed."
}

Write-Host "[3/3] Verifying live health endpoint ..." -ForegroundColor Cyan
$HealthUrl = "https://$AppName.azurewebsites.net/api/v1/health"
$Ready = $false
for ($i = 1; $i -le 12; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec 15
        if ($resp.success -eq $true -and $resp.data.status -eq "ok") {
            Write-Host "LIVE OK -> $HealthUrl" -ForegroundColor Green
            $resp | ConvertTo-Json -Depth 5
            $Ready = $true
            break
        }
    } catch {
        Write-Host "Attempt $i/12: waiting for app warm-up..." -ForegroundColor Yellow
    }
    Start-Sleep -Seconds 10
}

if (-not $Ready) {
    Write-Warning "Health check did not return status=ok yet. Check logs with: az webapp log tail -g $ResourceGroup -n $AppName"
    exit 1
}
