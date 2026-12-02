<#
.SYNOPSIS
    Switches the Dawai Azure App Service plan cleanly between:
      - free : F1 Free tier ($0/month; disables Always On automatically before downgrading)
      - prod : B1 Basic tier (1.75 GB RAM; re-enables Always On automatically after upgrading)

.EXAMPLE
    .\scripts\azure_plan_mode.ps1 -Mode free
    .\scripts\azure_plan_mode.ps1 -Mode prod
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("free", "prod")]
    [string]$Mode,

    [string]$ResourceGroup = "dawai-prod-rg",
    [string]$PlanName = "dawai-prod-plan",
    [string]$AppName = "dawai-api",
    [string]$AzPath = ""
)

$ErrorActionPreference = "Stop"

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

if ($Mode -eq "free") {
    Write-Host "[1/2] Disabling Always On on '$AppName' (required before F1 Free downgrade)..." -ForegroundColor Cyan
    & $AzPath webapp config set --resource-group $ResourceGroup --name $AppName --always-on false --output none
    if ($LASTEXITCODE -ne 0) { throw "Failed to disable Always On." }

    Write-Host "[2/2] Switching plan '$PlanName' to F1 (Free - 0 USD/month)..." -ForegroundColor Cyan
    & $AzPath appservice plan update --resource-group $ResourceGroup --name $PlanName --sku F1 --query "{name:name, sku:sku.name, tier:sku.tier}" -o json
    if ($LASTEXITCODE -ne 0) { throw "Failed to switch plan to F1." }

    Write-Host "Done! Plan '$PlanName' is now on F1 Free tier." -ForegroundColor Green
} else {
    Write-Host "[1/2] Switching plan '$PlanName' to B1 (Basic Production - 1.75 GB RAM)..." -ForegroundColor Cyan
    & $AzPath appservice plan update --resource-group $ResourceGroup --name $PlanName --sku B1 --query "{name:name, sku:sku.name, tier:sku.tier}" -o json
    if ($LASTEXITCODE -ne 0) { throw "Failed to switch plan to B1." }

    Write-Host "[2/2] Enabling Always On on '$AppName'..." -ForegroundColor Cyan
    & $AzPath webapp config set --resource-group $ResourceGroup --name $AppName --always-on true --output none
    if ($LASTEXITCODE -ne 0) { throw "Failed to enable Always On." }

    Write-Host "Done! Plan '$PlanName' is now on B1 Production tier with Always On enabled." -ForegroundColor Green
}
