# Downloads the official EDA lists into data\raw\eda\ (git-ignored). Run from the project root:
#   .\scripts\download-eda-lists.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "data\raw\eda"
New-Item -ItemType Directory -Path $out -Force | Out-Null

$lists = [ordered]@{
  "otc_list_2026-06.pdf"           = "https://edaegypt.gov.eg/media/3sahxlf0/%D9%82%D8%A7%D8%A6%D9%85%D8%A9-%D8%A7%D9%84%D8%A3%D8%AF%D9%88%D9%8A%D8%A9-%D8%BA%D9%8A%D8%B1-%D8%A7%D9%84%D9%88%D8%B5%D9%81%D9%8A%D8%A9-%D9%8A%D9%88%D9%86%D9%8A%D9%88-2026_.pdf"
  "do_not_crush_2026.pdf"          = "https://edaegypt.gov.eg/media/icmga1sg/egyptian-do-not-crush-medication-list_2026-up.pdf"
  "high_alert_2025-10.pdf"         = "https://edaegypt.gov.eg/media/cumpbd1o/high-alert-medication-list-final_oct-2025.pdf"
  "essential_medicines_2025.pdf"   = "https://edaegypt.gov.eg/media/5ttfvxcl/egy_eml_%D9%82%D8%A7%D9%8A-%D9%85%D8%A9-%D8%A7%D9%84%D8%A7%D8%AF%D9%88%D9%8A%D8%A9-%D8%A7%D9%84%D8%A7%D8%B3%D8%A7%D8%B3%D9%8A%D8%A9-%D8%A7%D9%84%D9%85%D8%AD%D8%AF%D8%AB%D8%A9.pdf"
  "crash_cart_2025.pdf"            = "https://edaegypt.gov.eg/media/kjzfjenn/final-crash-cart-and-emergency-medication-lis-guide-2025.pdf"
}

foreach ($name in $lists.Keys) {
  $dest = Join-Path $out $name
  try {
    Invoke-WebRequest -Uri $lists[$name] -OutFile $dest -UserAgent "Mozilla/5.0" -UseBasicParsing
    $f = Get-Item $dest
    "{0,-32} {1,10:N0} bytes  sha256 {2}" -f $name, $f.Length, (Get-FileHash $dest -Algorithm SHA256).Hash.Substring(0, 12)
  } catch {
    Write-Host "FAILED  $name : $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "        open the link in a browser and save it as $dest" -ForegroundColor Yellow
  }
}
Write-Host "`nSaved to $out" -ForegroundColor Cyan
