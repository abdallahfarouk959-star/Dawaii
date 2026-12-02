<#
.SYNOPSIS
    One-command Azure App Service plan switcher for Dawai API (Free F1 <-> B1 <-> B2 Demo Mode).

.DESCRIPTION
    Safely switches dawai-prod-plan between:
      - b2 / demo : B2 (2 vCPU, 3.5 GB RAM), Always On = On, 2 workers, Rate Limit 1000/min (100+ users on shared Wi-Fi)
      - b1        : B1 (1 vCPU, 1.75 GB RAM), Always On = On, 1 worker, Rate Limit 1000/min
      - free / f1 : Turns Always On = Off first, resets Rate Limit to 120/min + 1 worker, scales down to F1 Free
      - status    : Shows current plan SKU, Always On, worker/rate settings (no secrets), and live /health latency

.EXAMPLE
    .\scripts\azure\switch-plan.ps1 b2
    .\scripts\azure\switch-plan.ps1 b1
    .\scripts\azure\switch-plan.ps1 free
    .\scripts\azure\switch-plan.ps1 status
#>

[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet("b2", "demo", "b1", "free", "f1", "status")]
    [string]$Mode = "status",

    [string]$ResourceGroup = "dawai-prod-rg",
    [string]$PlanName = "dawai-prod-plan",
    [string]$AppName = "dawai-api"
)

$ErrorActionPreference = "Stop"
$BaseUrl = "https://$AppName.azurewebsites.net/api/v1"

function Assert-AzCli {
    if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
        throw "Azure CLI ('az') is not installed or not in PATH."
    }
    $acct = az account show --query "{name:name, state:state}" -o json 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $acct) {
        throw "Not logged in to Azure CLI. Run 'az login' first."
    }
}

function Show-Status {
    Write-Host "`n=== Dawai Azure Status ===" -ForegroundColor Cyan
    $plan = az appservice plan show --name $PlanName --resource-group $ResourceGroup --query "{sku:sku.name, tier:sku.tier, capacity:sku.capacity, region:location}" -o json | ConvertFrom-Json
    $cfg = az webapp config show --name $AppName --resource-group $ResourceGroup --query "{alwaysOn:alwaysOn, python:linuxFxVersion}" -o json | ConvertFrom-Json
    $settings = az webapp config appsettings list --name $AppName --resource-group $ResourceGroup `
        --query "[?name=='DAWAI_RATE_LIMIT_PER_MINUTE' || name=='DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE' || name=='WEB_CONCURRENCY'].{name:name, value:value}" -o json | ConvertFrom-Json

    Write-Host ("  Plan SKU     : {0} ({1}) x{2} [{3}]" -f $plan.sku, $plan.tier, $plan.capacity, $plan.region)
    Write-Host ("  Always On    : {0}" -f $cfg.alwaysOn)
    foreach ($s in $settings) {
        Write-Host ("  {0,-38}: {1}" -f $s.name, $s.value)
    }

    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $health = Invoke-RestMethod -Uri "$BaseUrl/health" -TimeoutSec 25
        $sw.Stop()
        Write-Host ("  Live /health : HTTP 200 ({0} ms) | status={1}, drugs={2}, version={3}" -f `
            $sw.ElapsedMilliseconds, $health.data.status, $health.data.drug_count, $health.data.data_version) -ForegroundColor Green
    } catch {
        $sw.Stop()
        Write-Host ("  Live /health : FAILED after {0} ms ({1})" -f $sw.ElapsedMilliseconds, $_.Exception.Message) -ForegroundColor Yellow
    }
}

function Wait-ForHealth {
    param([int]$MaxAttempts = 20, [int]$DelaySeconds = 8)
    Write-Host "`nWaiting for $BaseUrl/health to report status=ok..." -ForegroundColor Cyan
    for ($i = 1; $i -le $MaxAttempts; $i++) {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $resp = Invoke-RestMethod -Uri "$BaseUrl/health" -TimeoutSec 20
            $sw.Stop()
            if ($resp.success -and $resp.data.status -eq "ok") {
                Write-Host ("  [OK] Attempt {0}/{1}: HTTP 200 ({2} ms) | drugs={3}" -f `
                    $i, $MaxAttempts, $sw.ElapsedMilliseconds, $resp.data.drug_count) -ForegroundColor Green
                return
            }
        } catch {
            $sw.Stop()
            Write-Host ("  [..] Attempt {0}/{1}: waiting ({2} ms)..." -f $i, $MaxAttempts, $sw.ElapsedMilliseconds) -ForegroundColor DarkGray
        }
        Start-Sleep -Seconds $DelaySeconds
    }
    throw "Timed out waiting for $BaseUrl/health to recover."
}

function Invoke-WarmUp {
    Write-Host "`nWarming up search, alternatives, and nearby pharmacies cache..." -ForegroundColor Cyan
    $endpoints = @(
        "/drugs/search?q=panadol&limit=10",
        "/drugs/333532286844324/alternatives",
        "/categories",
        "/pharmacies/nearby?lat=30.0444&lon=31.2357&radius=3000"
    )
    foreach ($ep in $endpoints) {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $null = Invoke-RestMethod -Uri "$BaseUrl$ep" -TimeoutSec 25
            $sw.Stop()
            Write-Host ("  [WARM] {0,-52} ({1} ms)" -f $ep, $sw.ElapsedMilliseconds) -ForegroundColor Green
        } catch {
            $sw.Stop()
            Write-Host ("  [WARN] {0,-52} failed ({1} ms)" -f $ep, $sw.ElapsedMilliseconds) -ForegroundColor Yellow
        }
    }
}

Assert-AzCli

switch ($Mode) {
    "status" {
        Show-Status
        exit 0
    }
    { $_ -in "b2", "demo" } {
        Write-Host "`n>>> Switching to PRESENTATION MODE: B2 (2 vCPU, 3.5 GB RAM, Always On, 2 workers, 1000 req/min)..." -ForegroundColor Cyan
        az appservice plan update --name $PlanName --resource-group $ResourceGroup --sku B2 --output none
        az webapp config set --name $AppName --resource-group $ResourceGroup --always-on true --output none
        az webapp config appsettings set --name $AppName --resource-group $ResourceGroup --settings `
            DAWAI_RATE_LIMIT_PER_MINUTE=1000 `
            DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE=100 `
            WEB_CONCURRENCY=2 --output none
        Wait-ForHealth
        Invoke-WarmUp
        Show-Status
    }
    "b1" {
        Write-Host "`n>>> Switching to B1 (1 vCPU, 1.75 GB RAM, Always On, 1 worker, 1000 req/min)..." -ForegroundColor Cyan
        az appservice plan update --name $PlanName --resource-group $ResourceGroup --sku B1 --output none
        az webapp config set --name $AppName --resource-group $ResourceGroup --always-on true --output none
        az webapp config appsettings set --name $AppName --resource-group $ResourceGroup --settings `
            DAWAI_RATE_LIMIT_PER_MINUTE=1000 `
            DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE=100 `
            WEB_CONCURRENCY=1 --output none
        Wait-ForHealth
        Invoke-WarmUp
        Show-Status
    }
    { $_ -in "free", "f1" } {
        Write-Host "`n>>> Switching back to FREE TIER (F1): disabling Always On first, restoring defaults..." -ForegroundColor Cyan
        az webapp config set --name $AppName --resource-group $ResourceGroup --always-on false --output none
        az webapp config appsettings set --name $AppName --resource-group $ResourceGroup --settings `
            DAWAI_RATE_LIMIT_PER_MINUTE=120 `
            DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE=10 `
            WEB_CONCURRENCY=1 --output none
        az appservice plan update --name $PlanName --resource-group $ResourceGroup --sku F1 --output none
        Wait-ForHealth
        Show-Status
    }
}
