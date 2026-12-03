<#
  Dawai: add the EDA lists extractor + data drafts tooling (patch, applies on top of add-rag.ps1)
  ---------------------------------
  Adds / updates 11 new and 5 changed files on top of the project you already created.
  Files that change are backed up first as <file>.bak-<timestamp>. Identical files are left alone.

  HOW TO RUN, from the folder that CONTAINS the dawai folder:
      Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
      .\add-eda-lists.ps1
#>

$Root  = "Dawaii"
$Force = $false
$MODE_PATCH = $true

$ErrorActionPreference = "Stop"
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$Base = Join-Path (Get-Location).Path $Root
$script:Created = 0
$script:Updated = 0
$script:Same = 0
$script:Skipped = 0
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"

function Get-Sha([byte[]]$Bytes) {
  $sha = [System.Security.Cryptography.SHA256]::Create()
  return [System.BitConverter]::ToString($sha.ComputeHash($Bytes))
}

function Save-Bytes {
  param([string]$RelPath, [byte[]]$Bytes)
  $full = Join-Path $Base $RelPath.Replace('/', [string][System.IO.Path]::DirectorySeparatorChar)
  $dir = Split-Path -Parent $full
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  if (Test-Path $full) {
    $existing = [System.IO.File]::ReadAllBytes($full)
    if ((Get-Sha $existing) -eq (Get-Sha $Bytes)) { $script:Same++; return }
    if ($MODE_PATCH -or $Force) {
      if ($MODE_PATCH) {
        Copy-Item $full "$full.bak-$Stamp"
        Write-Host "  updated (backup kept: $RelPath.bak-$Stamp)" -ForegroundColor Yellow
      }
      [System.IO.File]::WriteAllBytes($full, $Bytes)
      $script:Updated++
      return
    }
    Write-Host "  skip (exists)  $RelPath" -ForegroundColor Yellow
    $script:Skipped++
    return
  }
  [System.IO.File]::WriteAllBytes($full, $Bytes)
  $script:Created++
}

# Pure-ASCII text files
function Write-ProjectFile {
  param([string]$RelPath, [string]$Content)
  $text = $Content -replace "`r`n", "`n"
  if ($text.Length -gt 0) { $text += "`n" }
  Save-Bytes $RelPath ($Utf8NoBom.GetBytes($text))
}

# Files that contain Arabic are embedded as base64, so this script stays pure ASCII and can be
# saved/read in any encoding (Windows PowerShell 5.1 included) without corrupting the text.
function Write-ProjectFileB64 {
  param([string]$RelPath, [string]$B64)
  Save-Bytes $RelPath ([System.Convert]::FromBase64String(($B64 -replace '\s', '')))
}

if (-not (Test-Path (Join-Path (Get-Location).Path $Root))) {
  Write-Host "Folder '$Root' not found here. Run this from the folder that contains it." -ForegroundColor Red
  exit 1
}
Write-Host ""
Write-Host "Patching: $Base" -ForegroundColor Cyan

# --- backend/requirements-data.txt
$c = @'
# Only needed to extract the EDA PDF lists (scripts/extract_eda_lists.py)
-r requirements.txt
pdfplumber>=0.11
'@
Write-ProjectFile 'backend/requirements-data.txt' $c

# --- backend/scripts/eda/__init__.py
Write-ProjectFile 'backend/scripts/eda/__init__.py' ''

# --- backend/scripts/eda/age.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiUGFyc2UgdGhlIGFwcHJvdmVkIGFnZSAvIHdlaWdodCAvIGR1cmF0aW9uIGxpbWl0cyBvdXQgb2YgYW4gT1RDICJBcHByb3Zl
ZCBJbmRpY2F0aW9uIiB0ZXh0LgoKQ29uc2VydmF0aXZlIGJ5IGRlc2lnbjogYW55dGhpbmcgbm90IGNsZWFybHkgcGFyc2VkIHN0
YXlzIE5vbmUgYW5kIHRoZSByb3cgaXMgZmxhZ2dlZCBmb3IgcmV2aWV3LgpBZ2VzIGFyZSByZXR1cm5lZCBpbiB5ZWFycyAobW9u
dGhzIC8gMTIpLiIiIgoKaW1wb3J0IHJlCmZyb20gZGF0YWNsYXNzZXMgaW1wb3J0IGRhdGFjbGFzcywgZmllbGQKCl9BUkFCSUMg
PSByZS5jb21waWxlKHIiW1x1MDYwMC1cdTA2RkZdIikKX05VTSA9IHIiKFxkKyg/OlwuXGQrKT8pIgpfVU5JVCA9IHIiKHllYXJz
P3x5cnM/fG1vbnRocz98d2Vla3M/KSIKCgpAZGF0YWNsYXNzCmNsYXNzIEFnZUluZm86CiAgICBhZHVsdF9vazogYm9vbCB8IE5v
bmUgPSBOb25lCiAgICBwZWRpYXRyaWNfb25seTogYm9vbCB8IE5vbmUgPSBOb25lCiAgICBtaW5fYWdlX3llYXJzOiBmbG9hdCB8
IE5vbmUgPSBOb25lCiAgICBtYXhfYWdlX3llYXJzOiBmbG9hdCB8IE5vbmUgPSBOb25lCiAgICB3ZWlnaHRfbWluX2tnOiBmbG9h
dCB8IE5vbmUgPSBOb25lCiAgICBtYXhfZHVyYXRpb25fZGF5czogaW50IHwgTm9uZSA9IE5vbmUKICAgIHNleF9yZXN0cmljdGlv
bjogc3RyIHwgTm9uZSA9IE5vbmUKICAgIGFzX2luX2xlYWZsZXQ6IGJvb2wgPSBGYWxzZQogICAgYXJhYmljOiBib29sID0gRmFs
c2UKICAgIGZsYWdzOiBsaXN0W3N0cl0gPSBmaWVsZChkZWZhdWx0X2ZhY3Rvcnk9bGlzdCkKCgpkZWYgX3llYXJzKHZhbHVlOiBz
dHIsIHVuaXQ6IHN0cikgLT4gZmxvYXQ6CiAgICB2ID0gZmxvYXQodmFsdWUpCiAgICB1ID0gdW5pdC5sb3dlcigpCiAgICBpZiB1
LnN0YXJ0c3dpdGgoIm1vbnRoIik6CiAgICAgICAgcmV0dXJuIHJvdW5kKHYgLyAxMiwgMykKICAgIGlmIHUuc3RhcnRzd2l0aCgi
d2VlayIpOgogICAgICAgIHJldHVybiByb3VuZCh2IC8gNTIsIDMpCiAgICByZXR1cm4gdgoKCmRlZiBwYXJzZV9hZ2UodGV4dDog
c3RyKSAtPiBBZ2VJbmZvOgogICAgdCA9ICIgIi5qb2luKHRleHQuc3BsaXQoKSkKICAgIGluZm8gPSBBZ2VJbmZvKGFyYWJpYz1i
b29sKF9BUkFCSUMuc2VhcmNoKHQpKSkKICAgIGVuZ2xpc2ggPSBfQVJBQklDLnN1YigiICIsIHQpICAjIGtlZXAgb25seSB0aGUg
RW5nbGlzaCBwYXJ0IGZvciBwYXJzaW5nCiAgICBsb3cgPSBlbmdsaXNoLmxvd2VyKCkKICAgIGluZm8uYXNfaW5fbGVhZmxldCA9
ICJpbnNlcnQgbGVhZmxldCIgaW4gbG93CgogICAgbWVudGlvbnNfYWR1bHQgPSBib29sKHJlLnNlYXJjaChyIlxiYWR1bHRzP1xi
fFxibWVuXGJ8XGJ3b21lblxifFxiZmVtYWxlIGFkdWx0c1xifHBhdGllbnRzPyBb4omlPl18XGJwYXRpZW50cz8gKGFnZWQgKT9c
ZCIsIGxvdykpCiAgICBtZW50aW9uc19jaGlsZCA9IGJvb2wocmUuc2VhcmNoKHIiXGJjaGlsZHxcYnBlZGlhdHJpY3xcYmluZmFu
dHM/XGJ8XGJhZG9sZXNjZW50cz9cYiIsIGxvdykpCgogICAgIyAiYWR1bHRzID49IDE4IiwgIjE4IHllYXJzIGFuZCBvdmVyL2Fi
b3ZlL29sZGVyIiwgImFnZWQgMTggeWVhcnMgb3Igb2xkZXIiLCAiPj0gMTIgeWVhcnMiCiAgICBjYW5kczogbGlzdFtmbG9hdF0g
PSBbXQogICAgZm9yIG0gaW4gcmUuZmluZGl0ZXIocmYiW+KJpT5dPT9ccyp7X05VTX1ccyp7X1VOSVR9PyIsIGxvdyk6CiAgICAg
ICAgY2FuZHMuYXBwZW5kKF95ZWFycyhtLmdyb3VwKDEpLCBtLmdyb3VwKDIpIG9yICJ5ZWFycyIpKQogICAgZm9yIG0gaW4gcmUu
ZmluZGl0ZXIocmYie19OVU19XHMqe19VTklUfVxzKig/Om9mIGFnZVxzKik/KD86YW5kfG9yKT9ccyooPzpvdmVyfGFib3ZlfG9s
ZGVyfGFuZCBvbGRlcikiLCBsb3cpOgogICAgICAgIGNhbmRzLmFwcGVuZChfeWVhcnMobS5ncm91cCgxKSwgbS5ncm91cCgyKSkp
CiAgICBmb3IgbSBpbiByZS5maW5kaXRlcihyZiIoPzpvdmVyfGFib3ZlfGZyb218b2xkZXIgdGhhbnxtb3JlIHRoYW4pXHMqKD86
dGhlIGFnZSBvZlxzKik/e19OVU19XHMqe19VTklUfSIsIGxvdyk6CiAgICAgICAgY2FuZHMuYXBwZW5kKF95ZWFycyhtLmdyb3Vw
KDEpLCBtLmdyb3VwKDIpKSkKICAgIGZvciBtIGluIHJlLmZpbmRpdGVyKHJmIig/OmFnZWR8YWdlIG9mfGFnZXMpXHMqKD86YmV0
d2VlblxzKik/e19OVU19XHMqKD86LXx0b3xhbmQpXHMqe19OVU19XHMqe19VTklUfT8iLCBsb3cpOgogICAgICAgIGNhbmRzLmFw
cGVuZChfeWVhcnMobS5ncm91cCgxKSwgbS5ncm91cCgzKSBvciAieWVhcnMiKSkKICAgICAgICBpbmZvLm1heF9hZ2VfeWVhcnMg
PSBfeWVhcnMobS5ncm91cCgyKSwgbS5ncm91cCgzKSBvciAieWVhcnMiKQogICAgZm9yIG0gaW4gcmUuZmluZGl0ZXIocmYiKD86
YWdlZHxhZ2UpXHMqe19OVU19XHMqe19VTklUfSIsIGxvdyk6CiAgICAgICAgY2FuZHMuYXBwZW5kKF95ZWFycyhtLmdyb3VwKDEp
LCBtLmdyb3VwKDIpKSkKICAgIGZvciBtIGluIHJlLmZpbmRpdGVyKHJmIig/OmJldHdlZW4pXHMqe19OVU19XHMqe19VTklUfVxz
KmFuZFxzKntfTlVNfVxzKntfVU5JVH0iLCBsb3cpOgogICAgICAgIGNhbmRzLmFwcGVuZChfeWVhcnMobS5ncm91cCgxKSwgbS5n
cm91cCgyKSkpCiAgICAgICAgaW5mby5tYXhfYWdlX3llYXJzID0gX3llYXJzKG0uZ3JvdXAoMyksIG0uZ3JvdXAoNCkpCiAgICBm
b3IgbSBpbiByZS5maW5kaXRlcihyZiJ7X05VTX1ccyooPzotfOKAkylccyp7X05VTX1ccyp5ZWFycyIsIGxvdyk6ICAjICIxOCAt
IDY1IHllYXJzIgogICAgICAgIGNhbmRzLmFwcGVuZChmbG9hdChtLmdyb3VwKDEpKSkKICAgICAgICBpbmZvLm1heF9hZ2VfeWVh
cnMgPSBmbG9hdChtLmdyb3VwKDIpKQogICAgZm9yIG0gaW4gcmUuZmluZGl0ZXIocmYiKD86bm90IGZvciB1bmRlcnx1bmRlcilc
cyp7X05VTX1ccyp5ZWFycyIsIGxvdyk6CiAgICAgICAgY2FuZHMuYXBwZW5kKGZsb2F0KG0uZ3JvdXAoMSkpKQogICAgZm9yIG0g
aW4gcmUuZmluZGl0ZXIocmYie19OVU19XHMqe19VTklUfSg/OlxzKm9mIGFnZSk/XHMqKD86dG98LXzigJMpXHMqe19OVU19XHMq
e19VTklUfSIsIGxvdyk6CiAgICAgICAgY2FuZHMuYXBwZW5kKF95ZWFycyhtLmdyb3VwKDEpLCBtLmdyb3VwKDIpKSkKICAgICAg
ICBpbmZvLm1heF9hZ2VfeWVhcnMgPSBfeWVhcnMobS5ncm91cCgzKSwgbS5ncm91cCg0KSkKICAgIGZvciBtIGluIHJlLmZpbmRp
dGVyKHJmImFwcHJveGltYXRlbHlccyp7X05VTX1ccyooPzp0b3wtfOKAkylccyp7X05VTX1ccyp7X1VOSVR9IiwgbG93KToKICAg
ICAgICBjYW5kcy5hcHBlbmQoZmxvYXQobS5ncm91cCgxKSkpCiAgICAgICAgaW5mby5tYXhfYWdlX3llYXJzID0gX3llYXJzKG0u
Z3JvdXAoMiksIG0uZ3JvdXAoMykpCiAgICBpZiBjYW5kczoKICAgICAgICBpbmZvLm1pbl9hZ2VfeWVhcnMgPSBtaW4oY2FuZHMp
CgogICAgbSA9IHJlLnNlYXJjaChyZiIoPzp3ZWlnaFx3Knxib2R5IHdlaWdodClbXi5dKj8oPzptb3JlIHRoYW58b3Zlcnxb4oml
Pl09Pylccyp7X05VTX1ccyprZyIsIGxvdykgb3IgXAogICAgICAgIHJlLnNlYXJjaChyZiJb4omlPl09P1xzKntfTlVNfVxzKmtn
IiwgbG93KQogICAgaWYgbToKICAgICAgICBpbmZvLndlaWdodF9taW5fa2cgPSBmbG9hdChtLmdyb3VwKDEpKQogICAgaWYgaW5m
by53ZWlnaHRfbWluX2tnIGlzIE5vbmU6CiAgICAgICAgbSA9IHJlLnNlYXJjaChyZiIoPzpiZXR3ZWVuXHMqKT97X05VTX1ccypr
Z1xzKig/OmFuZHwtfOKAk3x0bylccyp7X05VTX1ccyprZyIsIGxvdykKICAgICAgICBpZiBtOgogICAgICAgICAgICBpbmZvLndl
aWdodF9taW5fa2cgPSBmbG9hdChtLmdyb3VwKDEpKQogICAgbSA9IHJlLnNlYXJjaChyZiIoPzpleGNlZWR8bW9yZSB0aGFufGxv
bmdlciB0aGFuKVx3KlxzKntfTlVNfVxzKmRheXMiLCBsb3cpIG9yIFwKICAgICAgICByZS5zZWFyY2gocmYiKD86bm90fG4udClc
cyooPzpleGNlZWRcdyp8bW9yZSB0aGFuKVxzKntfTlVNfVxzKmRheXMiLCBsb3cpCiAgICBpZiBtOgogICAgICAgIGluZm8ubWF4
X2R1cmF0aW9uX2RheXMgPSBpbnQoZmxvYXQobS5ncm91cCgxKSkpCgogICAgaWYgcmUuc2VhcmNoKHIiXGJtZW4gYWdlZFxifFxi
aW4gbWVuXGJ8XGJtZW5cYiIsIGxvdykgYW5kIG5vdCByZS5zZWFyY2gociJcYndvbWVuXGIiLCBsb3cpOgogICAgICAgIGluZm8u
c2V4X3Jlc3RyaWN0aW9uID0gIk1BTEVfT05MWSIKICAgIGVsaWYgcmUuc2VhcmNoKHIiXGJmZW1hbGUgYWR1bHRzXGJ8XGJ3b21l
blxiIiwgbG93KSBhbmQgbm90IHJlLnNlYXJjaChyIlxibWVuXGIiLCBsb3cucmVwbGFjZSgid29tZW4iLCAiIikpOgogICAgICAg
IGluZm8uc2V4X3Jlc3RyaWN0aW9uID0gIkZFTUFMRV9PTkxZIgoKICAgIGlmIG1lbnRpb25zX2FkdWx0OgogICAgICAgIGluZm8u
YWR1bHRfb2sgPSBUcnVlCiAgICBlbGlmIG1lbnRpb25zX2NoaWxkIGFuZCBub3QgbWVudGlvbnNfYWR1bHQ6CiAgICAgICAgaW5m
by5hZHVsdF9vayA9IEZhbHNlCiAgICBpbmZvLnBlZGlhdHJpY19vbmx5ID0gKGluZm8uYWR1bHRfb2sgaXMgRmFsc2UpIGlmIGlu
Zm8uYWR1bHRfb2sgaXMgbm90IE5vbmUgZWxzZSBOb25lCgogICAgaWYgaW5mby5hcmFiaWMgYW5kIG5vdCByZS5zZWFyY2gociJb
YS16XSIsIGxvdyk6CiAgICAgICAgIyBwZGZwbHVtYmVyIHJldHVybnMgQXJhYmljIGluIHZpc3VhbCAocmV2ZXJzZWQpIG9yZGVy
OiBhZHVsdHMgPSAiXHUwNjQ2XHUwNjRhXHUwNjNhXHUwNjQ0XHUwNjI3XHUwNjI4XHUwNjQ0XHUwNjI3IiwgY2hpbGRyZW4gPSAi
XHUwNjQ0XHUwNjI3XHUwNjQxXHUwNjM3XHUwNjQ0XHUwNjIzXHUwNjI3IgogICAgICAgIGFyID0gdAogICAgICAgIGlmICJcdTA2
NDZcdTA2NGFcdTA2M2FcdTA2NDRcdTA2MjdcdTA2MjhcdTA2NDRcdTA2MjciIGluIGFyOgogICAgICAgICAgICBpbmZvLmFkdWx0
X29rID0gVHJ1ZQogICAgICAgIGVsaWYgIlx1MDY0NFx1MDYyN1x1MDY0MVx1MDYzN1x1MDY0NFx1MDYyM1x1MDYyNyIgaW4gYXI6
CiAgICAgICAgICAgIGluZm8uYWR1bHRfb2sgPSBGYWxzZQogICAgICAgIG51bXMgPSByZS5maW5kYWxsKHIiXGQrIiwgYXIpCiAg
ICAgICAgaWYgbnVtcyBhbmQgaW5mby5hZHVsdF9vazoKICAgICAgICAgICAgaW5mby5taW5fYWdlX3llYXJzID0gZmxvYXQobnVt
c1swXSkKICAgICAgICBpbmZvLnBlZGlhdHJpY19vbmx5ID0gKGluZm8uYWR1bHRfb2sgaXMgRmFsc2UpIGlmIGluZm8uYWR1bHRf
b2sgaXMgbm90IE5vbmUgZWxzZSBOb25lCiAgICBpZiBub3QgZW5nbGlzaC5zdHJpcCgpIG9yIG5vdCByZS5zZWFyY2gociJbYS16
XSIsIGxvdyk6CiAgICAgICAgaW5mby5mbGFncy5hcHBlbmQoIkFSQUJJQ19PTkxZX0lORElDQVRJT04iKQogICAgZWxpZiBpbmZv
LmFyYWJpYzoKICAgICAgICBpbmZvLmZsYWdzLmFwcGVuZCgiQVJBQklDX01JWEVEX0lORElDQVRJT04iKQogICAgaWYgaW5mby5h
ZHVsdF9vayBpcyBOb25lOgogICAgICAgIGluZm8uZmxhZ3MuYXBwZW5kKCJBR0VfR1JPVVBfVU5DTEVBUiIpCiAgICBpZiBpbmZv
LmFkdWx0X29rIGFuZCBpbmZvLm1pbl9hZ2VfeWVhcnMgaXMgTm9uZToKICAgICAgICBpbmZvLmZsYWdzLmFwcGVuZCgiQURVTFRf
Tk9fQUdFX1NUQVRFRCIpCiAgICBpZiByZS5zZWFyY2gociJhZHVsdHM/LD8gKD86YW5kICk/KD86YWRvbGVzY2VudHM/LD8gKT8o
PzpjaGlsZHJlbiApPyg/OmFuZCApP2luZmFudHMiLCBsb3cpIGFuZCBpbmZvLm1pbl9hZ2VfeWVhcnMgaXMgTm9uZToKICAgICAg
ICBpbmZvLmZsYWdzLmFwcGVuZCgiSU5GQU5UU19OT19BR0VfU1RBVEVEIikKICAgIHJhbmdlcyA9IHNldChyZS5maW5kYWxsKHJm
ImFnZWRccyp7X05VTX1ccyooPzotfOKAk3x0bylccyp7X05VTX0iLCBsb3cpKQogICAgaWYgbGVuKHJhbmdlcykgPiAxOgogICAg
ICAgIGluZm8uZmxhZ3MuYXBwZW5kKCJNVUxUSVBMRV9BR0VfUkFOR0VTIikKICAgIGlmIGluZm8uc2V4X3Jlc3RyaWN0aW9uOgog
ICAgICAgIGluZm8uZmxhZ3MuYXBwZW5kKCJTRVhfUkVTVFJJQ1RFRCIpCiAgICByZXR1cm4gaW5mbwo=
'@
Write-ProjectFileB64 'backend/scripts/eda/age.py' $b

# --- backend/scripts/eda/dnc.py
$c = @'
"""Parse the Egyptian Do Not Crush Medication List 2026 (EDREX: NDL.CAP.care.005).

Output rows are DRAFTS (PRELIMINARY). Each row: ingredient, dosage form text, EDA category and the
EDA comment. Mapping to patient-facing flag text happens in the flag builder, by category."""

import re

import pdfplumber

SOURCE = "EDA Egyptian Do Not Crush Medication List 2026 (EDREX: NDL.CAP.care.005, issued 15 April 2026)"

SECTIONS = [
    "Irritants",
    "Modified-Release Oral Solid Dosage Forms",
    "Enteric Coated Tablets",
    "Dissolvable Dosage Forms and Medications whose Effectiveness is Affected by Crushing",
    "Drugs Considered to Be Hazardous",
    "Medications with Very Precise Dosing Requirements",
    "Tablets that are Coated for Taste-Modification and Capsules",
    "Capsules with Liquid Content",
    "Medications Manufactured with Special Technologies",
]
CATEGORY = {
    SECTIONS[0]: "IRRITANT", SECTIONS[1]: "MODIFIED_RELEASE", SECTIONS[2]: "ENTERIC_COATED",
    SECTIONS[3]: "DISSOLVABLE_OR_AFFECTED", SECTIONS[4]: "HAZARDOUS", SECTIONS[5]: "PRECISE_DOSING",
    SECTIONS[6]: "TASTE_COATING", SECTIONS[7]: "LIQUID_FILLED", SECTIONS[8]: "SPECIAL_TECHNOLOGY",
}


def _clean(s: str | None) -> str:
    return " ".join((s or "").replace("\n", " ").split())


def _section_of(text: str) -> str | None:
    t = re.sub(r"\s+", " ", text.lower())
    for sec in SECTIONS:
        if re.sub(r"\s+", " ", sec.lower()) in t:
            return sec
    return None


def parse(pdf_path: str) -> list[dict]:
    rows: list[dict] = []
    section = None
    with pdfplumber.open(pdf_path) as pdf:
        for pno, page in enumerate(pdf.pages, 1):
            if pno < 10 or pno > 19:  # the list itself (pages 9-18 of the document)
                continue
            for table in page.extract_tables():
                for raw in table:
                    cells = [_clean(c) for c in raw]
                    non_empty = [c for c in cells if c]
                    if not non_empty:
                        continue
                    sec = _section_of(" ".join(non_empty)) if len(non_empty) == 1 else None
                    if sec:
                        section = sec
                        continue
                    if cells[0].lower().startswith("active ingredient"):
                        continue
                    if len(cells) < 3 or not cells[0]:
                        continue
                    rows.append({
                        "ingredient_raw": cells[0], "dosage_form_raw": cells[1], "comment": cells[2],
                        "section": section or "", "category": CATEGORY.get(section or "", ""), "page": pno,
                    })
    return rows
'@
Write-ProjectFile 'backend/scripts/eda/dnc.py' $c

# --- backend/scripts/eda/dnc_match.py
$c = @'
"""Find which products could carry a Do Not Crush flag, by EDA category.

Conservative: ingredient set must match and the product text must show the form feature the
category is about (modified-release marker, enteric coating, dissolvable form, soft gel...).
Categories that are about the substance (irritant, hazardous, precise dosing, special technology)
need only the ingredient and a solid oral form. All output is a DRAFT for pharmacist review."""

import re

from .match_db import nospace

MR = re.compile(r"\b(xr|sr|mr|cr|er|xl|la|retard|depot|prolonged|extended|sustained|modified|controlled)\b", re.I)
ENTERIC = re.compile(r"enteric|\be\.?c\.?\b|gastro[- ]?resist|delayed|\bdr\b", re.I)
DISSOLVE = re.compile(r"sublingual|\bsl\b|orodispers|oro-dispers|dispersible|\bodt\b|effervescent|eff\b|fizz|melt|"
                      r"disintegrat|buccal|\bfilm\b|strip|instant", re.I)
SOFT = re.compile(r"soft\s*gel|softgel|soft capsule|\bsoft\b", re.I)
SOLID = {"TABLET", "CAPSULE"}


def dnc_ingredients(raw: str) -> tuple[list[str], bool]:
    """-> (ingredient names, any_combination). 'alone or in combination' means any product that
    contains the ingredient."""
    any_combo = bool(re.search(r"alone or in com|in combination|combinations?$", raw, re.I))
    t = re.sub(r"\balone or in combination\b|\bin combinations?\b|\bcombinations?\b", " ", raw, flags=re.I)
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"\b\d+\s*mg\b|hcl", " ", t, flags=re.I)
    names = [nospace(x) for x in re.split(r"\s*/\s*|;", t) if nospace(x)]
    return names, any_combo


def product_text(d: dict) -> str:
    return f"{d.get('name_en', '')} {d.get('site_dosage_form', '')}"


def category_ok(cat: str, d: dict) -> tuple[bool, str]:
    txt = product_text(d)
    form = d.get("dosage_form", "")
    if cat == "MODIFIED_RELEASE":
        if d.get("release_type") == "EXTENDED" and d.get("release_assumed") != "True":
            return True, "release_type=EXTENDED"
        m = MR.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    if cat == "ENTERIC_COATED":
        m = ENTERIC.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    if cat == "DISSOLVABLE_OR_AFFECTED":
        m = DISSOLVE.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    if cat == "LIQUID_FILLED":
        m = SOFT.search(txt)
        return bool(m), f"name/form marker '{m.group(0)}'" if m else ""
    return form in SOLID, f"dosage_form={form}"


def candidates(dnc_rows: list[dict], db_rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for r in dnc_rows:
        names, any_combo = dnc_ingredients(r["ingredient_raw"])
        if not names:
            continue
        for d in db_rows:
            key = d.get("active_ingredient_key", "")
            toks = [nospace(t) for t in key.split("+") if t]
            if not toks:
                continue
            if any_combo:
                ok = all(any(t.startswith(n) or n.startswith(t) for t in toks) for n in names)
            else:
                ok = len(toks) == len(names) and all(any(t.startswith(n) or n.startswith(t) for t in toks) for n in names)
            if not ok:
                continue
            ok2, basis = category_ok(r["category"], d)
            if ok2:
                out.append({"dnc_ingredient": r["ingredient_raw"], "category": r["category"],
                            "product_id": d["product_id"], "db_name": d["name_en"], "db_key": key,
                            "db_form": d.get("dosage_form", ""), "basis": basis, "in_core": d["_in_core"],
                            "verification_status": "PRELIMINARY"})
    return out
'@
Write-ProjectFile 'backend/scripts/eda/dnc_match.py' $c

# --- backend/scripts/eda/high_alert.py
$c = @'
"""National Egyptian High Alert Medication List 2025: community/ambulatory section.

The PDF table does not parse reliably with table extraction, and the community list is short, so the
named drugs and classes below were transcribed ONCE from the PDF and are VERIFIED AGAINST THE PDF
TEXT by verify(): every name must occur on the community pages, and the forms/strengths text is
read from the PDF line, not from this file. Class-only headings stay class rows: expanding a class
(e.g. sulfonylureas, insulins) into ingredients is a pharmacist decision."""

import re

import pdfplumber

SOURCE = "EDA National Egyptian High Alert Medication List 2025 (community/ambulatory section)"
COMMUNITY_PAGES = (10, 11, 12)

NAMED = {  # drug -> class heading in the list
    "Warfarin": "Antithrombotic agents - anticoagulants",
    "Unfractionated Heparin": "Antithrombotic agents - anticoagulants",
    "Enoxaparin": "Antithrombotic agents - low molecular weight heparin",
    "Nadroparin": "Antithrombotic agents - low molecular weight heparin",
    "Tinzaparin": "Antithrombotic agents - low molecular weight heparin",
    "Dabigatran": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Rivaroxaban": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Apixaban": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Edoxaban": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Fondaparinux": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Argatroban": "Antithrombotic agents - direct thrombin inhibitors",
    "Bivalirudin": "Antithrombotic agents - direct thrombin inhibitors",
    "Recombinant Hirudin": "Antithrombotic agents - direct thrombin inhibitors",
    "Azathioprine": "Immunosuppressant agents, oral and parenteral",
    "Cyclosporine": "Immunosuppressant agents, oral and parenteral",
    "Tacrolimus": "Immunosuppressant agents, oral and parenteral",
    "Mycophenolate mofetil": "Immunosuppressant agents, oral and parenteral",
    "Sirolimus": "Immunosuppressant agents, oral and parenteral",
    "Everolimus": "Immunosuppressant agents, oral and parenteral",
    "Tramadol": "Opioids, all routes of administration",
    "Morphine sulfate": "Opioids, all routes of administration",
    "Pethidine": "Opioids, all routes of administration",
    "Fentanyl": "Opioids, all routes of administration",
    "Nalbuphine": "Opioids, all routes of administration",
    "Oxycodone": "Opioids, all routes of administration",
    "Ketamine": "Moderate and minimal sedation agents, oral, for children",
    "Carbamazepine": "Specific medications",
    "Epinephrine": "Specific medications",
    "Lamotrigine": "Specific medications",
    "Phenytoin": "Specific medications",
    "Valproic acid": "Specific medications",
}
CLASSES = [  # class-only headings (no single named drug): need pharmacist expansion
    "Chemotherapeutic agents, excluding hormonal therapy",
    "Oral and parenteral chemotherapy (e.g., capecitabine, cyclophosphamide)",
    "Oral targeted therapy and immunotherapy (e.g., palbociclib, imatinib, bosutinib)",
    "Insulins, all formulations and strengths",
    "Medications contraindicated during pregnancy (e.g., bosentan, isotretinoin)",
    "Pediatric liquid medications that require measurement",
    "Antidiabetic medications: oral sulfonylurea alone or in combination",
    "Antidiabetic medications: oral SGLT2 inhibitors alone or in combination",
    "Antidiabetic medications: GLP-1 medications",
]


def read_community_text(pdf_path: str) -> list[str]:
    lines: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for pno in COMMUNITY_PAGES:
            lines += (pdf.pages[pno - 1].extract_text() or "").splitlines()
    return [" ".join(ln.split()) for ln in lines]


def build(pdf_path: str) -> tuple[list[dict], list[str]]:
    """Returns (rows, problems). A problem = a name or class that the PDF does not contain."""
    lines = read_community_text(pdf_path)
    blob = "\n".join(lines).lower()
    rows: list[dict] = []
    problems: list[str] = []
    for drug, klass in NAMED.items():
        idx = next((i for i, ln in enumerate(lines) if ln.lower().startswith(drug.lower())), None)
        if idx is None:
            problems.append(f"NAME_NOT_FOUND: {drug}")
            continue
        forms = lines[idx][len(drug):].strip()
        rows.append({"row_type": "DRUG", "ingredient_key": re.sub(r"[^a-z]", "", drug.lower()), "drug": drug,
                     "class_name": klass, "forms_strengths_first_line": forms, "source": SOURCE,
                     "verification_status": "PRELIMINARY", "reviewed_by": "", "reviewed_at": ""})
    for c in CLASSES:
        key = re.sub(r"\s+", " ", c.split(":")[-1].split("(")[0].strip().lower())
        if key.split(",")[0][:18] not in blob:
            problems.append(f"CLASS_NOT_FOUND: {c}")
        rows.append({"row_type": "CLASS", "ingredient_key": "", "drug": "", "class_name": c,
                     "forms_strengths_first_line": "", "source": SOURCE, "verification_status": "PRELIMINARY",
                     "reviewed_by": "", "reviewed_at": ""})
    return rows, problems
'@
Write-ProjectFile 'backend/scripts/eda/high_alert.py' $c

# --- backend/scripts/eda/match_db.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiTGluayBFREEgT1RDIGxpc3Qgcm93cyB0byBwcm9kdWN0cyBpbiBkYXdhaV9jb3JlL2Rhd2FpX2V4Y2x1ZGVkIChicmFuZCAr
IGluZ3JlZGllbnRzICsgc3RyZW5ndGgpLgoKT3V0cHV0IGNsYXNzZXM6IFNUUk9ORyAoYnJhbmQsIGluZ3JlZGllbnRzIGFuZCBz
dHJlbmd0aCBhZ3JlZSksIE1FRElVTSAoYnJhbmQgYW5kIGluZ3JlZGllbnRzCmFncmVlOyBzdHJlbmd0aCBtaXNzaW5nL3VucGFy
c2VkIG9uIGVpdGhlciBzaWRlKS4gRXZlcnl0aGluZyBpcyBhIERSQUZUIGZvciBwaGFybWFjaXN0IHJldmlldy4iIiIKCmltcG9y
dCByZQoKZnJvbSByYXBpZGZ1enogaW1wb3J0IGZ1enoKCl9HRU5FUklDID0gewogICAgIm1nIiwgIm1sIiwgImdtIiwgImciLCAi
b3JhbCIsICJ0YWIiLCAidGFicyIsICJ0YWJsZXQiLCAidGFibGV0cyIsICJjYXAiLCAiY2FwcyIsICJjYXBzdWxlIiwgImNhcHN1
bGVzIiwKICAgICJzeXJ1cCIsICJzdXNwIiwgInN1c3BlbnNpb24iLCAiZHJvcHMiLCAiZHJvcCIsICJuYXNhbCIsICJzcHJheSIs
ICJnZWwiLCAiY3JlYW0iLCAic2FjaGV0IiwgInNhY2hldHMiLAogICAgImxpcXVpZCIsICJzb2x1dGlvbiIsICJzdXBwIiwgInN1
cHBvc2l0b3JpZXMiLCAiZiIsICJjIiwgImZjIiwgImZpbG0iLCAiY29hdGVkIiwgImNoZXdhYmxlIiwgImNoZXdhYiIsCiAgICAi
YW1wIiwgInZpYWwiLCAibG96ZW5nZXMiLCAicG93ZGVyIiwgImdyYW51bGVzIiwgInBlbGxldHMiLCAiZm9ydGUiLCAib2ludG1l
bnQiLCAiZXllIiwgImJhYnkiLAp9Cl9TQUxUX0ZJUlNUID0geyJzb2RpdW0iLCAicG90YXNzaXVtIiwgImNhbGNpdW0iLCAibWFn
bmVzaXVtIiwgInZpdGFtaW4iLCAiZHJ5IiwgIml2eSIsICJhY2V0eWwifQpfVU5JVF9NRyA9IHsibWciOiAxLjAsICJnIjogMTAw
MC4wLCAiZ20iOiAxMDAwLjAsICJtY2ciOiAwLjAwMSwgInVnIjogMC4wMDEsICLCtWciOiAwLjAwMX0KX1NUUklQX1NUUiA9IHJl
LmNvbXBpbGUociJcZCsoPzpbLixdXGQrKT9ccyooPzptZ3xtY2d8wrVnfHVnfGdtfGd8bWx8aXV8aVwudXwlKSIsIHJlLkkpCl9B
TVQgPSByZS5jb21waWxlKHIiKFxkKyg/OlsuLF1cZCspPylccyoobWd8bWNnfMK1Z3x1Z3xnbXxnKVxiKD8hXHMqL1xzKlxkKlxz
Kig/Om1sfGx8Z3xnbSlcYikiLCByZS5JKQpfQ09OQyA9IHJlLmNvbXBpbGUociIoXGQrKD86Wy4sXVxkKyk/KVxzKihtZ3xtY2d8
wrVnfHVnfGdtfGcpXHMqL1xzKihcZCsoPzpbLixdXGQrKT8pP1xzKihtbHxsKVxiIiwgcmUuSSkKX1BDVCA9IHJlLmNvbXBpbGUo
ciIoXGQrKD86Wy4sXVxkKyk/KVxzKiUiKQpfSVUgPSByZS5jb21waWxlKHIiKFxkKyg/OlsuLF1cZCspPylccyooPzppXC4/dVwu
PylcYiIsIHJlLkkpCmRlZiBub3NwYWNlKHM6IHN0cikgLT4gc3RyOgogICAgcyA9IHJlLnN1YihyIlteYS16XSIsICIiLCBzLmxv
d2VyKCkpCiAgICBzID0gcy5yZXBsYWNlKCJhbHVtaW51bSIsICJhbHVtaW5pdW0iKS5yZXBsYWNlKCJoeWRyb2dlbmNhcmJvbmF0
ZSIsICJiaWNhcmJvbmF0ZSIpCiAgICByZXR1cm4gcy5yZXBsYWNlKCJhY2V0YW1pbm9waGVuIiwgInBhcmFjZXRhbW9sIikKCgpk
ZWYgaW5ncmVkaWVudF9tYXRjaChvdGNfbmFtZXM6IGxpc3Rbc3RyXSwgZGJfa2V5OiBzdHIpIC0+IGJvb2w6CiAgICBpZiBub3Qg
b3RjX25hbWVzIG9yIG5vdCBkYl9rZXk6CiAgICAgICAgcmV0dXJuIEZhbHNlCiAgICBkYl90b2tlbnMgPSBbbm9zcGFjZSh0KSBm
b3IgdCBpbiBkYl9rZXkuc3BsaXQoIisiKSBpZiB0XQogICAgaWYgbGVuKGRiX3Rva2VucykgIT0gbGVuKG90Y19uYW1lcyk6CiAg
ICAgICAgcmV0dXJuIEZhbHNlCiAgICB1c2VkOiBzZXRbaW50XSA9IHNldCgpCiAgICBmb3IgbmFtZSBpbiBvdGNfbmFtZXM6CiAg
ICAgICAgYSA9IG5vc3BhY2UobmFtZSkKICAgICAgICBmaXJzdCA9IG5vc3BhY2UobmFtZS5zcGxpdCgpWzBdKSBpZiBuYW1lLnNw
bGl0KCkgZWxzZSBhCiAgICAgICAgaGl0ID0gTm9uZQogICAgICAgIGZvciBpLCBiIGluIGVudW1lcmF0ZShkYl90b2tlbnMpOgog
ICAgICAgICAgICBpZiBpIGluIHVzZWQ6CiAgICAgICAgICAgICAgICBjb250aW51ZQogICAgICAgICAgICBpZiBiLnN0YXJ0c3dp
dGgoYSkgb3IgYS5zdGFydHN3aXRoKGIpIG9yICgKICAgICAgICAgICAgICAgIGZpcnN0IG5vdCBpbiBfU0FMVF9GSVJTVCBhbmQg
bGVuKGZpcnN0KSA+PSA2IGFuZCBiLnN0YXJ0c3dpdGgoZmlyc3QpCiAgICAgICAgICAgICkgb3IgKGxlbihhKSA+PSA4IGFuZCBm
dXp6LnJhdGlvKGEsIGIpID49IDg4KToKICAgICAgICAgICAgICAgIGhpdCA9IGkKICAgICAgICAgICAgICAgIGJyZWFrCiAgICAg
ICAgaWYgaGl0IGlzIE5vbmU6CiAgICAgICAgICAgIHJldHVybiBGYWxzZQogICAgICAgIHVzZWQuYWRkKGhpdCkKICAgIHJldHVy
biBUcnVlCgoKZGVmIGJyYW5kX3Rva2VucyhuYW1lOiBzdHIpIC0+IGxpc3Rbc3RyXToKICAgIHQgPSByZS5zdWIociJbwq7ihKIq
XSIsICIgIiwgbmFtZS5sb3dlcigpKQogICAgdCA9IF9TVFJJUF9TVFIuc3ViKCIgIiwgdCkKICAgIHQgPSByZS5zdWIociJcYlxk
Kyg/OlsuLF1cZCspP1xiIiwgIiAiLCB0KQogICAgdCA9IHJlLnN1YihyIlteYS16XHUwNjAwLVx1MDZmZlxzLV0iLCAiICIsIHQp
CiAgICByZXR1cm4gW3ggZm9yIHggaW4gdC5yZXBsYWNlKCItIiwgIiAiKS5zcGxpdCgpIGlmIHggbm90IGluIF9HRU5FUklDXQoK
CmRlZiBicmFuZF9vayhvdGNfdHJhZGU6IHN0ciwgZGJfbmFtZTogc3RyKSAtPiBib29sOgogICAgb3RjID0gYnJhbmRfdG9rZW5z
KG90Y190cmFkZSkKICAgIGRiID0gYnJhbmRfdG9rZW5zKGRiX25hbWUpCiAgICBpZiBub3Qgb3RjIG9yIG5vdCBkYjoKICAgICAg
ICByZXR1cm4gRmFsc2UKICAgIG4gPSBtaW4obGVuKG90YyksIGxlbihkYikpCiAgICByZXR1cm4gZnV6ei5yYXRpbygiICIuam9p
bihvdGNbOm5dKSwgIiAiLmpvaW4oZGJbOm5dKSkgPj0gOTAgYW5kIChsZW4ob3RjKSA8PSBsZW4oZGIpIG9yIG4gPT0gbGVuKGRi
KSkKCgpkZWYgX24oeDogc3RyKSAtPiBmbG9hdDoKICAgIHJldHVybiBmbG9hdCh4LnJlcGxhY2UoIiwiLCAiLiIpKQoKCmRlZiBz
dHJlbmd0aF9zZXQodGV4dDogc3RyLCBpZ25vcmVfZ3JhbXM6IGJvb2wgPSBGYWxzZSkgLT4gc2V0W3R1cGxlW2Zsb2F0LCBzdHJd
XToKICAgICIiIkNvbXBhcmFibGUgc3RyZW5ndGggZmFjdHM6IHBsYWluIGFtb3VudHMgaW4gbWcsIGNvbmNlbnRyYXRpb25zIGlu
IG1nL21sIChhICUgY291bnRzIGFzCiAgICBtZy9tbCksIGFuZCBJVS4gUGFjayB2b2x1bWVzIChtbCwgZykgYXJlIGlnbm9yZWQg
b24gcHVycG9zZS4iIiIKICAgIHQgPSB0ZXh0IG9yICIiCiAgICBvdXQ6IHNldFt0dXBsZVtmbG9hdCwgc3RyXV0gPSBzZXQoKQog
ICAgZm9yIG51bSwgdW5pdCwgZGVuLCBkdW5pdCBpbiBfQ09OQy5maW5kYWxsKHQpOgogICAgICAgIGFtb3VudCA9IF9uKG51bSkg
KiBfVU5JVF9NR1t1bml0Lmxvd2VyKCldCiAgICAgICAgbWwgPSAoX24oZGVuKSBpZiBkZW4gZWxzZSAxLjApICogKDEwMDAuMCBp
ZiBkdW5pdC5sb3dlcigpID09ICJsIiBlbHNlIDEuMCkKICAgICAgICBvdXQuYWRkKChyb3VuZChhbW91bnQgLyBtbCwgNCksICJt
Zy9tbCIpKQogICAgZm9yIG51bSwgdW5pdCBpbiBfQU1ULmZpbmRhbGwodCk6CiAgICAgICAgaWYgaWdub3JlX2dyYW1zIGFuZCB1
bml0Lmxvd2VyKCkgaW4geyJnIiwgImdtIn06CiAgICAgICAgICAgIGNvbnRpbnVlICAjICIxMiBnbSIgaW4gYSBwcm9kdWN0IG5h
bWUgaXMgYSBwYWNrIHdlaWdodCwgbm90IGEgc3RyZW5ndGgKICAgICAgICBvdXQuYWRkKChyb3VuZChfbihudW0pICogX1VOSVRf
TUdbdW5pdC5sb3dlcigpXSwgNCksICJtZyIpKQogICAgZm9yIG51bSBpbiBfUENULmZpbmRhbGwodCk6CiAgICAgICAgb3V0LmFk
ZCgocm91bmQoX24obnVtKSAqIDEwLCA0KSwgIm1nL21sIikpCiAgICBmb3IgbnVtIGluIF9JVS5maW5kYWxsKHQpOgogICAgICAg
IG91dC5hZGQoKF9uKG51bSksICJpdSIpKQogICAgcmV0dXJuIG91dAoKCmRlZiBzdHJlbmd0aF9yZWxhdGlvbihvdGNfc3RyZW5n
dGg6IHN0ciwgZGJfc3RyZW5ndGg6IHN0ciwgZGJfbmFtZTogc3RyKSAtPiBzdHI6CiAgICBhID0gc3RyZW5ndGhfc2V0KG90Y19z
dHJlbmd0aCkKICAgIGIgPSBzdHJlbmd0aF9zZXQoZGJfc3RyZW5ndGgpIHwgc3RyZW5ndGhfc2V0KGRiX25hbWUsIGlnbm9yZV9n
cmFtcz1UcnVlKQogICAgaWYgbm90IGEgb3Igbm90IGI6CiAgICAgICAgcmV0dXJuICJVTktOT1dOIgogICAgaWYgYSA8PSBiOgog
ICAgICAgIHJldHVybiAiRVFVQUwiCiAgICBmb3IgdW5pdCBpbiB7dSBmb3IgXywgdSBpbiBhfSAmIHt1IGZvciBfLCB1IGluIGJ9
OgogICAgICAgIHZhID0ge3YgZm9yIHYsIHUgaW4gYSBpZiB1ID09IHVuaXR9CiAgICAgICAgdmIgPSB7diBmb3IgdiwgdSBpbiBi
IGlmIHUgPT0gdW5pdH0KICAgICAgICBpZiB2YSBhbmQgdmIgYW5kIG5vdCAodmEgJiB2Yik6CiAgICAgICAgICAgIHJldHVybiAi
RElGRkVSRU5UIgogICAgcmV0dXJuICJVTktOT1dOIgoKCl9GT1JNX09LID0gewogICAgIlRBQkxFVCI6IHsiVEFCTEVUIn0sICJD
QVBTVUxFIjogeyJDQVBTVUxFIn0sICJTWVJVUCI6IHsiU1lSVVAiLCAiU1VTUEVOU0lPTiIsICJTT0xVVElPTiIsICJEUk9QUyJ9
LAogICAgIlNVU1BFTlNJT04iOiB7IlNZUlVQIiwgIlNVU1BFTlNJT04iLCAiU09MVVRJT04iLCAiRFJPUFMiLCAiU0FDSEVUIiwg
IlBPV0RFUiJ9LAogICAgIkRST1BTIjogeyJEUk9QUyIsICJTT0xVVElPTiIsICJTWVJVUCIsICJTVVNQRU5TSU9OIiwgIlNQUkFZ
In0sICJTT0xVVElPTiI6IHsiU09MVVRJT04iLCAiV0FTSCIsICJEUk9QUyIsICJTWVJVUCJ9LAogICAgIlRPUElDQUwiOiB7IkNS
RUFNIiwgIkdFTCIsICJPSU5UTUVOVCIsICJMT1RJT04iLCAiU0hBTVBPTyIsICJTUFJBWSIsICJTT0FQIiwgIlBBVENIIn0sCiAg
ICAiTkFTQUwiOiB7IkRST1BTIiwgIlNQUkFZIiwgIlNPTFVUSU9OIn0sICJFWUUiOiB7IkRST1BTIiwgIlNPTFVUSU9OIiwgIkdF
TCJ9LCAiU1BSQVkiOiB7IlNQUkFZIiwgIlNPTFVUSU9OIn0sCiAgICAiU0FDSEVUIjogeyJTQUNIRVQiLCAiUE9XREVSIn0sICJT
VVBQT1NJVE9SWSI6IHsiU1VQUE9TSVRPUlkifSwgIlBBVENIIjogeyJQQVRDSCJ9LCAiTE9aRU5HRSI6IHsiVEFCTEVUIiwgIk9U
SEVSIn0sCiAgICAiR1VNIjogeyJPVEhFUiJ9LCAiRklMTSI6IHsiT1RIRVIiLCAiVEFCTEVUIn0sCn0KCgpkZWYgZm9ybV9yZWxh
dGlvbihvdGNfZ3JvdXA6IHN0ciwgZGJfZm9ybTogc3RyKSAtPiBzdHI6CiAgICBpZiBub3QgZGJfZm9ybSBvciBkYl9mb3JtID09
ICJPVEhFUiI6CiAgICAgICAgcmV0dXJuICJVTktOT1dOIgogICAgcmV0dXJuICJPSyIgaWYgZGJfZm9ybSBpbiBfRk9STV9PSy5n
ZXQob3RjX2dyb3VwLCB7ZGJfZm9ybX0pIGVsc2UgIkNPTkZMSUNUIgoKCmRlZiBtYXRjaF9yb3dzKG90Y19yb3dzOiBsaXN0W2Rp
Y3RdLCBkYl9yb3dzOiBsaXN0W2RpY3RdKSAtPiBsaXN0W2RpY3RdOgogICAgYnlfZmlyc3Q6IGRpY3Rbc3RyLCBsaXN0W2RpY3Rd
XSA9IHt9CiAgICBmb3IgZCBpbiBkYl9yb3dzOgogICAgICAgIHRva3MgPSBicmFuZF90b2tlbnMoZFsibmFtZV9lbiJdKQogICAg
ICAgIGlmIHRva3M6CiAgICAgICAgICAgIGJ5X2ZpcnN0LnNldGRlZmF1bHQodG9rc1swXVs6NF0sIFtdKS5hcHBlbmQoZCkKICAg
IG91dDogbGlzdFtkaWN0XSA9IFtdCiAgICBmb3IgbyBpbiBvdGNfcm93czoKICAgICAgICBuYW1lcyA9IFtuIGZvciBuIGluIG9b
ImluZ3JlZGllbnRfbmFtZXMiXS5zcGxpdCgiICsgIikgaWYgbl0KICAgICAgICB0b2tzID0gYnJhbmRfdG9rZW5zKG9bInRyYWRl
X25hbWUiXSkKICAgICAgICBpZiBub3QgdG9rczoKICAgICAgICAgICAgY29udGludWUKICAgICAgICBmb3IgZCBpbiBieV9maXJz
dC5nZXQodG9rc1swXVs6NF0sIFtdKToKICAgICAgICAgICAgaWYgbm90IGJyYW5kX29rKG9bInRyYWRlX25hbWUiXSwgZFsibmFt
ZV9lbiJdKToKICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgICAgIGlmIG5vdCBpbmdyZWRpZW50X21hdGNoKG5hbWVz
LCBkLmdldCgiYWN0aXZlX2luZ3JlZGllbnRfa2V5IiwgIiIpKToKICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgICAg
IHJlbCA9IHN0cmVuZ3RoX3JlbGF0aW9uKG9bInN0cmVuZ3RoX3JhdyJdLCBkLmdldCgic3RyZW5ndGhfZGlzcGxheSIsICIiKSBv
ciBkLmdldCgic3RyZW5ndGhfa2V5IiwgIiIpLCBkWyJuYW1lX2VuIl0pCiAgICAgICAgICAgIGZyZWwgPSBmb3JtX3JlbGF0aW9u
KG9bImZvcm1fZ3JvdXAiXSwgZC5nZXQoImRvc2FnZV9mb3JtIiwgIiIpKQogICAgICAgICAgICBpZiByZWwgPT0gIkRJRkZFUkVO
VCIgb3IgZnJlbCA9PSAiQ09ORkxJQ1QiOgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgb3V0LmFwcGVuZCh7
CiAgICAgICAgICAgICAgICAib3RjX2lkIjogb1sib3RjX2lkIl0sICJvdGNfdHJhZGVfbmFtZSI6IG9bInRyYWRlX25hbWUiXSwg
InByb2R1Y3RfaWQiOiBkWyJwcm9kdWN0X2lkIl0sCiAgICAgICAgICAgICAgICAiZGJfbmFtZSI6IGRbIm5hbWVfZW4iXSwgImRi
X2luZ3JlZGllbnRfa2V5IjogZC5nZXQoImFjdGl2ZV9pbmdyZWRpZW50X2tleSIsICIiKSwKICAgICAgICAgICAgICAgICJkYl9z
dHJlbmd0aCI6IGQuZ2V0KCJzdHJlbmd0aF9kaXNwbGF5IiwgIiIpLCAiZGJfZm9ybSI6IGQuZ2V0KCJkb3NhZ2VfZm9ybSIsICIi
KSwKICAgICAgICAgICAgICAgICJvdGNfZm9ybV9ncm91cCI6IG9bImZvcm1fZ3JvdXAiXSwgIm1hdGNoX2NsYXNzIjogIlNUUk9O
RyIgaWYgKHJlbCA9PSAiRVFVQUwiIGFuZCBmcmVsID09ICJPSyIpIGVsc2UgIk1FRElVTSIsCiAgICAgICAgICAgICAgICAic3Ry
ZW5ndGhfcmVsYXRpb24iOiByZWwsICJmb3JtX3JlbGF0aW9uIjogZnJlbCwKICAgICAgICAgICAgICAgICJpbl9jb3JlIjogZFsi
X2luX2NvcmUiXSwgInZlcmlmaWNhdGlvbl9zdGF0dXMiOiAiUFJFTElNSU5BUlkiLAogICAgICAgICAgICB9KQogICAgcmV0dXJu
IG91dAo=
'@
Write-ProjectFileB64 'backend/scripts/eda/match_db.py' $b

# --- backend/scripts/eda/otc.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiQnVpbGQgdGhlIERSQUZUIHByb2R1Y3QtbGV2ZWwgT1RDIHdoaXRlbGlzdCBmcm9tIHRoZSBFREEgbm9uLXByZXNjcmlwdGlv
biBsaXN0IFBERi4KCkV2ZXJ5IHJvdyBpcyBQUkVMSU1JTkFSWTogYSBwaGFybWFjaXN0IG11c3QgdmVyaWZ5IGl0IGFnYWluc3Qg
dGhlIFBERiBiZWZvcmUgaXQgaXMgbG9hZGVkCihkb2NzL0RBVEFfU09VUkNFUy5tZCkuIFJvd3MgdGhhdCBuZWVkIGF0dGVudGlv
biBjYXJyeSBuZWVkc19yZXZpZXc9VHJ1ZSBhbmQgdGhlIHJlYXNvbnMuIiIiCgppbXBvcnQgaGFzaGxpYgppbXBvcnQgcmUKCmZy
b20gLmFnZSBpbXBvcnQgcGFyc2VfYWdlCmZyb20gLm90Y190YWJsZSBpbXBvcnQgQVJBQklDLCBleHRyYWN0X2FsbAoKU09VUkNF
ID0gIkVEQSBOb24tUHJlc2NyaXB0aW9uIE1lZGljYXRpb24gTGlzdCwgSnVuZSAyMDI2IChFRFJFWDogTkRMLkNBUC5DYXJlLjAw
MSkiCgpfRVFVSVYgPSByZS5jb21waWxlKHIiXGIoZXF1aXZhbGVudCB0b3xlcVwuPyB0b3xjb3JyZXNwb25kaW5nIHRvfGVxdWl2
YWxlbnQpXGJbXi8rXSoiLCByZS5JKQpfUEFSRU4gPSByZS5jb21waWxlKHIiXChbXildKlwpIikKX05VTVVOSVQgPSByZS5jb21w
aWxlKHIiXGJcZCsoPzpbLixdXGQrKT9ccyooPzptZ3xtY2d8wrVnfGd8Z218bWx8aXV8aVwudVwuP3wlfG1pY3JvbnzCtW18dW0p
XGIiLCByZS5JKQoKCmRlZiBjbGVhbl9zcGFjZShzOiBzdHIpIC0+IHN0cjoKICAgIHJldHVybiAiICIuam9pbigocyBvciAiIiku
c3BsaXQoKSkKCgpkZWYgZm9ybV9ncm91cChmb3JtOiBzdHIpIC0+IHN0cjoKICAgIGYgPSBmb3JtLmxvd2VyKCkKICAgIHJ1bGVz
ID0gWwogICAgICAgIChyInBhdGNofHBsYXN0ZXIiLCAiUEFUQ0giKSwgKHIiY2hld2luZyBndW0iLCAiR1VNIiksIChyInN1cHBv
c2l0b3IiLCAiU1VQUE9TSVRPUlkiKSwKICAgICAgICAociJvcmFsIHN0cmlwfGRpc3NvbHZhYmxlIGZpbG18b3JvLT9kaXNwZXJz
aWJsZSBmaWxtfF5maWxtJCIsICJGSUxNIiksCiAgICAgICAgKHIibG96ZW5nZSIsICJMT1pFTkdFIiksIChyIm9waHRoYWxtaWN8
ZXllIChkcm9wc3xnZWwpIiwgIkVZRSIpLCAociJuYXNhbCIsICJOQVNBTCIpLAogICAgICAgIChyInRhYmxldHxjYXBsZXR8bWVs
dCBpbiBtb3V0aCIsICJUQUJMRVQiKSwgKHIiY2Fwc3VsZSIsICJDQVBTVUxFIiksCiAgICAgICAgKHIic3lydXAiLCAiU1lSVVAi
KSwgKHIic3VzcGVuc2lvbiIsICJTVVNQRU5TSU9OIiksIChyIm9yYWwgc29sdXRpb258b3JhbCBkcm9wc3xkcm9wcyIsICJEUk9Q
UyIpLAogICAgICAgIChyImdyYW51bGVzfHBvd2RlcnxzYWNoZXQiLCAiU0FDSEVUIiksIChyInNwcmF5IiwgIlNQUkFZIiksCiAg
ICAgICAgKHIiZ2VsfGNyZWFtfG9pbnRtZW50fGVtdWxnZWx8Zm9hbXxzaGFtcG9vfGxvdGlvbnxtYXNzYWdlIiwgIlRPUElDQUwi
KSwKICAgICAgICAociJzb2x1dGlvbnx3YXNoIiwgIlNPTFVUSU9OIiksCiAgICBdCiAgICBmb3IgcGF0LCBncnAgaW4gcnVsZXM6
CiAgICAgICAgaWYgcmUuc2VhcmNoKHBhdCwgZik6CiAgICAgICAgICAgIHJldHVybiBncnAKICAgIHJldHVybiAiT1RIRVIiCgoK
ZGVmIHJlbGVhc2VfaGludChmb3JtOiBzdHIpIC0+IHN0cjoKICAgIGYgPSBmb3JtLmxvd2VyKCkKICAgIGlmIHJlLnNlYXJjaChy
ImRlbGF5ZWR8ZW50ZXJpY3xnYXN0cm9bLSBdP3Jlc2lzdCIsIGYpOgogICAgICAgIHJldHVybiAiREVMQVlFRCIKICAgIGlmIHJl
LnNlYXJjaChyImV4dGVuZGVkfHN1c3RhaW5lZHxtb2RpZmllZHxyZXRhcmR8cHJvbG9uZ2VkfGNvbnRyb2xsZWQiLCBmKToKICAg
ICAgICByZXR1cm4gIkVYVEVOREVEIgogICAgcmV0dXJuICJJTU1FRElBVEVfT1JfVU5TUEVDSUZJRUQiCgoKZGVmIHNwbGl0X2lu
Z3JlZGllbnRzKGFjdGl2ZV9yYXc6IHN0cikgLT4gdHVwbGVbbGlzdFtzdHJdLCBsaXN0W3N0cl1dOgogICAgZmxhZ3M6IGxpc3Rb
c3RyXSA9IFtdCiAgICByYXcgPSBjbGVhbl9zcGFjZShhY3RpdmVfcmF3KQogICAgaWYgcmUuc2VhcmNoKHIiaGVyYmFsIG1lZGlj
YXRpb24iLCByYXcsIHJlLkkpOgogICAgICAgIHJldHVybiBbXSwgWyJIRVJCQUxfTk9fSU5HUkVESUVOVCJdCiAgICBpZiBfRVFV
SVYuc2VhcmNoKHJhdykgb3IgcmUuc2VhcmNoKHIiaW5hY3RpdmV8XGQiLCByYXcpOgogICAgICAgIGZsYWdzLmFwcGVuZCgiQUNU
SVZFX0NPTVBMRVgiKQogICAgdHh0ID0gX0VRVUlWLnN1YigiIiwgcmF3KQogICAgdHh0ID0gX1BBUkVOLnN1YigiICIsIHR4dCkK
ICAgIHR4dCA9IF9OVU1VTklULnN1YigiICIsIHR4dCkKICAgIHBhcnRzID0gcmUuc3BsaXQociJccyovXHMqfFxzKlwrXHMqIiwg
dHh0KQogICAgbmFtZXMgPSBbXQogICAgZm9yIHAgaW4gcGFydHM6CiAgICAgICAgcCA9IHJlLnN1YihyIlsqwq7ihKJdIiwgIiIs
IHApCiAgICAgICAgcCA9IHJlLnN1YihyIlxiXGQrKD86XC5cZCspP1xiIiwgIiAiLCBwKQogICAgICAgIHAgPSBjbGVhbl9zcGFj
ZShwKS5zdHJpcCgiIC0iKS5sb3dlcigpCiAgICAgICAgaWYgbGVuKHApID49IDM6CiAgICAgICAgICAgIG5hbWVzLmFwcGVuZChw
KQogICAgcmV0dXJuIG5hbWVzLCBmbGFncwoKCmRlZiBub3JtX3N0cmVuZ3RoKHM6IHN0cikgLT4gc3RyOgogICAgdCA9IGNsZWFu
X3NwYWNlKHMpLmxvd2VyKCkucmVwbGFjZSgiZ20iLCAiZyIpLnJlcGxhY2UoIsK1ZyIsICJtY2ciKS5yZXBsYWNlKCJ1ZyIsICJt
Y2ciKQogICAgcmV0dXJuIHJlLnN1YihyIlxzKyIsICIiLCB0KQoKCmRlZiBidWlsZF9yb3dzKHBkZl9wYXRoOiBzdHIpIC0+IGxp
c3RbZGljdF06CiAgICByYXdfcm93cywgX3dhcm4gPSBleHRyYWN0X2FsbChwZGZfcGF0aCkKICAgIG91dDogbGlzdFtkaWN0XSA9
IFtdCiAgICBzZWVuOiBkaWN0W3R1cGxlLCBzdHJdID0ge30KICAgIGZvciByIGluIHJhd19yb3dzOgogICAgICAgIHRyYWRlID0g
Y2xlYW5fc3BhY2UoclsidHJhZGVfbmFtZSJdKQogICAgICAgIGFjdGl2ZSA9IGNsZWFuX3NwYWNlKHJbImFjdGl2ZV9yYXciXSkK
ICAgICAgICBmb3JtID0gY2xlYW5fc3BhY2UoclsiZG9zYWdlX2Zvcm0iXSkKICAgICAgICBzdHJlbmd0aCA9IGNsZWFuX3NwYWNl
KHJbInN0cmVuZ3RoIl0pCiAgICAgICAgaW5kaWNhdGlvbiA9IGNsZWFuX3NwYWNlKHJbImluZGljYXRpb24iXSkKICAgICAgICBh
Z2UgPSBwYXJzZV9hZ2UoaW5kaWNhdGlvbikKICAgICAgICBuYW1lcywgYWZsYWdzID0gc3BsaXRfaW5ncmVkaWVudHMoYWN0aXZl
KQogICAgICAgIHJlYXNvbnM6IGxpc3Rbc3RyXSA9IFtdCiAgICAgICAgbm90ZXM6IGxpc3Rbc3RyXSA9IFtdCiAgICAgICAgcmVh
c29ucyArPSBbZiBmb3IgZiBpbiBhZ2UuZmxhZ3MgaWYgZiBpbiB7IkFSQUJJQ19PTkxZX0lORElDQVRJT04iLCAiQVJBQklDX01J
WEVEX0lORElDQVRJT04iLAogICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAiQUdFX0dS
T1VQX1VOQ0xFQVIiLCAiTVVMVElQTEVfQUdFX1JBTkdFUyIsICJTRVhfUkVTVFJJQ1RFRCJ9XQogICAgICAgIG5vdGVzICs9IFtm
IGZvciBmIGluIGFnZS5mbGFncyBpZiBmIGluIHsiQURVTFRfTk9fQUdFX1NUQVRFRCIsICJJTkZBTlRTX05PX0FHRV9TVEFURUQi
fV0KICAgICAgICByZWFzb25zICs9IGFmbGFncwogICAgICAgIGlmIG5vdCBzdHJlbmd0aDoKICAgICAgICAgICAgcmVhc29ucy5h
cHBlbmQoIk5PX1NUUkVOR1RIIikKICAgICAgICBpZiByLmdldCgiYm9yZGVybGVzc190YWlsIik6CiAgICAgICAgICAgIHJlYXNv
bnMuYXBwZW5kKCJST1dfU1BMSVRfV0lUSE9VVF9CT1JERVJTIikKICAgICAgICBrZXkgPSAodHJhZGUubG93ZXIoKSwgYWN0aXZl
Lmxvd2VyKCksIGZvcm0ubG93ZXIoKSwgc3RyZW5ndGgubG93ZXIoKSwgaW5kaWNhdGlvbi5sb3dlcigpKQogICAgICAgIG90Y19p
ZCA9IGhhc2hsaWIuc2hhMSgifCIuam9pbihrZXkpLmVuY29kZSgidXRmLTgiKSkuaGV4ZGlnZXN0KClbOjEyXQogICAgICAgIGR1
cF9vZiA9IHNlZW4uZ2V0KGtleSkKICAgICAgICBpZiBkdXBfb2Y6CiAgICAgICAgICAgIHJlYXNvbnMuYXBwZW5kKCJEVVBMSUNB
VEVfUk9XIikKICAgICAgICBlbHNlOgogICAgICAgICAgICBzZWVuW2tleV0gPSBvdGNfaWQKICAgICAgICBvdXQuYXBwZW5kKHsK
ICAgICAgICAgICAgIm90Y19pZCI6IG90Y19pZCwKICAgICAgICAgICAgInRyYWRlX25hbWUiOiB0cmFkZSwKICAgICAgICAgICAg
ImFjdGl2ZV9yYXciOiBhY3RpdmUsCiAgICAgICAgICAgICJpbmdyZWRpZW50X25hbWVzIjogIiArICIuam9pbihzb3J0ZWQobmFt
ZXMpKSwKICAgICAgICAgICAgImRvc2FnZV9mb3JtX3JhdyI6IGZvcm0sCiAgICAgICAgICAgICJmb3JtX2dyb3VwIjogZm9ybV9n
cm91cChmb3JtKSwKICAgICAgICAgICAgInJlbGVhc2VfaGludCI6IHJlbGVhc2VfaGludChmb3JtKSwKICAgICAgICAgICAgInN0
cmVuZ3RoX3JhdyI6IHN0cmVuZ3RoLAogICAgICAgICAgICAic3RyZW5ndGhfbm9ybSI6IG5vcm1fc3RyZW5ndGgoc3RyZW5ndGgp
LAogICAgICAgICAgICAiaW5kaWNhdGlvbiI6IGluZGljYXRpb24sCiAgICAgICAgICAgICJhZHVsdF9vayI6ICIiIGlmIGFnZS5h
ZHVsdF9vayBpcyBOb25lIGVsc2Ugc3RyKGFnZS5hZHVsdF9vayksCiAgICAgICAgICAgICJwZWRpYXRyaWNfb25seSI6ICIiIGlm
IGFnZS5wZWRpYXRyaWNfb25seSBpcyBOb25lIGVsc2Ugc3RyKGFnZS5wZWRpYXRyaWNfb25seSksCiAgICAgICAgICAgICJtaW5f
YWdlX3llYXJzIjogIiIgaWYgYWdlLm1pbl9hZ2VfeWVhcnMgaXMgTm9uZSBlbHNlIGYie2FnZS5taW5fYWdlX3llYXJzOmd9IiwK
ICAgICAgICAgICAgIm1heF9hZ2VfeWVhcnMiOiAiIiBpZiBhZ2UubWF4X2FnZV95ZWFycyBpcyBOb25lIGVsc2UgZiJ7YWdlLm1h
eF9hZ2VfeWVhcnM6Z30iLAogICAgICAgICAgICAid2VpZ2h0X21pbl9rZyI6ICIiIGlmIGFnZS53ZWlnaHRfbWluX2tnIGlzIE5v
bmUgZWxzZSBmInthZ2Uud2VpZ2h0X21pbl9rZzpnfSIsCiAgICAgICAgICAgICJtYXhfZHVyYXRpb25fZGF5cyI6ICIiIGlmIGFn
ZS5tYXhfZHVyYXRpb25fZGF5cyBpcyBOb25lIGVsc2Ugc3RyKGFnZS5tYXhfZHVyYXRpb25fZGF5cyksCiAgICAgICAgICAgICJz
ZXhfcmVzdHJpY3Rpb24iOiBhZ2Uuc2V4X3Jlc3RyaWN0aW9uIG9yICIiLAogICAgICAgICAgICAiYXNfaW5fbGVhZmxldCI6IHN0
cihhZ2UuYXNfaW5fbGVhZmxldCksCiAgICAgICAgICAgICJwYWdlIjogclsicGFnZSJdLAogICAgICAgICAgICAibmVlZHNfcmV2
aWV3Ijogc3RyKGJvb2wocmVhc29ucykpLAogICAgICAgICAgICAicmV2aWV3X3JlYXNvbnMiOiAiOyIuam9pbihkaWN0LmZyb21r
ZXlzKHJlYXNvbnMpKSwKICAgICAgICAgICAgIm5vdGVzIjogIjsiLmpvaW4obm90ZXMpLAogICAgICAgICAgICAiZHVwbGljYXRl
X29mIjogZHVwX29mIG9yICIiLAogICAgICAgICAgICAic291cmNlIjogU09VUkNFLAogICAgICAgICAgICAidmVyaWZpY2F0aW9u
X3N0YXR1cyI6ICJQUkVMSU1JTkFSWSIsCiAgICAgICAgICAgICJyZXZpZXdlZF9ieSI6ICIiLAogICAgICAgICAgICAicmV2aWV3
ZWRfYXQiOiAiIiwKICAgICAgICB9KQogICAgcmV0dXJuIG91dAoKCl9fYWxsX18gPSBbImJ1aWxkX3Jvd3MiLCAiU09VUkNFIiwg
IkFSQUJJQyJdCg==
'@
Write-ProjectFileB64 'backend/scripts/eda/otc.py' $b

# --- backend/scripts/eda/otc_table.py
$c = @'
"""Extract the raw rows of the EDA non-prescription (OTC) medicines table.

The PDF table is drawn with thin rectangles (no ruling lines), so pdfplumber.extract_tables() splits
rows. Instead, row bands come from the horizontal borders and columns from the vertical ones;
the borderless tail of a page is split by clustering the trade-name column."""

import re

import pdfplumber

ARABIC = re.compile(r"[\u0600-\u06FF]")
COLS = ["trade_name", "active_raw", "dosage_form", "strength", "indication"]


def page_grid(page):
    H = [r for r in page.rects if r["height"] < 2.0 and r["width"] > 20]
    V = [r for r in page.rects if r["width"] < 2.0 and r["height"] > 8]
    xs = sorted({round(r["x0"], 1) for r in V})
    tops = sorted({round(r["top"], 1) for r in H})
    return xs, tops


def cell_text(words):
    lines = {}
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        lines.setdefault(round(w["top"] / 3), []).append(w["text"])
    return " ".join(" ".join(v) for _, v in sorted(lines.items())).strip()


def split_tail(words, xs, pno):
    """Rows below the last border have no separators: cluster by the trade-name column and
    assign every word to the nearest cluster (cells are vertically centred)."""
    trade = sorted([w for w in words if (w["x0"] + w["x1"]) / 2 < xs[1]], key=lambda w: w["top"])
    clusters, cur = [], []
    for w in trade:
        if cur and w["top"] - cur[-1]["bottom"] > 8:
            clusters.append(cur)
            cur = []
        cur.append(w)
    if cur:
        clusters.append(cur)
    if not clusters:
        return []
    centers = [(c[0]["top"] + c[-1]["bottom"]) / 2 for c in clusters]
    buckets = [[] for _ in clusters]
    for w in words:
        cy = (w["top"] + w["bottom"]) / 2
        buckets[min(range(len(centers)), key=lambda k: abs(centers[k] - cy))].append(w)
    out = []
    for b in buckets:
        cells = {c: [] for c in COLS}
        for w in b:
            cx = (w["x0"] + w["x1"]) / 2
            for j in range(5):
                if xs[j] <= cx < xs[j + 1]:
                    cells[COLS[j]].append(w)
        row = {c: cell_text(v) for c, v in cells.items()}
        row.update(page=pno, band_height=0.0, borderless_tail=True)
        out.append(row)
    return out


def extract_page(page, pno):
    xs, tops = page_grid(page)
    if len(xs) < 6 or len(tops) < 2:
        return [], [f"page {pno}: grid not found"]
    xs = xs[:6]
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False)
    # extend bands to the bottom of the last word (some pages have a borderless tail)
    foot = [w["top"] for w in words if w["text"].startswith("Non-Prescription") and w["top"] > page.height * 0.6]
    footer_top = min(foot) if foot else page.height
    body = [w for w in words if xs[0] - 2 <= w["x0"] <= xs[-1] + 2 and tops[0] < w["top"] < footer_top - 2]
    last_bottom = max([w["bottom"] for w in body], default=tops[-1])
    bounds = list(tops)
    tail = last_bottom > tops[-1] + 3
    if tail:
        bounds.append(last_bottom + 2)
    rows, warns = [], []
    if tail:
        tail_top = tops[-1]
        tail_words = [w for w in body if (w["top"] + w["bottom"]) / 2 >= tail_top]
        rows_tail = split_tail(tail_words, xs, pno)
        bounds = bounds[:-1]
    else:
        rows_tail = []
    for i in range(len(bounds) - 1):
        top, bot = bounds[i], bounds[i + 1]
        cells = {c: [] for c in COLS}
        for w in body:
            cy = (w["top"] + w["bottom"]) / 2
            if not (top <= cy < bot):
                continue
            cx = (w["x0"] + w["x1"]) / 2
            for j in range(5):
                if xs[j] <= cx < xs[j + 1]:
                    cells[COLS[j]].append(w)
        row = {c: cell_text(v) for c, v in cells.items()}
        if row["trade_name"] == "Trade Name":
            continue
        if not any(row.values()):
            continue
        row["page"] = pno
        row["band_height"] = round(bot - top, 1)
        row["borderless_tail"] = False
        rows.append(row)
    return rows + rows_tail, warns


def extract_all(path):
    rows, warns = [], []
    with pdfplumber.open(path) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            r, w = extract_page(page, n)
            rows += r
            warns += w
    return rows, warns

'@
Write-ProjectFile 'backend/scripts/eda/otc_table.py' $c

# --- backend/scripts/extract_eda_lists.py
$c = @'
"""Extract the official EDA lists into DRAFT CSVs for pharmacist review.

  python -m scripts.extract_eda_lists --eda-dir ../data/raw/eda \
      --core ../data/raw/dawai_core.csv --excluded ../data/raw/dawai_excluded.csv \
      --out ../data/raw/eda/draft

Needs pdfplumber (pip install -r requirements-data.txt). Nothing here is loaded into the app: every
row is PRELIMINARY until a named pharmacist signs it off (docs/DATA_SOURCES.md)."""

import argparse
import collections
import csv
import sys
from pathlib import Path

from scripts.eda import dnc, dnc_match, high_alert, match_db, otc


def read_db(core: Path, excluded: Path | None) -> list[dict]:
    rows: list[dict] = []
    for path, in_core in ((core, True), (excluded, False)):
        if path and path.exists():
            with path.open(encoding="utf-8-sig", newline="") as fh:
                for r in csv.DictReader(fh):
                    r["_in_core"] = in_core
                    rows.append(r)
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:  # BOM so Excel shows Arabic correctly
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eda-dir", type=Path, default=Path("../data/raw/eda"))
    ap.add_argument("--core", type=Path, default=Path("../data/raw/dawai_core.csv"))
    ap.add_argument("--excluded", type=Path, default=Path("../data/raw/dawai_excluded.csv"))
    ap.add_argument("--out", type=Path, default=Path("../data/raw/eda/draft"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    db = read_db(args.core, args.excluded)
    report: list[str] = ["# EDA lists: draft extraction report", "",
                         "Everything below is PRELIMINARY. Verify against the PDFs before loading.", ""]
    problems = 0

    otc_pdf = args.eda_dir / "otc_list_2026-06.pdf"
    if otc_pdf.exists():
        rows = otc.build_rows(str(otc_pdf))
        write_csv(args.out / "otc_products_draft.csv", rows)
        reasons = collections.Counter(x for r in rows for x in r["review_reasons"].split(";") if x)
        n_review = sum(r["needs_review"] == "True" for r in rows)
        report += ["## OTC list", f"- rows: {len(rows)} | needs review: {n_review}",
                   f"- adults approved: {sum(r['adult_ok'] == 'True' for r in rows)} | "
                   f"pediatric only: {sum(r['pediatric_only'] == 'True' for r in rows)} | "
                   f"age group unclear: {sum(r['adult_ok'] == '' for r in rows)}",
                   f"- review reasons: {dict(reasons)}"]
        if db:
            matches = match_db.match_rows(rows, db)
            write_csv(args.out / "otc_db_matches_draft.csv", matches)
            ids = {m["otc_id"] for m in matches}
            unmatched = [r for r in rows if r["otc_id"] not in ids]
            write_csv(args.out / "otc_unmatched_draft.csv", unmatched)
            report += [f"- linked to DB products: {len(ids)} of {len(rows)} OTC rows "
                       f"({len({m['product_id'] for m in matches})} products; "
                       f"{sum(m['match_class'] == 'STRONG' for m in matches)} STRONG, "
                       f"{sum(m['match_class'] == 'MEDIUM' for m in matches)} MEDIUM links)",
                       f"- OTC rows with no DB product: {len(unmatched)} (see otc_unmatched_draft.csv)"]
        report.append("")
    else:
        report += ["## OTC list", f"- missing file: {otc_pdf}", ""]
        problems += 1

    dnc_pdf = args.eda_dir / "do_not_crush_2026.pdf"
    if dnc_pdf.exists():
        d_rows = dnc.parse(str(dnc_pdf))
        write_csv(args.out / "do_not_crush_draft.csv", d_rows)
        report += ["## Do Not Crush list", f"- rows: {len(d_rows)} | by category: "
                   f"{dict(collections.Counter(r['category'] for r in d_rows))}"]
        if db:
            cands = dnc_match.candidates(d_rows, db)
            write_csv(args.out / "dnc_db_candidates_draft.csv", cands)
            per = collections.defaultdict(set)
            for c in cands:
                per[c["category"]].add(c["product_id"])
            report += [f"- candidate products: {len({c['product_id'] for c in cands})} "
                       f"(by category: { {k: len(v) for k, v in per.items()} })",
                       "- caution: marker-based categories (enteric, modified-release) can MISS products whose "
                       "name does not say so (e.g. most PPIs). The pharmacist decides which ingredients are "
                       "ingredient-level flags."]
        report.append("")
    else:
        report += ["## Do Not Crush list", f"- missing file: {dnc_pdf}", ""]
        problems += 1

    ha_pdf = args.eda_dir / "high_alert_2025-10.pdf"
    if ha_pdf.exists():
        h_rows, h_problems = high_alert.build(str(ha_pdf))
        write_csv(args.out / "high_alert_community_draft.csv", h_rows)
        report += ["## High Alert list (community section)",
                   f"- rows: {len(h_rows)} | problems: {h_problems or 'none'}", ""]
        problems += len(h_problems)
    else:
        report += ["## High Alert list", f"- missing file: {ha_pdf}", ""]
        problems += 1

    (args.out / "REVIEW_REPORT.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
'@
Write-ProjectFile 'backend/scripts/extract_eda_lists.py' $c

# --- backend/tests/test_eda_parsers.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiUHVyZS1mdW5jdGlvbiB0ZXN0cyBmb3IgdGhlIEVEQSBsaXN0IGV4dHJhY3RvcnMgKG5vIFBERnMgbmVlZGVkKS4iIiIKCmlt
cG9ydCBweXRlc3QKCmZyb20gc2NyaXB0cy5lZGEuYWdlIGltcG9ydCBwYXJzZV9hZ2UKZnJvbSBzY3JpcHRzLmVkYS5kbmMgaW1w
b3J0IF9zZWN0aW9uX29mCmZyb20gc2NyaXB0cy5lZGEuZG5jX21hdGNoIGltcG9ydCBjYXRlZ29yeV9vaywgZG5jX2luZ3JlZGll
bnRzCmZyb20gc2NyaXB0cy5lZGEubWF0Y2hfZGIgaW1wb3J0ICgKICAgIGJyYW5kX29rLAogICAgZm9ybV9yZWxhdGlvbiwKICAg
IGluZ3JlZGllbnRfbWF0Y2gsCiAgICBzdHJlbmd0aF9yZWxhdGlvbiwKICAgIHN0cmVuZ3RoX3NldCwKKQpmcm9tIHNjcmlwdHMu
ZWRhLm90YyBpbXBvcnQgZm9ybV9ncm91cCwgbm9ybV9zdHJlbmd0aCwgcmVsZWFzZV9oaW50LCBzcGxpdF9pbmdyZWRpZW50cwoK
CkBweXRlc3QubWFyay5wYXJhbWV0cml6ZSgidGV4dCxhZHVsdCxtaW5fYWdlLG1heF9hZ2UiLCBbCiAgICAoIlJlbGllZiBvZiBo
ZWFydGJ1cm4gaW4gYWR1bHRzIOKJpSAxOCB5ZWFycy4iLCBUcnVlLCAxOCwgTm9uZSksCiAgICAoIkFzIGluIGluc2VydCBsZWFm
bGV0IGluIGFkdWx0cyBhbmQgY2hpbGRyZW4gMTIgeWVhcnMgb2YgYWdlIGFuZCBvdmVyIiwgVHJ1ZSwgMTIsIE5vbmUpLAogICAg
KCJBcyBpbiBpbnNlcnQgbGVhZmxldCBpbiBhZHVsdHMgYW5kIGFkb2xlc2NlbnRzIG92ZXIgMTUgeWVhcnMgb2YgYWdlLiIsIFRy
dWUsIDE1LCBOb25lKSwKICAgICgiVHJlYXRtZW50IG9mIGFsb3BlY2lhIGFuZHJvZ2VuZXRpY2EgaW4gbWVuIGFnZWQgMTgg4oCT
IDY1IHllYXJzIiwgVHJ1ZSwgMTgsIDY1KSwKICAgICgiQXMgaW4gaW5zZXJ0IGxlYWZsZXQgaW4gY2hpbGRyZW4gYWdlZCA2IG1v
bnRocyBvZiBhZ2UgdG8gMTIgeWVhcnMgb2YgYWdlIiwgRmFsc2UsIDAuNSwgMTIpLAogICAgKCJTaG9ydCB0ZXJtIHRyZWF0bWVu
dCBpbiBwZWRpYXRyaWNzIOKJpSA2IG1vbnRocyBvZiBhZ2UgZm9yIHNob3J0IHRlcm0iLCBGYWxzZSwgMC41LCBOb25lKSwKICAg
ICgiVHJlYXQgc3ltcHRvbXMgb2YgcmVmbHV4IGRpc2Vhc2UgaW4gYWR1bHRzIiwgVHJ1ZSwgTm9uZSwgTm9uZSksCl0pCmRlZiB0
ZXN0X2FnZV9wYXJzZSh0ZXh0LCBhZHVsdCwgbWluX2FnZSwgbWF4X2FnZSk6CiAgICBhID0gcGFyc2VfYWdlKHRleHQpCiAgICBh
c3NlcnQgYS5hZHVsdF9vayBpcyBhZHVsdAogICAgYXNzZXJ0IGEubWluX2FnZV95ZWFycyA9PSBtaW5fYWdlCiAgICBhc3NlcnQg
YS5tYXhfYWdlX3llYXJzID09IG1heF9hZ2UKCgpkZWYgdGVzdF9hZ2Vfd2VpZ2h0X2R1cmF0aW9uX3NleF9hbmRfbGVhZmxldCgp
OgogICAgYSA9IHBhcnNlX2FnZSgiZm9yIGFkdWx0cyBhbmQgYWRvbGVzY2VudHMg4omlIDQwIEtnIGJvZHkgd2VpZ2h0ICgxMiB5
ZWFycyBvZiBhZ2UgYW5kIGFib3ZlKSBub3QgZXhjZWVkaW5nIDMgZGF5cyIpCiAgICBhc3NlcnQgYS53ZWlnaHRfbWluX2tnID09
IDQwIGFuZCBhLm1pbl9hZ2VfeWVhcnMgPT0gMTIgYW5kIGEubWF4X2R1cmF0aW9uX2RheXMgPT0gMwogICAgYXNzZXJ0IHBhcnNl
X2FnZSgiaW4gbWVuIGFnZWQgMTgg4oCTIDY1IHllYXJzIikuc2V4X3Jlc3RyaWN0aW9uID09ICJNQUxFX09OTFkiCiAgICBhc3Nl
cnQgcGFyc2VfYWdlKCJBcyBpbiBpbnNlcnQgbGVhZmxldCBpbiBhZHVsdHMiKS5hc19pbl9sZWFmbGV0IGlzIFRydWUKCgpkZWYg
dGVzdF91bmNsZWFyX2FuZF9hcmFiaWNfcm93c19hcmVfZmxhZ2dlZF9ub3RfZ3Vlc3NlZCgpOgogICAgYXNzZXJ0ICJBR0VfR1JP
VVBfVU5DTEVBUiIgaW4gcGFyc2VfYWdlKCJSZWxpZWYgb2Ygc3ltcHRvbXMgZnJvbSAyIHllYXJzIG9mIGFnZS4iKS5mbGFncwog
ICAgYXIgPSBwYXJzZV9hZ2UoIlx1MDYzOVx1MDY0NFx1MDYyN1x1MDYyYyBcdTA2MjdcdTA2NDRcdTA2MzlcdTA2MmZcdTA2NDhc
dTA2NDkiKSAgIyBBcmFiaWMgb25seQogICAgYXNzZXJ0ICJBUkFCSUNfT05MWV9JTkRJQ0FUSU9OIiBpbiBhci5mbGFncwogICAg
YXNzZXJ0ICJBRFVMVF9OT19BR0VfU1RBVEVEIiBpbiBwYXJzZV9hZ2UoImZvciBhZHVsdHMiKS5mbGFncwoKCmRlZiB0ZXN0X290
Y19maWVsZF9oZWxwZXJzKCk6CiAgICBhc3NlcnQgZm9ybV9ncm91cCgiRmlsbSBDb2F0ZWQgVGFibGV0cyIpID09ICJUQUJMRVQi
CiAgICBhc3NlcnQgZm9ybV9ncm91cCgiT3JvLWRpc3BlcnNpYmxlIEZpbG0iKSA9PSAiRklMTSIKICAgIGFzc2VydCBmb3JtX2dy
b3VwKCJUb3BpY2FsIEdlbCIpID09ICJUT1BJQ0FMIgogICAgYXNzZXJ0IHJlbGVhc2VfaGludCgiRGVsYXllZCBSZWxlYXNlIEVu
dGVyaWMgQ29hdGVkIFRhYmxldHMiKSA9PSAiREVMQVlFRCIKICAgIGFzc2VydCByZWxlYXNlX2hpbnQoIk1vZGlmaWVkIHJlbGVh
c2UgY2Fwc3VsZXMiKSA9PSAiRVhURU5ERUQiCiAgICBhc3NlcnQgbm9ybV9zdHJlbmd0aCgiMC4wMiBnbSIpID09ICIwLjAyZyIK
ICAgIG5hbWVzLCBmbGFncyA9IHNwbGl0X2luZ3JlZGllbnRzKAogICAgICAgICJBbHVtaW51bSBIeWRyb3hpZGUgNDYwIG1nIGVx
dWl2YWxlbnQgdG8gQWx1bWludW0gT3hpZGUgMjMwIG1nIC9NYWduZXNpdW0gSHlkcm94aWRlIDQwMCBtZyIpCiAgICBhc3NlcnQg
bmFtZXMgPT0gWyJhbHVtaW51bSBoeWRyb3hpZGUiLCAibWFnbmVzaXVtIGh5ZHJveGlkZSJdIGFuZCAiQUNUSVZFX0NPTVBMRVgi
IGluIGZsYWdzCiAgICBhc3NlcnQgc3BsaXRfaW5ncmVkaWVudHMoIkhlcmJhbCBNZWRpY2F0aW9uIikgPT0gKFtdLCBbIkhFUkJB
TF9OT19JTkdSRURJRU5UIl0pCgoKZGVmIHRlc3Rfc3RyZW5ndGhfcmVsYXRpb25zX3VuaXRzX2FuZF9wZXJjZW50KCk6CiAgICBh
c3NlcnQgc3RyZW5ndGhfcmVsYXRpb24oIjY2NyBtZyAvIG1sIiwgIjY2N2dtL2wiLCAiZHVwaGFsYWMgNjY3Z20vbCBzeXJ1cCAy
MDBtbCIpID09ICJFUVVBTCIKICAgIGFzc2VydCBzdHJlbmd0aF9yZWxhdGlvbigiMSBtZyAvIG1sIiwgIjAuMSUiLCAib3RyaXZp
biAwLjElIGFkdWx0IG5hc2FsIGRyb3BzIikgPT0gIkVRVUFMIgogICAgYXNzZXJ0IHN0cmVuZ3RoX3JlbGF0aW9uKCI1MDAgbWci
LCAiMTAwMCBtZyIsICIiKSA9PSAiRElGRkVSRU5UIgogICAgYXNzZXJ0IHN0cmVuZ3RoX3JlbGF0aW9uKCI1MCBtY2ciLCAiMC4w
NSUiLCAidGljYW5hc2UgMC4wNSUgbmFzYWwgc3ByYXkgMTIgZ20iKSA9PSAiVU5LTk9XTiIKICAgIGFzc2VydCBzdHJlbmd0aF9y
ZWxhdGlvbigiNTAwIG1nIiwgIiIsICJicmFuZCAyMCB0YWJzIikgPT0gIlVOS05PV04iCiAgICBhc3NlcnQgc3RyZW5ndGhfc2V0
KCJwYWNrIDM1NW1sIikgPT0gc2V0KCkgICMgcGFjayB2b2x1bWVzIG5ldmVyIGNvdW50IGFzIHN0cmVuZ3RoCgoKZGVmIHRlc3Rf
bWF0Y2hpbmdfaGVscGVycygpOgogICAgYXNzZXJ0IGJyYW5kX29rKCJHYXZpc2NvbiBEb3VibGUgQWN0aW9uIExpcXVpZCIsICJn
YXZpc2NvbiBkb3VibGUgYWN0aW9uIDI0IHNhY2hldHMiKQogICAgYXNzZXJ0IG5vdCBicmFuZF9vaygiUGVybG9jIDIwIG1nIiwg
Im15bG9jaWQgMjAgbWciKQogICAgYXNzZXJ0IGluZ3JlZGllbnRfbWF0Y2goWyJzb2RpdW0gaHlkcm9nZW4gY2FyYm9uYXRlIiwg
ImNhbGNpdW0gY2FyYm9uYXRlIl0sICJjYWxjaXVtY2FyYm9uYXRlK3NvZGl1bWJpY2FyYm9uYXRlIikKICAgIGFzc2VydCBpbmdy
ZWRpZW50X21hdGNoKFsiaHlvc2NpbmUgLSBuIC0gYnV0eWwgYnJvbWlkZSJdLCAiaHlvc2Npbm5idXR5bGJyb21pZCIpCiAgICBh
c3NlcnQgbm90IGluZ3JlZGllbnRfbWF0Y2goWyJpYnVwcm9mZW4iXSwgImlidXByb2ZlbitwYXJhY2V0YW1vbCIpICAjIGRpZmZl
cmVudCBwcm9kdWN0CiAgICBhc3NlcnQgZm9ybV9yZWxhdGlvbigiVEFCTEVUIiwgIlNVUFBPU0lUT1JZIikgPT0gIkNPTkZMSUNU
IgogICAgYXNzZXJ0IGZvcm1fcmVsYXRpb24oIlRBQkxFVCIsICJUQUJMRVQiKSA9PSAiT0siCiAgICBhc3NlcnQgZm9ybV9yZWxh
dGlvbigiVEFCTEVUIiwgIk9USEVSIikgPT0gIlVOS05PV04iCgoKZGVmIHRlc3RfZG5jX2hlbHBlcnMoKToKICAgIG5hbWVzLCBj
b21ibyA9IGRuY19pbmdyZWRpZW50cygiQWxlbmRyb25hdGUgYWxvbmUgb3IgaW4gY29tYmluYXRpb24iKQogICAgYXNzZXJ0IG5h
bWVzID09IFsiYWxlbmRyb25hdGUiXSBhbmQgY29tYm8KICAgIGFzc2VydCBkbmNfaW5ncmVkaWVudHMoIkNhcmJpZG9wYSAvIExl
dm9kb3BhIilbMF0gPT0gWyJjYXJiaWRvcGEiLCAibGV2b2RvcGEiXQogICAgYXNzZXJ0IF9zZWN0aW9uX29mKCJFbnRlcmljIENv
YXRlZCBUYWJsZXRzIikuc3RhcnRzd2l0aCgiRW50ZXJpYyIpCiAgICB4ciA9IHsibmFtZV9lbiI6ICJtZXRmb3JtaW4gMTAwMCB4
ciB0YWIiLCAic2l0ZV9kb3NhZ2VfZm9ybSI6ICIiLCAiZG9zYWdlX2Zvcm0iOiAiVEFCTEVUIiwgInJlbGVhc2VfdHlwZSI6ICJJ
TU1FRElBVEUifQogICAgcGxhaW4gPSB7Im5hbWVfZW4iOiAibWV0Zm9ybWluIDUwMCB0YWIiLCAic2l0ZV9kb3NhZ2VfZm9ybSI6
ICIiLCAiZG9zYWdlX2Zvcm0iOiAiVEFCTEVUIiwgInJlbGVhc2VfdHlwZSI6ICJJTU1FRElBVEUifQogICAgYXNzZXJ0IGNhdGVn
b3J5X29rKCJNT0RJRklFRF9SRUxFQVNFIiwgeHIpWzBdIGFuZCBub3QgY2F0ZWdvcnlfb2soIk1PRElGSUVEX1JFTEVBU0UiLCBw
bGFpbilbMF0KICAgIGFzc2VydCBjYXRlZ29yeV9vaygiSVJSSVRBTlQiLCBwbGFpbilbMF0K
'@
Write-ProjectFileB64 'backend/tests/test_eda_parsers.py' $b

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
data/raw/eda/
'@
Write-ProjectFile '.gitignore' $c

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

[tool.ruff.lint.per-file-ignores]
"scripts/eda/*" = ["E501"]  # long regexes and Arabic reference strings
"tests/*" = ["E501"]
'@
Write-ProjectFile 'backend/pyproject.toml' $c

# --- docs/DATA_SOURCES.md
$c = @'
# Data sources (official, Egyptian first)

EDA publishes these lists on https://edaegypt.gov.eg (Publications > Periodic Lists > Central
Administration for Pharmaceutical Care). Download them with `scripts/download-eda-lists.ps1`
(files go to `data/raw/eda/`, git-ignored). Extract drafts with `python -m scripts.extract_eda_lists`
(`pip install -r requirements-data.txt`). **Every extracted row is PRELIMINARY until a named
pharmacist signs it off against the PDF.**

| List | What we use it for | Extraction result (Nov 2026 files) |
|---|---|---|
| Non-prescription (OTC) medicines list, June 2026 | the only products the symptom mode may mention; adult gate; age/weight/duration limits | 268 product rows, 29 pages. 65 rows need review. 187 rows link to products in the dataset (243 products) |
| Do Not Crush medication list 2026 (issued 15 April 2026) | `DO_NOT_CRUSH` flags | 182 ingredient rows in 9 categories. 1,226 candidate products |
| High-alert medications list, Oct 2025 | extra caution flags | community section: 31 named drugs + 9 class headings, verified against the PDF text |
| Crash cart / emergency list 2025 | input for the red-flag list (authored by clinicians), not a chatbot source | not extracted |
| National Essential Medicines list 2025 | decides which ingredients get knowledge cards first | scanned PDF with no text layer: needs OCR, deferred |

## OTC list: what the data looks like
Product-level table: Trade Name | Active | Dosage form | Strength | Approved Indication. The approval
carries the age group ("adults >= 18", "adults and children 12 years and over", "children >= 6
months...") so OTC status belongs to a product, not an ingredient.
- adults approved: 244 | pediatric only: 18 | age group unclear: 6
- review reasons: complex active text 43, Arabic indication 9, no strength 6, no ingredient (herbal) 2,
  sex-restricted 3, multiple age ranges 1, row split without borders 4, duplicate 1
- 81 OTC rows have no product in the dataset: brand or strength is not in `dawai_core`/`dawai_excluded`
  (or is named differently). They cannot be recommended until the dataset has them.

## Do Not Crush list: what the data looks like
Ingredient | dosage form | cause/comment, grouped by EDA category: irritants 16, modified-release 89,
enteric coated 11, dissolvable 22, hazardous 26, precise dosing 3, taste coating 8, liquid-filled 5,
special technology 2. The dataset's `dosage_form` has no enteric/delayed value, so the draft links use
name/form markers (xr, sr, enteric, sublingual, soft gel...). That can MISS products whose name does not
say so (most proton-pump inhibitors are enteric by nature): the pharmacist decides which ingredients
become ingredient-level flags. Suggested default: do not flag the "taste coating" category.

## Gaps
- No NTI list among EDA's periodic lists. The Do Not Crush list names warfarin and levothyroxine as
  narrow-therapeutic-index examples, and the high-alert list overlaps (warfarin, phenytoin, carbamazepine,
  lamotrigine, valproic acid, tacrolimus, cyclosporine...), but "high alert" is not "NTI". The NTI notice
  still needs a source plus pharmacist review.
- Drug leaflets (Arabic PIL / English SPC) come from the EDA drug database, per product, and are not
  bulk-downloadable from these pages; knowledge cards are written from them, not copied.
'@
Write-ProjectFile 'docs/DATA_SOURCES.md' $c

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

## ADR-9: The EDA OTC list is product-level, with age limits
The official list (June 2026) is a table of trade name, active ingredient(s), dosage form, strength
and approved indication/age ("adults >= 18", "children >= 12", "as in insert leaflet"...). So "OTC"
is a property of a product (ingredient + form + strength + minimum age), not of an ingredient. The
triage whitelist and the minimum-age gate must be built from the parsed list, not from ingredient keys
alone. Source and plan: docs/DATA_SOURCES.md.

## ADR-10: RAG only over reviewed cards, never over dosing
See docs/RAG.md. Dose-like text cannot enter the index; unavailable evidence means "ask the pharmacist".

## ADR-11: Product-level OTC whitelist and product-level Do Not Crush links
The OTC list is parsed into product rows (docs/DATA_SOURCES.md) and linked to dataset products by brand +
ingredient + strength + form. Symptom mode (adults only in v1) may name only linked products whose row
is adult-approved with min age <= 18, and not sex/weight/duration restricted unless reviewed. Unlinked
OTC rows are never suggested. Do Not Crush candidates are product links (the dataset has no enteric/delayed
form value), reviewed per ingredient; the flag text stays fixed and written by the team.

## Contract changes vs PRD v0.2 (merge into v0.3)
- `DrugSummary`: + `price_updated_at`, `price_stale`, `in_core`; `manufacturer` nullable.
- `AlternativeItem`: + `compare_basis`, `compare_price_egp`, `price_note`; `is_cheaper` nullable;
  differences are per unit.
- `AlternativesResponse`: + `insufficient_reason`.
- `POST /chat`: stateless. `conversation_id` removed; request `state`, response `state`,
  `next_question`, `refused`, `refusal_reason`, `drug_ids`.
- `ChatResponse.sources` added (name, reviewed_by, reviewed_at) for RAG answers.
- `GET /drugs/{id}` added. `POST /rx/extract` reserved (501).

## Production to-do (not done yet)
Alembic migrations (the app only auto-creates tables outside production), Redis or gateway rate
limiting, secrets manager, structured logs without message content, backups, TLS and CORS review,
a real vision/LLM provider decision after legal review, embeddings + pgvector for knowledge cards.
'@
Write-ProjectFile 'docs/DECISIONS.md' $c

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
- [ ] `data/safety/*.csv` and the OTC whitelist filled from the EDA lists (docs/DATA_SOURCES.md)
- [ ] OTC draft (268 rows, 65 flagged) verified against the PDF by a named pharmacist; links to dataset products reviewed
- [ ] Do Not Crush ingredient decisions made (which become ingredient-level flags; taste-coating category excluded or INFO)
- [ ] Knowledge cards written and signed off; `python -m scripts.build_index` passes; golden set recall checked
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


Write-Host ""
Write-Host ("Done. {0} created, {1} updated (backups kept), {2} already identical." -f $script:Created, $script:Updated, $script:Same) -ForegroundColor Green
Write-Host @"

Next steps (from $Root, venv active in $Root\backend):
  1. cd backend ; pip install -r requirements-data.txt ; pytest
  2. cd .. ; .\scripts\download-eda-lists.ps1            (PDFs -> data\raw\eda)
  3. Put dawai_core.csv / dawai_excluded.csv in data\raw\
  4. cd backend ; python -m scripts.extract_eda_lists      (drafts + REVIEW_REPORT.md -> data\raw\eda\draft)
  5. Give the drafts to the pharmacist (see docs\DATA_SOURCES.md and docs\SAFETY.md)
"@ -ForegroundColor Cyan

