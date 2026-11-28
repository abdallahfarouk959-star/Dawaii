<#
  Dawai: add the RAG module (patch)
  ---------------------------------
  Adds / updates 20 new and 17 changed files on top of the project you already created.
  Files that change are backed up first as <file>.bak-<timestamp>. Identical files are left alone.

  HOW TO RUN, from the folder that CONTAINS the dawai folder:
      Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
      .\add-rag.ps1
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

# --- backend/app/rag/__init__.py
Write-ProjectFile 'backend/app/rag/__init__.py' ''

# --- backend/app/rag/cards.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiS25vd2xlZGdlIGNhcmRzOiBvbmUgbWFya2Rvd24gZmlsZSBwZXIgYWN0aXZlIGluZ3JlZGllbnQsIHJldmlld2VkIGJ5IGEg
cGhhcm1hY2lzdC4KCkZvcm1hdDogWUFNTCBmcm9udCBtYXR0ZXIgKyBgIyMgPGhlYWRpbmc+YCBzZWN0aW9ucyAoc2VlIGRhdGEv
a25vd2xlZGdlX2NhcmRzL190ZW1wbGF0ZS5tZCkuCkEgY2FyZCBpcyBpbmRleGVkIG9ubHkgaWYgaXQgaXMgcmV2aWV3ZWQgYW5k
IHBhc3NlcyB0aGUgY29udGVudCBwb2xpY3kuIEVycm9ycyBhcmUgY29sbGVjdGVkCnBlciBjYXJkIHNvIG9uZSBiYWQgY2FyZCBu
ZXZlciBzaWxlbnRseSBkaXNhcHBlYXJzLiIiIgoKaW1wb3J0IHJlCmZyb20gZGF0YWNsYXNzZXMgaW1wb3J0IGRhdGFjbGFzcywg
ZmllbGQKZnJvbSBwYXRobGliIGltcG9ydCBQYXRoCgppbXBvcnQgeWFtbAoKZnJvbSAuLmVuZ2luZXMudGV4dF9ub3JtIGltcG9y
dCBub3JtYWxpemUKZnJvbSAucG9saWN5IGltcG9ydCBjYW5vbmljYWxfc2VjdGlvbiwgaXNfZm9yYmlkZGVuX2hlYWRpbmcsIGxp
bnRfdGV4dAoKX0ZST05UID0gcmUuY29tcGlsZShyIlxBLS0tXHMqXG4oLio/KVxuLS0tXHMqXG4oLiopXFoiLCByZS5TKQpfTUFY
X0NIVU5LID0gNDIwCgoKQGRhdGFjbGFzcyhmcm96ZW49VHJ1ZSkKY2xhc3MgQ2h1bms6CiAgICBpZDogc3RyCiAgICBpbmdyZWRp
ZW50X2tleTogc3RyCiAgICBzZWN0aW9uOiBzdHIKICAgIHRleHQ6IHN0ciAgICAgICAgICAgICMgcGF0aWVudC1mYWNpbmcgdGV4
dCwgc2hvd24gYXMgaXMKICAgIHNlYXJjaF90ZXh0OiBzdHIgICAgICMgbm9ybWFsaXplZCB0ZXh0IHVzZWQgZm9yIGxleGljYWwg
KyBkZW5zZSBzZWFyY2gKICAgIHNvdXJjZV9uYW1lOiBzdHIKICAgIHJldmlld2VkX2J5OiBzdHIKICAgIHJldmlld2VkX2F0OiBz
dHIKCgpAZGF0YWNsYXNzCmNsYXNzIENhcmRMb2FkOgogICAgY2h1bmtzOiBsaXN0W0NodW5rXSA9IGZpZWxkKGRlZmF1bHRfZmFj
dG9yeT1saXN0KQogICAgZXJyb3JzOiBsaXN0W3N0cl0gPSBmaWVsZChkZWZhdWx0X2ZhY3Rvcnk9bGlzdCkKICAgIHNraXBwZWRf
dW5yZXZpZXdlZDogbGlzdFtzdHJdID0gZmllbGQoZGVmYXVsdF9mYWN0b3J5PWxpc3QpCgoKZGVmIF9zcGxpdF9wYXJhZ3JhcGhz
KGJvZHk6IHN0cikgLT4gbGlzdFtzdHJdOgogICAgcGFydHM6IGxpc3Rbc3RyXSA9IFtdCiAgICBmb3IgYmxvY2sgaW4gcmUuc3Bs
aXQociJcblxzKlxuIiwgYm9keS5zdHJpcCgpKToKICAgICAgICBsaW5lcyA9IFtsbi5zdHJpcCgpIGZvciBsbiBpbiBibG9jay5z
cGxpdGxpbmVzKCkgaWYgbG4uc3RyaXAoKV0KICAgICAgICBidWxsZXRzID0gW2xuLmxzdHJpcCgiLSrigKIgIikuc3RyaXAoKSBm
b3IgbG4gaW4gbGluZXMgaWYgcmUubWF0Y2gociJeWy0q4oCiXVxzKyIsIGxuKV0KICAgICAgICBwYXJ0cyArPSBidWxsZXRzIGlm
IGJ1bGxldHMgYW5kIGxlbihidWxsZXRzKSA9PSBsZW4obGluZXMpIGVsc2UgWyIgIi5qb2luKGxpbmVzKV0KICAgIG91dDogbGlz
dFtzdHJdID0gW10KICAgIGZvciBwIGluIHBhcnRzOgogICAgICAgIHdoaWxlIGxlbihwKSA+IF9NQVhfQ0hVTks6ICAjIHNwbGl0
IGxvbmcgcGFyYWdyYXBocyBhdCBhIHNlbnRlbmNlIGJvdW5kYXJ5CiAgICAgICAgICAgIGN1dCA9IG1heChwLnJmaW5kKCIuICIs
IDAsIF9NQVhfQ0hVTkspLCBwLnJmaW5kKCLYjCAiLCAwLCBfTUFYX0NIVU5LKSwgX01BWF9DSFVOSyAvLyAyKQogICAgICAgICAg
ICBvdXQuYXBwZW5kKHBbOiBjdXQgKyAxXS5zdHJpcCgpKQogICAgICAgICAgICBwID0gcFtjdXQgKyAxIDpdLnN0cmlwKCkKICAg
ICAgICBpZiBwOgogICAgICAgICAgICBvdXQuYXBwZW5kKHApCiAgICByZXR1cm4gb3V0CgoKZGVmIHBhcnNlX2NhcmQocGF0aDog
UGF0aCwgYWxsb3dfdW5yZXZpZXdlZDogYm9vbCA9IEZhbHNlKSAtPiB0dXBsZVtsaXN0W0NodW5rXSwgbGlzdFtzdHJdLCBib29s
XToKICAgICIiIlJldHVybnMgKGNodW5rcywgZXJyb3JzLCBza2lwcGVkX3VucmV2aWV3ZWQpLiIiIgogICAgbSA9IF9GUk9OVC5t
YXRjaChwYXRoLnJlYWRfdGV4dChlbmNvZGluZz0idXRmLTgtc2lnIikpCiAgICBpZiBub3QgbToKICAgICAgICByZXR1cm4gW10s
IFtmIntwYXRoLm5hbWV9OiBtaXNzaW5nIGZyb250IG1hdHRlciJdLCBGYWxzZQogICAgbWV0YSA9IHlhbWwuc2FmZV9sb2FkKG0u
Z3JvdXAoMSkpIG9yIHt9CiAgICBrZXkgPSBzdHIobWV0YS5nZXQoImFjdGl2ZV9pbmdyZWRpZW50X2tleSIpIG9yICIiKS5zdHJp
cCgpCiAgICByZXZpZXdlZF9ieSA9IHN0cihtZXRhLmdldCgicmV2aWV3ZWRfYnkiKSBvciAiIikuc3RyaXAoKQogICAgcmV2aWV3
ZWRfYXQgPSBzdHIobWV0YS5nZXQoInJldmlld2VkX2F0Iikgb3IgIiIpLnN0cmlwKCkKICAgIHNvdXJjZXMgPSBtZXRhLmdldCgi
c291cmNlcyIpIG9yIFtdCiAgICBlcnJvcnM6IGxpc3Rbc3RyXSA9IFtdCiAgICBpZiBub3Qga2V5OgogICAgICAgIGVycm9ycy5h
cHBlbmQoZiJ7cGF0aC5uYW1lfTogYWN0aXZlX2luZ3JlZGllbnRfa2V5IGlzIGVtcHR5IikKICAgIGlmIG5vdCBhbnkoaXNpbnN0
YW5jZShzLCBkaWN0KSBhbmQgcy5nZXQoIm5hbWUiKSBmb3IgcyBpbiBzb3VyY2VzKToKICAgICAgICBlcnJvcnMuYXBwZW5kKGYi
e3BhdGgubmFtZX06IGF0IGxlYXN0IG9uZSBzb3VyY2Ugd2l0aCBhIG5hbWUgaXMgcmVxdWlyZWQiKQogICAgaWYgbm90IChyZXZp
ZXdlZF9ieSBhbmQgcmV2aWV3ZWRfYXQpIGFuZCBub3QgYWxsb3dfdW5yZXZpZXdlZDoKICAgICAgICByZXR1cm4gW10sIGVycm9y
cywgVHJ1ZQogICAgaWYgZXJyb3JzOgogICAgICAgIHJldHVybiBbXSwgZXJyb3JzLCBGYWxzZQoKICAgIGNodW5rczogbGlzdFtD
aHVua10gPSBbXQogICAgc2VjdGlvbnMgPSByZS5zcGxpdChyIl4jI1xzKyguKz8pXHMqJCIsIG0uZ3JvdXAoMiksIGZsYWdzPXJl
Lk0pCiAgICAjIHNlY3Rpb25zID0gW3ByZWFtYmxlLCBoZWFkaW5nMSwgYm9keTEsIGhlYWRpbmcyLCBib2R5MiwgLi4uXQogICAg
Zm9yIGhlYWRpbmcsIGJvZHkgaW4gemlwKHNlY3Rpb25zWzE6OjJdLCBzZWN0aW9uc1syOjoyXSwgc3RyaWN0PVRydWUpOgogICAg
ICAgIHNpZCA9IGNhbm9uaWNhbF9zZWN0aW9uKGhlYWRpbmcpCiAgICAgICAgaWYgc2lkIGlzIE5vbmU6CiAgICAgICAgICAgIHdo
eSA9ICJmb3JiaWRkZW4gKGRvc2luZy9wcmVnbmFuY3kvY2hpbGRyZW4vaW50ZXJhY3Rpb25zIGFyZSBuZXZlciBpbmRleGVkKSIg
XAogICAgICAgICAgICAgICAgaWYgaXNfZm9yYmlkZGVuX2hlYWRpbmcoaGVhZGluZykgZWxzZSAidW5rbm93biBoZWFkaW5nIgog
ICAgICAgICAgICBlcnJvcnMuYXBwZW5kKGYie3BhdGgubmFtZX06IHNlY3Rpb24gJ3toZWFkaW5nfScgaXMge3doeX0iKQogICAg
ICAgICAgICBjb250aW51ZQogICAgICAgIGZvciBpLCBwYXJhIGluIGVudW1lcmF0ZShfc3BsaXRfcGFyYWdyYXBocyhib2R5KSk6
CiAgICAgICAgICAgIGJhZCA9IGxpbnRfdGV4dChwYXJhKQogICAgICAgICAgICBpZiBiYWQ6CiAgICAgICAgICAgICAgICBlcnJv
cnMuYXBwZW5kKGYie3BhdGgubmFtZX06IGRvc2UtbGlrZSB0ZXh0IGluICd7aGVhZGluZ30nOiB7YmFkWzozXX0iKQogICAgICAg
ICAgICAgICAgY29udGludWUKICAgICAgICAgICAgY2h1bmtzLmFwcGVuZChDaHVuaygKICAgICAgICAgICAgICAgIGlkPWYie2tl
eX06e3NpZH06e2l9IiwgaW5ncmVkaWVudF9rZXk9a2V5LCBzZWN0aW9uPXNpZCwgdGV4dD1wYXJhLAogICAgICAgICAgICAgICAg
c2VhcmNoX3RleHQ9bm9ybWFsaXplKHBhcmEpLCBzb3VyY2VfbmFtZT1zdHIoc291cmNlc1swXVsibmFtZSJdKSwKICAgICAgICAg
ICAgICAgIHJldmlld2VkX2J5PXJldmlld2VkX2J5IG9yICJVTlJFVklFV0VEIiwgcmV2aWV3ZWRfYXQ9cmV2aWV3ZWRfYXQgb3Ig
IiIsCiAgICAgICAgICAgICkpCiAgICBpZiBlcnJvcnM6ICAjIG9uZSB2aW9sYXRpb24gaW52YWxpZGF0ZXMgdGhlIHdob2xlIGNh
cmQ6IG5ldmVyIGluZGV4IGEgcGFydGx5LWJhZCBjYXJkCiAgICAgICAgcmV0dXJuIFtdLCBlcnJvcnMsIEZhbHNlCiAgICByZXR1
cm4gY2h1bmtzLCBbXSwgRmFsc2UKCgpkZWYgbG9hZF9jYXJkcyhjYXJkc19kaXI6IHN0ciB8IFBhdGgsIGFsbG93X3VucmV2aWV3
ZWQ6IGJvb2wgPSBGYWxzZSkgLT4gQ2FyZExvYWQ6CiAgICByZXN1bHQgPSBDYXJkTG9hZCgpCiAgICBiYXNlID0gUGF0aChjYXJk
c19kaXIpCiAgICBmb3IgcGF0aCBpbiBzb3J0ZWQoYmFzZS5nbG9iKCIqLm1kIikpIGlmIGJhc2UuZXhpc3RzKCkgZWxzZSBbXToK
ICAgICAgICBpZiBwYXRoLm5hbWUuc3RhcnRzd2l0aCgiXyIpOgogICAgICAgICAgICBjb250aW51ZQogICAgICAgIGNodW5rcywg
ZXJyb3JzLCBza2lwcGVkID0gcGFyc2VfY2FyZChwYXRoLCBhbGxvd191bnJldmlld2VkKQogICAgICAgIHJlc3VsdC5jaHVua3Mg
Kz0gY2h1bmtzCiAgICAgICAgcmVzdWx0LmVycm9ycyArPSBlcnJvcnMKICAgICAgICBpZiBza2lwcGVkOgogICAgICAgICAgICBy
ZXN1bHQuc2tpcHBlZF91bnJldmlld2VkLmFwcGVuZChwYXRoLm5hbWUpCiAgICByZXR1cm4gcmVzdWx0Cg==
'@
Write-ProjectFileB64 'backend/app/rag/cards.py' $b

# --- backend/app/rag/embedder.py
$c = @'
"""Embedders. The default HashingEmbedder is deterministic and offline: for tests and local
development only. Production uses SentenceTransformerEmbedder("BAAI/bge-m3") (self-hosted,
so no data leaves the machine). The store records which embedder built the index."""

import zlib
from typing import Protocol

import numpy as np

from ..engines.text_norm import normalize


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


class HashingEmbedder:
    """Character n-gram feature hashing. Captures spelling/word overlap, NOT meaning."""

    def __init__(self, dim: int = 1024) -> None:
        self.dim = dim
        self.name = f"hash-{dim}"

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for tok in normalize(text).split():
                padded = f"^{tok}$"
                for n in (3, 4):
                    for i in range(max(1, len(padded) - n + 1)):
                        gram = padded[i : i + n].encode("utf-8")
                        h = zlib.crc32(gram)
                        out[row, h % self.dim] += 1.0 if (h >> 31) & 1 else -1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(norms == 0, 1.0, norms)


class SentenceTransformerEmbedder:
    """pip install -r requirements-rag.txt  (downloads the model once)."""

    def __init__(self, model_name: str = "BAAI/bge-m3") -> None:
        from sentence_transformers import SentenceTransformer  # lazy: heavy dependency

        self._model = SentenceTransformer(model_name)
        self.name = model_name
        self.dim = int(self._model.get_sentence_embedding_dimension())

    def embed(self, texts: list[str]) -> np.ndarray:
        vecs = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)


def make_embedder(kind: str) -> Embedder:
    if kind == "hash":
        return HashingEmbedder()
    return SentenceTransformerEmbedder(kind if "/" in kind else "BAAI/bge-m3")
'@
Write-ProjectFile 'backend/app/rag/embedder.py' $c

# --- backend/app/rag/llm.py
$c = @'
"""Optional LLM composer. The model only RE-PHRASES verified facts; the verifier (numbers and
Latin names must come from the cited facts) and the extractive fallback in
chat.composer.build_answer decide what the patient sees. The model never receives the user's
health profile. Choose a provider only after the legal review (docs/DECISIONS.md, ADR-3)."""

import json
import re
from typing import Protocol

from ..chat.verifier import Fact, Sentence

SYSTEM_PROMPT = (
    "You rewrite medicine facts in simple Egyptian Arabic. Rules: use ONLY the provided facts; "
    "never add, infer or change any number, drug name or claim; never give doses, diagnoses or "
    "advice to start/stop treatment; every sentence must cite the ids of the facts it uses. "
    'Return JSON only: {"sentences":[{"text":"...","fact_ids":["id"]}]}'
)


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class LLMComposer:
    def __init__(self, client: LLMClient, max_sentences: int = 8) -> None:
        self.client, self.max_sentences = client, max_sentences

    def compose(self, facts: list[Fact]) -> list[Sentence]:
        payload = json.dumps([{"id": f.id, "text": f.text} for f in facts], ensure_ascii=False)
        raw = self.client.complete(SYSTEM_PROMPT, payload)
        raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
        data = json.loads(raw)
        out = [Sentence(text=str(s["text"]), fact_ids=tuple(str(x) for x in s["fact_ids"]))
               for s in data["sentences"][: self.max_sentences]]
        if not out:
            raise ValueError("empty composition")
        return out
'@
Write-ProjectFile 'backend/app/rag/llm.py' $c

# --- backend/app/rag/policy.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiUkFHIGNvbnRlbnQgcG9saWN5OiB3aGF0IG1heSBiZSBpbmRleGVkIGFuZCBhbnN3ZXJlZC4gU2VlIGRvY3MvU0FGRVRZLm1k
LgoKRG9zaW5nLCBwcmVnbmFuY3ksIGNoaWxkcmVuLCBpbnRlcmFjdGlvbnMgYW5kIG92ZXJkb3NlIGFyZSBORVZFUiBpbmRleGVk
OiB0aG9zZSBxdWVzdGlvbnMgYXJlCnJlZnVzZWQgYXQgdGhlIGlucHV0IGdhdGUgYW5kIHRoZSBsZWFmbGV0IGlzIHRoZSByZWZl
cmVuY2UuIENhcmRzIGFyZSBsaW50ZWQgc28gdGhhdCBubwpkb3NlLWxpa2UgdGV4dCBjYW4gZW50ZXIgdGhlIGluZGV4IGV2ZW4g
YnkgYWNjaWRlbnQuIiIiCgppbXBvcnQgcmUKCiMgY2Fub25pY2FsIHNlY3Rpb24gaWQgLT4gYWNjZXB0ZWQgaGVhZGluZ3MgKG5v
cm1hbGl6ZWQgbG93ZXItY2FzZSkKU0VDVElPTl9BTElBU0VTOiBkaWN0W3N0ciwgdHVwbGVbc3RyLCAuLi5dXSA9IHsKICAgICJ1
c2VzIjogKCJ3aGF0IGl0IGlzIHVzZWQgZm9yIiwgInVzZXMiLCAi2KfZhNin2LPYqtiu2K/Yp9mFIiwgItio2YrYs9iq2K7Yr9mF
INmB2Yog2KfZitmHIiwgItio2YrYs9iq2K7Yr9mFINmB2Yog2KXZitmHIiksCiAgICAiYXNrX2ZpcnN0IjogKCJ3aG8gc2hvdWxk
IGFzayBhIHBoYXJtYWNpc3QgZmlyc3QiLCAiYXNrIGEgcGhhcm1hY2lzdCBmaXJzdCIsCiAgICAgICAgICAgICAgICAgICLYp9iz
2KPZhCDYp9mE2LXZitiv2YTZiiDZgtio2YQiLCAi2YXZitmGINmK2LPYo9mEINin2YTYtdmK2K/ZhNmKINin2YTYo9mI2YQiKSwK
ICAgICJzaWRlX2VmZmVjdHMiOiAoImNvbW1vbiBzaWRlIGVmZmVjdHMiLCAic2lkZSBlZmZlY3RzIiwgItin2YTYo9i52LHYp9i2
INin2YTYrNin2YbYqNmK2KkiLAogICAgICAgICAgICAgICAgICAgICAi2KfZhNin2LnYsdin2LYg2KfZhNis2KfZhtio2YrYqSIp
LAogICAgImdlbmVyYWxfaW5zdHJ1Y3Rpb25zIjogKCJnZW5lcmFsIGluc3RydWN0aW9ucyIsICLYqti52YTZitmF2KfYqiDYudin
2YXYqSIpLAp9CkFMTE9XRURfU0VDVElPTlMgPSBmcm96ZW5zZXQoU0VDVElPTl9BTElBU0VTKQoKIyBIZWFkaW5ncyB0aGF0IGFy
ZSByZWNvZ25pc2VkIG9ubHkgdG8gYmUgcmVqZWN0ZWQgd2l0aCBhIGNsZWFyIG1lc3NhZ2UuCkZPUkJJRERFTl9IRUFESU5HUyA9
ICgiZG9zZSIsICJkb3NhZ2UiLCAicHJlZ25hbiIsICJicmVhc3RmZWVkIiwgImNoaWxkcmVuIiwgInBlZGlhdHJpYyIsCiAgICAg
ICAgICAgICAgICAgICAgICAiaW50ZXJhY3Rpb24iLCAib3ZlcmRvc2UiLCAi2KzYsdi52KkiLCAi2KfZhNis2LHYudipIiwgItit
2YXZhCIsICLYsdi22KfYudipIiwgItij2LfZgdin2YQiLAogICAgICAgICAgICAgICAgICAgICAgItiq2YHYp9i52YQiLCAi2KzY
sdi52Kkg2LLYp9im2K/YqSIpCgpfVU5JVFMgPSByIihtZ3xtY2d8wrVnfHVnfGd8Z218bWx8aXV8aVwudXx1bml0cz98dGFibGV0
cz98Y2Fwcz98Y2Fwc3VsZXM/fGRyb3BzP3xzYWNoZXRzP3xwdWZmcz98IiBcCiAgICAgICAgIHIi2YXYrNmFfNmF2YTYrNmFfNmF
2KzZhXzYrNmFfNis2LHYp9mFfNmF2YR82YjYrdiv2Kl82YjYrdiv2KfYqnzZgtix2LV82KPZgtix2KfYtXzYp9mC2LHYp9i1fNmD
2KjYs9mI2YTYqXzZg9io2LPZiNmE2KfYqnzZhtmC2LfYqXzZhtmC2Ld82YXZhNi52YLYqXzYrdio2Kl82K3YqNmI2KgpIgpET1NF
X1BBVFRFUk5TID0gWwogICAgcmUuY29tcGlsZShyZiJcZCsoPzpbLixdXGQrKT9ccyp7X1VOSVRTfVxiIiwgcmUuSSksICAgICAg
ICAgICAgICAgICAgICAgICAjIDUwMCBtZywgNSDZhdmECiAgICByZS5jb21waWxlKHIiXGIob25jZXx0d2ljZXx0aHJlZSB0aW1l
c3xcZCtccyp0aW1lcylccysoYVxzKyk/KGRheXxkYWlseSlcYiIsIHJlLkkpLAogICAgcmUuY29tcGlsZShyImV2ZXJ5XHMrXGQr
XHMqKGhvdXJzP3xocnM/KSIsIHJlLkkpLAogICAgcmUuY29tcGlsZShyIijZhdix2Kl82YXYsdiq2YrZhnzZhdix2KfYqnxcZCtc
cyrZhdix2KfYqj8pXHMqKNmB2Yp82KgpP1xzKijYp9mEKT/ZitmI2YUiKSwKICAgIHJlLmNvbXBpbGUociLZg9mEXHMqXGQrXHMq
KNiz2KfYudipfNiz2KfYudin2KopIiksCiAgICByZS5jb21waWxlKHIiXGQrXHMqKOKAk3wtfHRvfNin2YTZiXzYpdmE2YkpXHMq
XGQrXHMqIiArIF9VTklUUywgcmUuSSksCl0KCgpkZWYgY2Fub25pY2FsX3NlY3Rpb24oaGVhZGluZzogc3RyKSAtPiBzdHIgfCBO
b25lOgogICAgaCA9IGhlYWRpbmcuc3RyaXAoKS5sb3dlcigpCiAgICBmb3Igc2lkLCBhbGlhc2VzIGluIFNFQ1RJT05fQUxJQVNF
Uy5pdGVtcygpOgogICAgICAgIGlmIGggaW4gKGEubG93ZXIoKSBmb3IgYSBpbiBhbGlhc2VzKToKICAgICAgICAgICAgcmV0dXJu
IHNpZAogICAgcmV0dXJuIE5vbmUKCgpkZWYgaXNfZm9yYmlkZGVuX2hlYWRpbmcoaGVhZGluZzogc3RyKSAtPiBib29sOgogICAg
aCA9IGhlYWRpbmcuc3RyaXAoKS5sb3dlcigpCiAgICByZXR1cm4gYW55KGYgaW4gaCBmb3IgZiBpbiBGT1JCSURERU5fSEVBRElO
R1MpCgoKZGVmIGxpbnRfdGV4dCh0ZXh0OiBzdHIpIC0+IGxpc3Rbc3RyXToKICAgICIiIlJldHVybiB0aGUgZG9zZS1saWtlIGZy
YWdtZW50cyBmb3VuZCBpbiB0ZXh0IChlbXB0eSBsaXN0ID0gY2xlYW4pLiIiIgogICAgZm91bmQ6IGxpc3Rbc3RyXSA9IFtdCiAg
ICBmb3IgcGF0IGluIERPU0VfUEFUVEVSTlM6CiAgICAgICAgZm91bmQgKz0gW20uZ3JvdXAoMCkgZm9yIG0gaW4gcGF0LmZpbmRp
dGVyKHRleHQpXQogICAgcmV0dXJuIGZvdW5kCg==
'@
Write-ProjectFileB64 'backend/app/rag/policy.py' $b

# --- backend/app/rag/retriever.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiSHlicmlkIHJldHJpZXZhbCwgYWx3YXlzIFNDT1BFRCB0byB0aGUgaW5ncmVkaWVudHMgb2YgdGhlIHJlc29sdmVkIGRydWcu
CgpTY29waW5nIGlzIHRoZSBtYWluIGFudGktaGFsbHVjaW5hdGlvbiBjb250cm9sOiBhIHF1ZXN0aW9uIGFib3V0IGRydWcgQSBj
YW4gbmV2ZXIgcmV0cmlldmUgdGV4dAphYm91dCBkcnVnIEIuIExleGljYWwgKEJNMjUpICsgZGVuc2UgcmVzdWx0cyBhcmUgZnVz
ZWQgd2l0aCBSZWNpcHJvY2FsIFJhbmsgRnVzaW9uLCB0aGVuIGFuCm9wdGlvbmFsIHJlcmFua2VyIGNhbiByZW9yZGVyLiBObyBz
Y29wZSAtPiBubyByZXN1bHRzLiBXZWFrIGV2aWRlbmNlIC0+IG5vIHJlc3VsdHMuIiIiCgpmcm9tIGRhdGFjbGFzc2VzIGltcG9y
dCBkYXRhY2xhc3MKCmZyb20gLi5lbmdpbmVzLnRleHRfbm9ybSBpbXBvcnQgbm9ybWFsaXplCmZyb20gLmVtYmVkZGVyIGltcG9y
dCBFbWJlZGRlcgpmcm9tIC5zdG9yZSBpbXBvcnQgU3FsaXRlU3RvcmUKCl9TVE9QID0gewogICAgItmF2KciLCAi2YXYp9mH2Ygi
LCAi2YfZiCIsICLZh9mKIiwgItmB2YoiLCAi2YXZhiIsICLYudmE2YoiLCAi2LnZhiIsICLYr9mHIiwgItiv2KciLCAi2K/ZiiIs
ICLYp9mK2YciLCAi2KfZiiIsICLZh9mEIiwgItmE2YgiLAogICAgItmF2LkiLCAi2KfZiCIsICLZiCIsICLYp9mGIiwgItmD2KfZ
hiIsICLYp9mE2K/ZiNinIiwgItiv2YjYpyIsICJ0aGUiLCAiYSIsICJhbiIsICJpcyIsICJvZiIsICJ0byIsICJmb3IiLCAiYW5k
IiwKICAgICJvciIsICJ3aGF0IiwgImRvZXMiLCAiZG8iLCAiY2FuIiwgImkiLCAiaXQiLCAidGhpcyIsICJ0aGF0IiwgIndpdGgi
LAp9CgoKQGRhdGFjbGFzcwpjbGFzcyBIaXQ6CiAgICBpZDogc3RyCiAgICBpbmdyZWRpZW50X2tleTogc3RyCiAgICBzZWN0aW9u
OiBzdHIKICAgIHRleHQ6IHN0cgogICAgc291cmNlX25hbWU6IHN0cgogICAgcmV2aWV3ZWRfYnk6IHN0cgogICAgcmV2aWV3ZWRf
YXQ6IHN0cgogICAgc2NvcmU6IGZsb2F0CiAgICBkZW5zZTogZmxvYXQgfCBOb25lCgoKQGRhdGFjbGFzcwpjbGFzcyBSZXRyaWV2
ZXJDb25maWc6CiAgICBrOiBpbnQgPSA0CiAgICBjYW5kaWRhdGVzOiBpbnQgPSAxMgogICAgcnJmX2s6IGludCA9IDYwCiAgICBt
aW5fZGVuc2U6IGZsb2F0ID0gMC4zNSAgICMgdHVuZSBwZXIgZW1iZWRkZXIgd2l0aCB0aGUgZ29sZGVuIHNldCAodGVzdHMvZml4
dHVyZXMvcmFnKQoKCmNsYXNzIEh5YnJpZFJldHJpZXZlcjoKICAgIGRlZiBfX2luaXRfXyhzZWxmLCBzdG9yZTogU3FsaXRlU3Rv
cmUsIGVtYmVkZGVyOiBFbWJlZGRlciwgY29uZmlnOiBSZXRyaWV2ZXJDb25maWcgfCBOb25lID0gTm9uZSwKICAgICAgICAgICAg
ICAgICByZXJhbmtlcj1Ob25lKSAtPiBOb25lOgogICAgICAgIHNlbGYuc3RvcmUsIHNlbGYuZW1iZWRkZXIsIHNlbGYuY2ZnLCBz
ZWxmLnJlcmFua2VyID0gc3RvcmUsIGVtYmVkZGVyLCBjb25maWcgb3IgUmV0cmlldmVyQ29uZmlnKCksIHJlcmFua2VyCgogICAg
QHN0YXRpY21ldGhvZAogICAgZGVmIF9tYXRjaF9leHByKHF1ZXJ5OiBzdHIpIC0+IHN0cjoKICAgICAgICB0b2tzID0gW3QgZm9y
IHQgaW4gbm9ybWFsaXplKHF1ZXJ5KS5zcGxpdCgpIGlmIHQgbm90IGluIF9TVE9QIGFuZCBsZW4odCkgPiAxXQogICAgICAgIHJl
dHVybiAiIE9SICIuam9pbihmJyJ7dH0iJyBmb3IgdCBpbiBkaWN0LmZyb21rZXlzKHRva3MpKQoKICAgIGRlZiBzY29wZV9hdmFp
bGFibGUoc2VsZiwgaW5ncmVkaWVudHM6IGxpc3Rbc3RyXSkgLT4gbGlzdFtzdHJdOgogICAgICAgIGhhdmUgPSBzZWxmLnN0b3Jl
LmluZ3JlZGllbnRzKCkKICAgICAgICByZXR1cm4gW2kgZm9yIGkgaW4gaW5ncmVkaWVudHMgaWYgaSBpbiBoYXZlXQoKICAgIGRl
ZiBzZWN0aW9uX2NodW5rcyhzZWxmLCBpbmdyZWRpZW50czogbGlzdFtzdHJdLCBzZWN0aW9uczogbGlzdFtzdHJdLCBsaW1pdDog
aW50ID0gNikgLT4gbGlzdFtIaXRdOgogICAgICAgICIiIkRldGVybWluaXN0aWMgZmV0Y2ggKG5vIHNlYXJjaCkgZm9yIGEga25v
d24gc2VjdGlvbiBzdWNoIGFzICd1c2VzJy4iIiIKICAgICAgICBpbmcgPSBzZWxmLnNjb3BlX2F2YWlsYWJsZShpbmdyZWRpZW50
cykKICAgICAgICBpZiBub3QgaW5nOgogICAgICAgICAgICByZXR1cm4gW10KICAgICAgICByZXR1cm4gW3NlbGYuX2hpdChyLCAx
LjAsIE5vbmUpIGZvciByIGluIHNlbGYuc3RvcmUuYnlfc2NvcGUoaW5nLCBzZWN0aW9ucywgbGltaXQpXQoKICAgIGRlZiByZXRy
aWV2ZShzZWxmLCBxdWVyeTogc3RyLCBpbmdyZWRpZW50czogbGlzdFtzdHJdLCBzZWN0aW9uczogbGlzdFtzdHJdIHwgTm9uZSA9
IE5vbmUpIC0+IGxpc3RbSGl0XToKICAgICAgICBpbmcgPSBzZWxmLnNjb3BlX2F2YWlsYWJsZShpbmdyZWRpZW50cykKICAgICAg
ICBpZiBub3QgaW5nOgogICAgICAgICAgICByZXR1cm4gW10KICAgICAgICBjZmcgPSBzZWxmLmNmZwogICAgICAgIGxleCA9IHNl
bGYuc3RvcmUubGV4aWNhbChzZWxmLl9tYXRjaF9leHByKHF1ZXJ5KSwgaW5nLCBzZWN0aW9ucywgY2ZnLmNhbmRpZGF0ZXMpCiAg
ICAgICAgZGVuc2UgPSBzZWxmLnN0b3JlLmRlbnNlKHNlbGYuZW1iZWRkZXIuZW1iZWQoW3F1ZXJ5XSlbMF0sIGluZywgc2VjdGlv
bnMsIGNmZy5jYW5kaWRhdGVzKQogICAgICAgIGRlbnNlX29rID0gWyhyLCBzKSBmb3IgciwgcyBpbiBkZW5zZSBpZiBzID49IGNm
Zy5taW5fZGVuc2VdCgogICAgICAgIHNjb3JlczogZGljdFtzdHIsIGZsb2F0XSA9IHt9CiAgICAgICAgcm93czogZGljdFtzdHIs
IG9iamVjdF0gPSB7fQogICAgICAgIGRzaW06IGRpY3Rbc3RyLCBmbG9hdF0gPSB7fQogICAgICAgIGZvciByYW5rLCByIGluIGVu
dW1lcmF0ZShsZXgpOgogICAgICAgICAgICBzY29yZXNbclsiaWQiXV0gPSBzY29yZXMuZ2V0KHJbImlkIl0sIDAuMCkgKyAxLjAg
LyAoY2ZnLnJyZl9rICsgcmFuayArIDEpCiAgICAgICAgICAgIHJvd3NbclsiaWQiXV0gPSByCiAgICAgICAgZm9yIHJhbmssIChy
LCBzKSBpbiBlbnVtZXJhdGUoZGVuc2Vfb2spOgogICAgICAgICAgICBzY29yZXNbclsiaWQiXV0gPSBzY29yZXMuZ2V0KHJbImlk
Il0sIDAuMCkgKyAxLjAgLyAoY2ZnLnJyZl9rICsgcmFuayArIDEpCiAgICAgICAgICAgIHJvd3NbclsiaWQiXV0sIGRzaW1bclsi
aWQiXV0gPSByLCBzCiAgICAgICAgcmFua2VkID0gc29ydGVkKHNjb3Jlcywga2V5PWxhbWJkYSBpOiAtc2NvcmVzW2ldKQogICAg
ICAgIGhpdHMgPSBbc2VsZi5faGl0KHJvd3NbaV0sIHNjb3Jlc1tpXSwgZHNpbS5nZXQoaSkpIGZvciBpIGluIHJhbmtlZF0KICAg
ICAgICBpZiBzZWxmLnJlcmFua2VyIGlzIG5vdCBOb25lIGFuZCBoaXRzOgogICAgICAgICAgICBoaXRzID0gc2VsZi5yZXJhbmtl
ci5yZXJhbmsocXVlcnksIGhpdHMpCiAgICAgICAgcmV0dXJuIGhpdHNbOiBjZmcua10KCiAgICBAc3RhdGljbWV0aG9kCiAgICBk
ZWYgX2hpdChyLCBzY29yZTogZmxvYXQsIGRlbnNlOiBmbG9hdCB8IE5vbmUpIC0+IEhpdDoKICAgICAgICByZXR1cm4gSGl0KHJb
ImlkIl0sIHJbImluZ3JlZGllbnRfa2V5Il0sIHJbInNlY3Rpb24iXSwgclsidGV4dCJdLCByWyJzb3VyY2VfbmFtZSJdLAogICAg
ICAgICAgICAgICAgICAgclsicmV2aWV3ZWRfYnkiXSwgclsicmV2aWV3ZWRfYXQiXSwgc2NvcmUsIGRlbnNlKQo=
'@
Write-ProjectFileB64 'backend/app/rag/retriever.py' $b

# --- backend/app/rag/service.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiVHVybnMgcmV0cmlldmFsIHJlc3VsdHMgaW50byB2ZXJpZmllZCBGYWN0cyBmb3IgdGhlIGNoYXQgcGlwZWxpbmUuIiIiCgpp
bXBvcnQgcmUKZnJvbSBkYXRhY2xhc3NlcyBpbXBvcnQgZGF0YWNsYXNzCgpmcm9tIC4uY2hhdC52ZXJpZmllciBpbXBvcnQgRmFj
dApmcm9tIC4uZW5naW5lcy50ZXh0X25vcm0gaW1wb3J0IG5vcm1hbGl6ZQpmcm9tIC4uc2NoZW1hcyBpbXBvcnQgU291cmNlUmVm
CmZyb20gLnJldHJpZXZlciBpbXBvcnQgSGl0LCBIeWJyaWRSZXRyaWV2ZXIKClNFQ1RJT05fQVIgPSB7CiAgICAidXNlcyI6ICLY
p9mE2KfYs9iq2K7Yr9in2YUiLCAiYXNrX2ZpcnN0IjogItin2LPYo9mEINin2YTYtdmK2K/ZhNmKINij2YjZhNinINmE2YgiLCAi
c2lkZV9lZmZlY3RzIjogItin2YTYo9i52LHYp9i2INin2YTYrNin2YbYqNmK2Kkg2KfZhNi02KfYpti52KkiLAogICAgImdlbmVy
YWxfaW5zdHJ1Y3Rpb25zIjogItiq2LnZhNmK2YXYp9iqINi52KfZhdipIiwKfQpOT1RfQVZBSUxBQkxFID0gItin2YTZhdi52YTZ
iNmF2Kkg2K/ZiiDZhdi0INmF2KrYp9it2Kkg2LnZhtiv2YbYpyDYrdin2YTZitinLiDYsdin2KzYuSDYp9mE2YbYtNix2Kkg2KfZ
hNiv2KfYrtmE2YrYqSDYo9mIINin2LPYo9mEINin2YTYtdmK2K/ZhNmKLiIKCl9TVUJJTlRFTlRTOiBsaXN0W3R1cGxlW3N0ciwg
cmUuUGF0dGVybl1dID0gWwogICAgKCJzaWRlX2VmZmVjdHMiLCByZS5jb21waWxlKHIi2KfYudix2KfYtiAo2KfZhCk/2KzYp9mG
2KjZitmHfNmF2LbYp9i52YHYp9iqfNin2KvYp9ixICjYp9mEKT/YrNin2YbYqNmK2Yd8c2lkZSBlZmZlY3QiKSksCiAgICAoImFz
a19maXJzdCIsIHJlLmNvbXBpbGUociLZhdmI2KfZhti5fNmF2YrYtdit2LR82YXZhdmG2YjYuXzZhdit2KrYp9isINin2LPYp9mE
fNmF2YrZhiAo2YTYp9iy2YV82YrYs9in2YQpfGNvbnRyYWluZGljfHdobyBzaG91bGR8YXZvaWQiKSksCiAgICAoImdlbmVyYWxf
aW5zdHJ1Y3Rpb25zIiwgcmUuY29tcGlsZSgKICAgICAgICByItin2LLYp9mKICjYp9iu2K982KfYs9iq2K7Yr9mFfNin2KrZhtin
2YjZhCl82YXYuSDYp9mE2KfZg9mEfNmC2KjZhCDYp9mE2KfZg9mEfNio2LnYryDYp9mE2KfZg9mEfGhvdyAodG8gKT90YWtlfHdp
dGggZm9vZCIpKSwKICAgICgidXNlcyIsIHJlLmNvbXBpbGUociLYqNmK2LPYqtiu2K/ZhXzYp9iz2KrYrtiv2KfZhXzYqNmK2LnZ
hdmEINin2YrZh3zYqNmK2LnYp9mE2Kx82YTYp9mK2Yd8dXNlZCBmb3J8d2hhdCBpcyAuKiBmb3J8d2hhdCBkb2VzIC4qIGRvIikp
LApdCgoKZGVmIGRldGVjdF9zZWN0aW9uKHRleHQ6IHN0cikgLT4gc3RyIHwgTm9uZToKICAgIHQgPSBub3JtYWxpemUodGV4dCwg
c3RyaXBfZGVmaW5pdGVfYXJ0aWNsZT1GYWxzZSkKICAgIGZvciBzZWN0aW9uLCBwYXQgaW4gX1NVQklOVEVOVFM6CiAgICAgICAg
aWYgcGF0LnNlYXJjaCh0KToKICAgICAgICAgICAgcmV0dXJuIHNlY3Rpb24KICAgIHJldHVybiBOb25lCgoKQGRhdGFjbGFzcwpj
bGFzcyBSYWdSZXN1bHQ6CiAgICBmYWN0czogbGlzdFtGYWN0XQogICAgc291cmNlczogbGlzdFtTb3VyY2VSZWZdCiAgICBmb3Vu
ZDogYm9vbAoKCmRlZiByYWdfZmFjdHMocmV0cmlldmVyOiBIeWJyaWRSZXRyaWV2ZXIgfCBOb25lLCBpbmdyZWRpZW50czogbGlz
dFtzdHJdLCBxdWVzdGlvbjogc3RyLAogICAgICAgICAgICAgIHNlY3Rpb246IHN0ciB8IE5vbmUpIC0+IFJhZ1Jlc3VsdDoKICAg
IGlmIHJldHJpZXZlciBpcyBOb25lIG9yIG5vdCBpbmdyZWRpZW50czoKICAgICAgICByZXR1cm4gUmFnUmVzdWx0KFtdLCBbXSwg
RmFsc2UpCiAgICBoaXRzOiBsaXN0W0hpdF0KICAgIGlmIHNlY3Rpb24gaXMgbm90IE5vbmU6CiAgICAgICAgaGl0cyA9IHJldHJp
ZXZlci5zZWN0aW9uX2NodW5rcyhpbmdyZWRpZW50cywgW3NlY3Rpb25dKQogICAgZWxzZToKICAgICAgICBoaXRzID0gcmV0cmll
dmVyLnJldHJpZXZlKHF1ZXN0aW9uLCBpbmdyZWRpZW50cykKICAgIGlmIG5vdCBoaXRzOgogICAgICAgIHJldHVybiBSYWdSZXN1
bHQoW10sIFtdLCBGYWxzZSkKICAgIGZhY3RzOiBsaXN0W0ZhY3RdID0gW10KICAgIHNvdXJjZXM6IGRpY3RbdHVwbGVbc3RyLCBz
dHIsIHN0cl0sIFNvdXJjZVJlZl0gPSB7fQogICAgbXVsdGkgPSBsZW4oe2guaW5ncmVkaWVudF9rZXkgZm9yIGggaW4gaGl0c30p
ID4gMQogICAgZm9yIGksIGggaW4gZW51bWVyYXRlKGhpdHMpOgogICAgICAgIGxhYmVsID0gU0VDVElPTl9BUi5nZXQoaC5zZWN0
aW9uLCBoLnNlY3Rpb24pCiAgICAgICAgcHJlZml4ID0gZiJ7aC5pbmdyZWRpZW50X2tleX0gLSB7bGFiZWx9OiAiIGlmIG11bHRp
IGVsc2UgZiJ7bGFiZWx9OiAiCiAgICAgICAgZmFjdHMuYXBwZW5kKEZhY3QoZiJyYWd7aX0iLCBwcmVmaXggKyBoLnRleHQpKQog
ICAgICAgIHNvdXJjZXNbKGguc291cmNlX25hbWUsIGgucmV2aWV3ZWRfYnksIGgucmV2aWV3ZWRfYXQpXSA9IFNvdXJjZVJlZigK
ICAgICAgICAgICAgbmFtZT1oLnNvdXJjZV9uYW1lLCByZXZpZXdlZF9ieT1oLnJldmlld2VkX2J5LCByZXZpZXdlZF9hdD1oLnJl
dmlld2VkX2F0KQogICAgcmV0dXJuIFJhZ1Jlc3VsdChmYWN0cywgbGlzdChzb3VyY2VzLnZhbHVlcygpKSwgVHJ1ZSkK
'@
Write-ProjectFileB64 'backend/app/rag/service.py' $b

# --- backend/app/rag/store.py
$c = @'
"""SQLite hybrid store (FTS5 for lexical + float32 vectors for dense). Fine for thousands of
chunks (knowledge cards). For a larger corpus swap in a pgvector implementation behind the
same methods."""

import sqlite3
from pathlib import Path

import numpy as np

from .cards import Chunk

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS chunks (
  rowid INTEGER PRIMARY KEY, id TEXT UNIQUE, ingredient_key TEXT, section TEXT, text TEXT,
  source_name TEXT, reviewed_by TEXT, reviewed_at TEXT, vector BLOB);
CREATE INDEX IF NOT EXISTS chunks_ing ON chunks(ingredient_key);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  search_text, tokenize='unicode61 remove_diacritics 2');
"""


def _in_clause(values: list[str] | None, col: str) -> tuple[str, list[str]]:
    if not values:
        return "", []
    return f" AND {col} IN ({','.join('?' * len(values))})", list(values)


class SqliteStore:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)

    def reset(self, embedder_name: str, dim: int) -> None:
        self.conn.executescript("DELETE FROM chunks; DELETE FROM chunks_fts; DELETE FROM meta;")
        self.conn.executemany("INSERT INTO meta VALUES (?, ?)",
                              [("embedder", embedder_name), ("dim", str(dim))])
        self.conn.commit()

    def meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        for ch, vec in zip(chunks, vectors, strict=True):
            cur = self.conn.execute(
                "INSERT INTO chunks (id, ingredient_key, section, text, source_name, reviewed_by,"
                " reviewed_at, vector) VALUES (?,?,?,?,?,?,?,?)",
                (ch.id, ch.ingredient_key, ch.section, ch.text, ch.source_name, ch.reviewed_by,
                 ch.reviewed_at, np.asarray(vec, dtype=np.float32).tobytes()))
            self.conn.execute("INSERT INTO chunks_fts(rowid, search_text) VALUES (?, ?)",
                              (cur.lastrowid, ch.search_text))
        self.conn.commit()

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def ingredients(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT DISTINCT ingredient_key FROM chunks")}

    def by_scope(self, ingredients: list[str], sections: list[str] | None, limit: int) -> list[sqlite3.Row]:
        sec_sql, sec_args = _in_clause(sections, "section")
        ing_sql, ing_args = _in_clause(ingredients, "ingredient_key")
        sql = f"SELECT * FROM chunks WHERE 1=1{ing_sql}{sec_sql} ORDER BY ingredient_key, section, rowid LIMIT ?"
        return self.conn.execute(sql, [*ing_args, *sec_args, limit]).fetchall()

    def lexical(self, match: str, ingredients: list[str], sections: list[str] | None,
                limit: int) -> list[sqlite3.Row]:
        if not match:
            return []
        sec_sql, sec_args = _in_clause(sections, "c.section")
        ing_sql, ing_args = _in_clause(ingredients, "c.ingredient_key")
        sql = ("SELECT c.* FROM chunks_fts f JOIN chunks c ON c.rowid = f.rowid "
               f"WHERE chunks_fts MATCH ?{ing_sql}{sec_sql} ORDER BY bm25(chunks_fts) LIMIT ?")
        return self.conn.execute(sql, [match, *ing_args, *sec_args, limit]).fetchall()

    def dense(self, query_vec: np.ndarray, ingredients: list[str], sections: list[str] | None,
              limit: int) -> list[tuple[sqlite3.Row, float]]:
        rows = self.by_scope(ingredients, sections, 100000)
        if not rows:
            return []
        mat = np.vstack([np.frombuffer(r["vector"], dtype=np.float32) for r in rows])
        sims = mat @ np.asarray(query_vec, dtype=np.float32)
        order = np.argsort(-sims)[:limit]
        return [(rows[i], float(sims[i])) for i in order]
'@
Write-ProjectFile 'backend/app/rag/store.py' $c

# --- backend/requirements-rag.txt
$c = @'
# Optional, heavy: real embeddings for production (self-hosted, no data leaves the server).
-r requirements.txt
sentence-transformers>=3.0
'@
Write-ProjectFile 'backend/requirements-rag.txt' $c

# --- backend/scripts/build_index.py
$c = @'
"""Build the RAG index from reviewed knowledge cards.

  python -m scripts.build_index --cards ../data/knowledge_cards --out rag.db --embedder hash

Exit code 1 if any card is invalid (dose-like text, forbidden/unknown headings, missing source...),
so CI fails instead of silently indexing less. Unreviewed cards are skipped unless
--allow-unreviewed (development only; the index is then marked and refused in production)."""

import argparse
import sys
from pathlib import Path

from app.rag.cards import load_cards
from app.rag.embedder import make_embedder
from app.rag.store import SqliteStore


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", type=Path, default=Path("../data/knowledge_cards"))
    ap.add_argument("--out", type=Path, default=Path("rag.db"))
    ap.add_argument("--embedder", default="hash", help='"hash" (dev) or a model name, e.g. BAAI/bge-m3')
    ap.add_argument("--allow-unreviewed", action="store_true")
    args = ap.parse_args()

    loaded = load_cards(args.cards, allow_unreviewed=args.allow_unreviewed)
    for e in loaded.errors:
        print("ERROR:", e)
    for n in loaded.skipped_unreviewed:
        print("skipped (not reviewed):", n)

    embedder = make_embedder(args.embedder)
    store = SqliteStore(args.out)
    store.reset(embedder.name, embedder.dim)
    if loaded.chunks:
        store.add(loaded.chunks, embedder.embed([c.search_text for c in loaded.chunks]))
    unreviewed = args.allow_unreviewed and any(c.reviewed_by == "UNREVIEWED" for c in loaded.chunks)
    store.conn.execute("INSERT OR REPLACE INTO meta VALUES ('has_unreviewed', ?)", ("1" if unreviewed else "0",))
    store.conn.commit()
    print(f"indexed {store.count()} chunks for {len(store.ingredients())} ingredients "
          f"with {embedder.name} -> {args.out}")
    return 1 if loaded.errors else 0


if __name__ == "__main__":
    sys.exit(main())
'@
Write-ProjectFile 'backend/scripts/build_index.py' $c

# --- backend/tests/fixtures/cards/bad_dose.md
# (contains Arabic: embedded as base64)
$b = @'
LS0tCmFjdGl2ZV9pbmdyZWRpZW50X2tleTogaW5ncmVkaWVudF9kb3NlCnNvdXJjZXM6CiAgLSBuYW1lOiAiVEVTVCBGSVhUVVJF
IgpyZXZpZXdlZF9ieTogdGVzdApyZXZpZXdlZF9hdDogIjIwMjYtMDEtMDEiCi0tLQojIyBXaGF0IGl0IGlzIHVzZWQgZm9yCtmF
2KfYr9ipINiq2KzYsdmK2KjZitipINio2KrYs9iq2K7Yr9mFINmE2K3Yp9is2Kkg2KjYs9mK2LfYqS4KCiMjIEdlbmVyYWwgaW5z
dHJ1Y3Rpb25zCtmK2KfYrtivINin2YTZhdix2YrYtiA1MDAgbWcg2YXYsdiq2YrZhiDZgdmKINin2YTZitmI2YUuCg==
'@
Write-ProjectFileB64 'backend/tests/fixtures/cards/bad_dose.md' $b

# --- backend/tests/fixtures/cards/bad_heading.md
# (contains Arabic: embedded as base64)
$b = @'
LS0tCmFjdGl2ZV9pbmdyZWRpZW50X2tleTogaW5ncmVkaWVudF9oZWFkaW5nCnNvdXJjZXM6CiAgLSBuYW1lOiAiVEVTVCBGSVhU
VVJFIgpyZXZpZXdlZF9ieTogdGVzdApyZXZpZXdlZF9hdDogIjIwMjYtMDEtMDEiCi0tLQojIyBEb3NhZ2UK2YbYtSDYqtis2LHZ
itio2YouCg==
'@
Write-ProjectFileB64 'backend/tests/fixtures/cards/bad_heading.md' $b

# --- backend/tests/fixtures/cards/ingredient_x.md
# (contains Arabic: embedded as base64)
$b = @'
LS0tCmFjdGl2ZV9pbmdyZWRpZW50X2tleTogaW5ncmVkaWVudF94Cmxhbmd1YWdlOiBhcgpzb3VyY2VzOgogIC0gbmFtZTogIlRF
U1QgRklYVFVSRSIKICAgIHVybDogIiIKICAgIHJldHJpZXZlZF9hdDogIjIwMjYtMDEtMDEiCnJldmlld2VkX2J5OiB0ZXN0CnJl
dmlld2VkX2F0OiAiMjAyNi0wMS0wMSIKLS0tCiMjIFdoYXQgaXQgaXMgdXNlZCBmb3IK2YXYp9iv2Kkg2KrYrNix2YrYqNmK2Kkg
2KjYqtiz2KrYrtiv2YUg2YTYqtiu2YHZitmBINi12K/Yp9i5INiq2KzYsdmK2KjZiiDYqNiz2YrYty4KCiMjIENvbW1vbiBzaWRl
IGVmZmVjdHMKLSDYutir2YrYp9mGINiu2YHZitmBINmB2Yog2KjYudi2INin2YTYrdin2YTYp9iqLgotINi32YHYrSDYrNmE2K/Z
iiDZhtin2K/YsS4KCiMjIFdobyBzaG91bGQgYXNrIGEgcGhhcm1hY2lzdCBmaXJzdAotINin2YTZhNmKINi52YbYr9mHINit2LPY
p9iz2YrYqSDZhdmGINin2YTZhdin2K/YqSDYp9mE2KrYrNix2YrYqNmK2KkuCi0g2KfZhNmE2Yog2LnZhtiv2Ycg2YXYtNin2YPZ
hCDZgdmKINin2YTZhdi52K/YqS4KCiMjIEdlbmVyYWwgaW5zdHJ1Y3Rpb25zCtmK2YHYttmEINin2KjYqtmE2KfYuSDYp9mE2YLY
sdi1INmD2KfZhdmEINmF2Lkg2KfZhNmF2KfYoSDYqNi52K8g2KfZhNij2YPZhC4K
'@
Write-ProjectFileB64 'backend/tests/fixtures/cards/ingredient_x.md' $b

# --- backend/tests/fixtures/cards/ingredient_y.md
# (contains Arabic: embedded as base64)
$b = @'
LS0tCmFjdGl2ZV9pbmdyZWRpZW50X2tleTogaW5ncmVkaWVudF95Cmxhbmd1YWdlOiBhcgpzb3VyY2VzOgogIC0gbmFtZTogIlRF
U1QgRklYVFVSRSIKICAgIHVybDogIiIKICAgIHJldHJpZXZlZF9hdDogIjIwMjYtMDEtMDEiCnJldmlld2VkX2J5OiB0ZXN0CnJl
dmlld2VkX2F0OiAiMjAyNi0wMS0wMSIKLS0tCiMjIFdoYXQgaXQgaXMgdXNlZCBmb3IK2YXYp9iv2Kkg2KrYp9mG2YrYqSDYqNiq
2LPYqtiu2K/ZhSDZhNi52YTYp9isINix2LTYrSDYqtis2LHZitio2Yog2YjYs9i52KfZhCDYrtmB2YrZgS4KCiMjIENvbW1vbiBz
aWRlIGVmZmVjdHMK2YbYudin2LMg2YjYp9i22K0g2YjYrNmB2KfZgSDZgdmKINin2YTZgdmFLgo=
'@
Write-ProjectFileB64 'backend/tests/fixtures/cards/ingredient_y.md' $b

# --- backend/tests/fixtures/cards/unreviewed_z.md
# (contains Arabic: embedded as base64)
$b = @'
LS0tCmFjdGl2ZV9pbmdyZWRpZW50X2tleTogaW5ncmVkaWVudF96CnNvdXJjZXM6CiAgLSBuYW1lOiAiVEVTVCBGSVhUVVJFIgot
LS0KIyMgV2hhdCBpdCBpcyB1c2VkIGZvcgrZhdin2K/YqSDYqNiv2YjZhiDZhdix2KfYrNi52Kkg2YTYp9iy2YUg2YXYpyDYqtiq
2YHZh9ix2LPYtC4K
'@
Write-ProjectFileB64 'backend/tests/fixtures/cards/unreviewed_z.md' $b

# --- backend/tests/fixtures/rag/golden.yaml
# (contains Arabic: embedded as base64)
$b = @'
IyBHb2xkZW4gcmV0cmlldmFsIHNldCBmb3IgdGhlIEZJWFRVUkUgY2FyZHMgKG1lY2hhbmljcyB0ZXN0IG9ubHk7IHJlYWwgY2Fy
ZHMgbmVlZCB0aGVpciBvd24gc2V0KS4KcXVlcmllczoKICAtIHtpbmdyZWRpZW50OiBpbmdyZWRpZW50X3gsIHF1ZXJ5OiAi2LXY
r9in2Lkg2KjYs9mK2LciLCBleHBlY3Q6IFsiaW5ncmVkaWVudF94OnVzZXM6MCJdfQogIC0ge2luZ3JlZGllbnQ6IGluZ3JlZGll
bnRfeCwgcXVlcnk6ICLYutir2YrYp9mGIiwgZXhwZWN0OiBbImluZ3JlZGllbnRfeDpzaWRlX2VmZmVjdHM6MCJdfQogIC0ge2lu
Z3JlZGllbnQ6IGluZ3JlZGllbnRfeCwgcXVlcnk6ICLYt9mB2K0g2KzZhNiv2YoiLCBleHBlY3Q6IFsiaW5ncmVkaWVudF94OnNp
ZGVfZWZmZWN0czoxIl19CiAgLSB7aW5ncmVkaWVudDogaW5ncmVkaWVudF94LCBxdWVyeTogItit2LPYp9iz2YrYqSIsIGV4cGVj
dDogWyJpbmdyZWRpZW50X3g6YXNrX2ZpcnN0OjAiXX0KICAtIHtpbmdyZWRpZW50OiBpbmdyZWRpZW50X3gsIHF1ZXJ5OiAi2YXY
tNin2YPZhCDYp9mE2YXYudiv2KkiLCBleHBlY3Q6IFsiaW5ncmVkaWVudF94OmFza19maXJzdDoxIl19CiAgLSB7aW5ncmVkaWVu
dDogaW5ncmVkaWVudF94LCBxdWVyeTogItin2KjYqtmE2KfYuSDYp9mE2YLYsdi1INmF2Lkg2KfZhNmF2KfYoSIsIGV4cGVjdDog
WyJpbmdyZWRpZW50X3g6Z2VuZXJhbF9pbnN0cnVjdGlvbnM6MCJdfQogIC0ge2luZ3JlZGllbnQ6IGluZ3JlZGllbnRfeSwgcXVl
cnk6ICLYsdi02K0g2YjYs9i52KfZhCIsIGV4cGVjdDogWyJpbmdyZWRpZW50X3k6dXNlczowIl19CiAgLSB7aW5ncmVkaWVudDog
aW5ncmVkaWVudF95LCBxdWVyeTogItmG2LnYp9izIiwgZXhwZWN0OiBbImluZ3JlZGllbnRfeTpzaWRlX2VmZmVjdHM6MCJdfQpu
b19hbnN3ZXI6CiAgLSB7aW5ncmVkaWVudDogaW5ncmVkaWVudF94LCBxdWVyeTogItmD2YUg2LPYudixINin2YTYr9mI2Kcg2YHZ
iiDYp9mE2LXZitiv2YTZitipIn0KICAtIHtpbmdyZWRpZW50OiBpbmdyZWRpZW50X3gsIHF1ZXJ5OiAi2LbYuti3INin2YTYr9mF
INin2YTZhdix2KrZgdi5INmI2KfZhNiz2YPYsSJ9CiAgLSB7aW5ncmVkaWVudDogaW5ncmVkaWVudF91bmtub3duLCBxdWVyeTog
Iti12K/Yp9i5INio2LPZiti3In0K
'@
Write-ProjectFileB64 'backend/tests/fixtures/rag/golden.yaml' $b

# --- backend/tests/test_rag.py
# (contains Arabic: embedded as base64)
$b = @'
aW1wb3J0IGpzb24KZnJvbSBwYXRobGliIGltcG9ydCBQYXRoCgppbXBvcnQgcHl0ZXN0CmltcG9ydCB5YW1sCgpmcm9tIGFwcC5j
aGF0LmNvbXBvc2VyIGltcG9ydCBidWlsZF9hbnN3ZXIKZnJvbSBhcHAuY2hhdC52ZXJpZmllciBpbXBvcnQgRmFjdApmcm9tIGFw
cC5yYWcuY2FyZHMgaW1wb3J0IGxvYWRfY2FyZHMKZnJvbSBhcHAucmFnLmVtYmVkZGVyIGltcG9ydCBIYXNoaW5nRW1iZWRkZXIK
ZnJvbSBhcHAucmFnLmxsbSBpbXBvcnQgTExNQ29tcG9zZXIKZnJvbSBhcHAucmFnLnBvbGljeSBpbXBvcnQgbGludF90ZXh0CmZy
b20gYXBwLnJhZy5yZXRyaWV2ZXIgaW1wb3J0IEh5YnJpZFJldHJpZXZlcgpmcm9tIGFwcC5yYWcuc2VydmljZSBpbXBvcnQgTk9U
X0FWQUlMQUJMRSwgZGV0ZWN0X3NlY3Rpb24sIHJhZ19mYWN0cwpmcm9tIGFwcC5yYWcuc3RvcmUgaW1wb3J0IFNxbGl0ZVN0b3Jl
CmZyb20gdGVzdHMuY29uZnRlc3QgaW1wb3J0IENBUkRTCgpHT0xERU4gPSB5YW1sLnNhZmVfbG9hZCgoUGF0aChfX2ZpbGVfXyku
cGFyZW50IC8gImZpeHR1cmVzIiAvICJyYWciIC8gImdvbGRlbi55YW1sIikucmVhZF90ZXh0KGVuY29kaW5nPSJ1dGYtOCIpKQoK
CiMgLS0tLS0tLS0tLSBjb250ZW50IHBvbGljeSBhbmQgY2FyZCBsb2FkaW5nIC0tLS0tLS0tLS0KQHB5dGVzdC5tYXJrLnBhcmFt
ZXRyaXplKCJ0ZXh0IiwgWwogICAgItmK2KfYrtivINin2YTZhdix2YrYtiA1MDAgbWcg2YXYsdiq2YrZhiDZgdmKINin2YTZitmI
2YUiLCAidGFrZSAyIHRhYmxldHMgdHdpY2UgZGFpbHkiLCAiZXZlcnkgOCBob3VycyIsCiAgICAi2KzYsdi52KkgNSDZhdmEINmD
2YQgNiDYs9in2LnYp9iqIiwgItir2YTYp9irINmF2LHYp9iqINmB2Yog2KfZhNmK2YjZhSIsICIxLTIgdGFibGV0cyIsICIxMCDZ
hdis2YUiLApdKQpkZWYgdGVzdF9saW50X2ZsYWdzX2Rvc2VfbGlrZV90ZXh0KHRleHQpOgogICAgYXNzZXJ0IGxpbnRfdGV4dCh0
ZXh0KQoKCkBweXRlc3QubWFyay5wYXJhbWV0cml6ZSgidGV4dCIsIFsKICAgICLZitmB2LbZhCDYp9io2KrZhNin2Lkg2KfZhNmC
2LHYtSDZg9in2YXZhCDZhdi5INin2YTZhdin2KEiLCAi2LrYq9mK2KfZhiDYrtmB2YrZgSDZgdmKINio2LnYtiDYp9mE2K3Yp9mE
2KfYqiIsICLYp9iz2KPZhCDYp9mE2LXZitiv2YTZiiDZgtio2YQg2KfZhNin2LPYqtiu2K/Yp9mFIiwKXSkKZGVmIHRlc3RfbGlu
dF9wYXNzZXNfcGxhaW5fdGV4dCh0ZXh0KToKICAgIGFzc2VydCBsaW50X3RleHQodGV4dCkgPT0gW10KCgpkZWYgdGVzdF9vbmx5
X3Jldmlld2VkX3ZhbGlkX2NhcmRzX2FyZV9pbmRleGVkKCk6CiAgICByZXMgPSBsb2FkX2NhcmRzKENBUkRTKQogICAgYXNzZXJ0
IHtjLmluZ3JlZGllbnRfa2V5IGZvciBjIGluIHJlcy5jaHVua3N9ID09IHsiaW5ncmVkaWVudF94IiwgImluZ3JlZGllbnRfeSJ9
CiAgICBhc3NlcnQgInVucmV2aWV3ZWRfei5tZCIgaW4gcmVzLnNraXBwZWRfdW5yZXZpZXdlZAogICAgYXNzZXJ0IGFueSgiZG9z
ZS1saWtlIiBpbiBlIGFuZCAiYmFkX2Rvc2UiIGluIGUgZm9yIGUgaW4gcmVzLmVycm9ycykKICAgIGFzc2VydCBhbnkoIkRvc2Fn
ZSIgaW4gZSBhbmQgImZvcmJpZGRlbiIgaW4gZSBmb3IgZSBpbiByZXMuZXJyb3JzKQogICAgYXNzZXJ0IG5vdCBhbnkoYy5pbmdy
ZWRpZW50X2tleSBpbiB7ImluZ3JlZGllbnRfZG9zZSIsICJpbmdyZWRpZW50X2hlYWRpbmcifSBmb3IgYyBpbiByZXMuY2h1bmtz
KQoKCmRlZiB0ZXN0X29uZV9iYWRfcGFyYWdyYXBoX2ludmFsaWRhdGVzX3RoZV93aG9sZV9jYXJkKCk6CiAgICByZXMgPSBsb2Fk
X2NhcmRzKENBUkRTKQogICAgYXNzZXJ0IG5vdCBbYyBmb3IgYyBpbiByZXMuY2h1bmtzIGlmIGMuaW5ncmVkaWVudF9rZXkgPT0g
ImluZ3JlZGllbnRfZG9zZSJdICAjIGV2ZW4gaXRzIGNsZWFuIHNlY3Rpb24KCgpkZWYgdGVzdF9hbGxvd191bnJldmlld2VkX21h
cmtzX2NodW5rcygpOgogICAgcmVzID0gbG9hZF9jYXJkcyhDQVJEUywgYWxsb3dfdW5yZXZpZXdlZD1UcnVlKQogICAgeiA9IFtj
IGZvciBjIGluIHJlcy5jaHVua3MgaWYgYy5pbmdyZWRpZW50X2tleSA9PSAiaW5ncmVkaWVudF96Il0KICAgIGFzc2VydCB6IGFu
ZCB6WzBdLnJldmlld2VkX2J5ID09ICJVTlJFVklFV0VEIgoKCmRlZiB0ZXN0X2VtcHR5X29yX21pc3NpbmdfZGlyX2lzX2ZpbmUo
dG1wX3BhdGgpOgogICAgYXNzZXJ0IGxvYWRfY2FyZHModG1wX3BhdGggLyAibm9wZSIpLmNodW5rcyA9PSBbXQoKCiMgLS0tLS0t
LS0tLSByZXRyaWV2YWwgLS0tLS0tLS0tLQpkZWYgdGVzdF9nb2xkZW5fc2V0X3JlY2FsbF9hbmRfbXJyKHJldHJpZXZlcik6CiAg
ICByYW5rcyA9IFtdCiAgICBmb3IgcSBpbiBHT0xERU5bInF1ZXJpZXMiXToKICAgICAgICBoaXRzID0gcmV0cmlldmVyLnJldHJp
ZXZlKHFbInF1ZXJ5Il0sIFtxWyJpbmdyZWRpZW50Il1dKQogICAgICAgIGlkcyA9IFtoLmlkIGZvciBoIGluIGhpdHNdCiAgICAg
ICAgcmFua3MuYXBwZW5kKG5leHQoKDEgLyAoaSArIDEpIGZvciBpLCBoIGluIGVudW1lcmF0ZShpZHMpIGlmIGggaW4gcVsiZXhw
ZWN0Il0pLCAwLjApKQogICAgYXNzZXJ0IGFsbChyID4gMCBmb3IgciBpbiByYW5rcyksIHJhbmtzICAgICAgICAgICAgICAjIHJl
Y2FsbEBrID09IDEuMCBvbiB0aGUgZ29sZGVuIHNldAogICAgYXNzZXJ0IHN1bShyYW5rcykgLyBsZW4ocmFua3MpID49IDAuOSAg
ICAgICAgICAgICAgICAgIyBNUlIKCgpkZWYgdGVzdF9ub19hbnN3ZXJfcXVlcmllc19yZXR1cm5fbm90aGluZyhyZXRyaWV2ZXIp
OgogICAgZm9yIHEgaW4gR09MREVOWyJub19hbnN3ZXIiXToKICAgICAgICBhc3NlcnQgcmV0cmlldmVyLnJldHJpZXZlKHFbInF1
ZXJ5Il0sIFtxWyJpbmdyZWRpZW50Il1dKSA9PSBbXSwgcQoKCmRlZiB0ZXN0X3JldHJpZXZhbF9pc19zY29wZWRfdG9fdGhlX2Ry
dWdfaW5ncmVkaWVudChyZXRyaWV2ZXIpOgogICAgIyB5J3MgY29udGVudCBzZWFyY2hlZCB1bmRlciB4J3Mgc2NvcGUgbXVzdCBu
ZXZlciBsZWFrIHkncyB0ZXh0CiAgICBmb3IgaGl0IGluIHJldHJpZXZlci5yZXRyaWV2ZSgi2LHYtNitINmI2LPYudin2YQiLCBb
ImluZ3JlZGllbnRfeCJdKToKICAgICAgICBhc3NlcnQgaGl0LmluZ3JlZGllbnRfa2V5ID09ICJpbmdyZWRpZW50X3giCiAgICBh
c3NlcnQgcmV0cmlldmVyLnJldHJpZXZlKCLYsdi02K0g2YjYs9i52KfZhCIsIFtdKSA9PSBbXSAgICAgICAgICAgICAgICAgICAg
IyBubyBzY29wZSAtPiBub3RoaW5nCiAgICBhc3NlcnQgcmV0cmlldmVyLnJldHJpZXZlKCLYsdi02K0g2YjYs9i52KfZhCIsIFsi
aW5ncmVkaWVudF9ub3BlIl0pID09IFtdICAgIyBubyBjYXJkIC0+IG5vdGhpbmcKCgpkZWYgdGVzdF9zZWN0aW9uX2NodW5rc19h
cmVfZGV0ZXJtaW5pc3RpY19hbmRfc2NvcGVkKHJldHJpZXZlcik6CiAgICBoaXRzID0gcmV0cmlldmVyLnNlY3Rpb25fY2h1bmtz
KFsiaW5ncmVkaWVudF94Il0sIFsic2lkZV9lZmZlY3RzIl0pCiAgICBhc3NlcnQgW2guaWQgZm9yIGggaW4gaGl0c10gPT0gWyJp
bmdyZWRpZW50X3g6c2lkZV9lZmZlY3RzOjAiLCAiaW5ncmVkaWVudF94OnNpZGVfZWZmZWN0czoxIl0KICAgIGFzc2VydCByZXRy
aWV2ZXIuc2VjdGlvbl9jaHVua3MoWyJpbmdyZWRpZW50X3kiXSwgWyJhc2tfZmlyc3QiXSkgPT0gW10KCgpkZWYgdGVzdF9zdG9y
ZV9yZWplY3RzX25vdGhpbmdfYW5kX2NvdW50cyhyZXRyaWV2ZXIpOgogICAgYXNzZXJ0IHJldHJpZXZlci5zdG9yZS5jb3VudCgp
ID09IDggYW5kIHJldHJpZXZlci5zdG9yZS5pbmdyZWRpZW50cygpID09IHsiaW5ncmVkaWVudF94IiwgImluZ3JlZGllbnRfeSJ9
CgoKZGVmIHRlc3RfaGFzaF9lbWJlZGRlcl9pc19kZXRlcm1pbmlzdGljX2FuZF9ub3JtYWxpemVkKCk6CiAgICBlID0gSGFzaGlu
Z0VtYmVkZGVyKCkKICAgIGEsIGIgPSBlLmVtYmVkKFsi2LXYr9in2Lkg2KjYs9mK2LciXSksIGUuZW1iZWQoWyLYtdiv2KfYuSDY
qNiz2YrYtyJdKQogICAgYXNzZXJ0IChhID09IGIpLmFsbCgpIGFuZCBhYnMoZmxvYXQoKGFbMF0gKiogMikuc3VtKCkpIC0gMS4w
KSA8IDFlLTUKCgojIC0tLS0tLS0tLS0gZmFjdHMgYW5kIHN1Yi1pbnRlbnRzIC0tLS0tLS0tLS0KQHB5dGVzdC5tYXJrLnBhcmFt
ZXRyaXplKCJ0ZXh0LHNlY3Rpb24iLCBbCiAgICAoItin2YrZhyDYp9mE2KfYudix2KfYtiDYp9mE2KzYp9mG2KjZitipIiwgInNp
ZGVfZWZmZWN0cyIpLCAoIndoYXQgYXJlIHRoZSBzaWRlIGVmZmVjdHMiLCAic2lkZV9lZmZlY3RzIiksCiAgICAoItio2YrYs9iq
2K7Yr9mFINmB2Yog2KfZitmHIiwgInVzZXMiKSwgKCJ3aGF0IGlzIGl0IHVzZWQgZm9yIiwgInVzZXMiKSwKICAgICgi2YrZhtmB
2Lkg2YXYuSDYp9mE2KfZg9mEIiwgImdlbmVyYWxfaW5zdHJ1Y3Rpb25zIiksICgi2YXZitmGINmE2KfYstmFINmK2LPYo9mEINin
2YTYtdmK2K/ZhNmKIiwgImFza19maXJzdCIpLAogICAgKCLYs9i52LHZhyDZg9in2YUiLCBOb25lKSwKXSkKZGVmIHRlc3RfZGV0
ZWN0X3NlY3Rpb24odGV4dCwgc2VjdGlvbik6CiAgICBhc3NlcnQgZGV0ZWN0X3NlY3Rpb24odGV4dCkgPT0gc2VjdGlvbgoKCmRl
ZiB0ZXN0X3JhZ19mYWN0c19jYXJyeV9zb3VyY2VzX2FuZF91bmF2YWlsYWJsZV9pc19lbXB0eShyZXRyaWV2ZXIpOgogICAgcmVz
ID0gcmFnX2ZhY3RzKHJldHJpZXZlciwgWyJpbmdyZWRpZW50X3giXSwgIiIsICJzaWRlX2VmZmVjdHMiKQogICAgYXNzZXJ0IHJl
cy5mb3VuZCBhbmQgbGVuKHJlcy5mYWN0cykgPT0gMiBhbmQgcmVzLnNvdXJjZXNbMF0ucmV2aWV3ZWRfYnkgPT0gInRlc3QiCiAg
ICBhc3NlcnQgcmFnX2ZhY3RzKHJldHJpZXZlciwgWyJpbmdyZWRpZW50X25vcGUiXSwgIiIsICJ1c2VzIikuZm91bmQgaXMgRmFs
c2UKICAgIGFzc2VydCByYWdfZmFjdHMoTm9uZSwgWyJpbmdyZWRpZW50X3giXSwgIiIsICJ1c2VzIikuZm91bmQgaXMgRmFsc2UK
CgojIC0tLS0tLS0tLS0gTExNIGNvbXBvc2VyIGlzIHZlcmlmaWVkLCBuZXZlciB0cnVzdGVkIC0tLS0tLS0tLS0KY2xhc3MgRmFr
ZUxMTToKICAgIGRlZiBfX2luaXRfXyhzZWxmLCByZXBseTogc3RyKSAtPiBOb25lOgogICAgICAgIHNlbGYucmVwbHkgPSByZXBs
eQoKICAgIGRlZiBjb21wbGV0ZShzZWxmLCBzeXN0ZW06IHN0ciwgdXNlcjogc3RyKSAtPiBzdHI6CiAgICAgICAgYXNzZXJ0ICJP
TkxZIHRoZSBwcm92aWRlZCBmYWN0cyIgaW4gc3lzdGVtIGFuZCAiaW5ncmVkaWVudCIgbm90IGluIHVzZXIubG93ZXIoKS5yZXBs
YWNlKCJpbmdyZWRpZW50X3giLCAiIikKICAgICAgICByZXR1cm4gc2VsZi5yZXBseQoKCkZBQ1RTID0gW0ZhY3QoImYxIiwgItin
2YTYp9iz2KrYrtiv2KfZhTog2YXYp9iv2Kkg2KrYrNix2YrYqNmK2Kkg2YTYqtiu2YHZitmBINi12K/Yp9i5INio2LPZiti3LiIp
LCBGYWN0KCJmMiIsICLYp9mE2KPYudix2KfYtjog2LrYq9mK2KfZhiDYrtmB2YrZgS4iKV0KCgpkZWYgdGVzdF9sbG1fY29tcG9z
aXRpb25fdXNlZF93aGVuX2dyb3VuZGVkKCk6CiAgICBnb29kID0ganNvbi5kdW1wcyh7InNlbnRlbmNlcyI6IFt7InRleHQiOiAi
2KjYqtiz2KrYrtiv2YUg2YTYqtiu2YHZitmBINi12K/Yp9i5INio2LPZiti3LiIsICJmYWN0X2lkcyI6IFsiZjEiXX1dfSwgZW5z
dXJlX2FzY2lpPUZhbHNlKQogICAgYXNzZXJ0IGJ1aWxkX2Fuc3dlcihGQUNUUywgTExNQ29tcG9zZXIoRmFrZUxMTShnb29kKSkp
ID09ICLYqNiq2LPYqtiu2K/ZhSDZhNiq2K7ZgdmK2YEg2LXYr9in2Lkg2KjYs9mK2LcuIgoKCmRlZiB0ZXN0X2xsbV9jb2RlX2Zl
bmNlX2lzX3RvbGVyYXRlZCgpOgogICAgcmVwbHkgPSAnYGBganNvblxueyJzZW50ZW5jZXMiOlt7InRleHQiOiLYutir2YrYp9mG
INiu2YHZitmBLiIsImZhY3RfaWRzIjpbImYyIl19XX1cbmBgYCcKICAgIGFzc2VydCBidWlsZF9hbnN3ZXIoRkFDVFMsIExMTUNv
bXBvc2VyKEZha2VMTE0ocmVwbHkpKSkgPT0gIti62KvZitin2YYg2K7ZgdmK2YEuIgoKCkBweXRlc3QubWFyay5wYXJhbWV0cml6
ZSgicmVwbHkiLCBbCiAgICBqc29uLmR1bXBzKHsic2VudGVuY2VzIjogW3sidGV4dCI6ICLYp9mE2KzYsdi52KkgNTAwIG1nLiIs
ICJmYWN0X2lkcyI6IFsiZjEiXX1dfSksICAgICAjIGludmVudGVkIG51bWJlcgogICAganNvbi5kdW1wcyh7InNlbnRlbmNlcyI6
IFt7InRleHQiOiAiQnJ1ZmVuINio2YrYudin2YTYrCDYr9mHLiIsICJmYWN0X2lkcyI6IFsiZjEiXX1dfSksICAjIGludmVudGVk
IG5hbWUKICAgIGpzb24uZHVtcHMoeyJzZW50ZW5jZXMiOiBbeyJ0ZXh0IjogItmD2YTYp9mFINio2K/ZiNmGINmF2LXYr9ixLiIs
ICJmYWN0X2lkcyI6IFtdfV19KSwgICAgICAgICAjIG5vIGNpdGF0aW9uCiAgICBqc29uLmR1bXBzKHsic2VudGVuY2VzIjogW3si
dGV4dCI6ICLZg9mE2KfZhS4iLCAiZmFjdF9pZHMiOiBbIm5vcGUiXX1dfSksICAgICAgICAgICAgICMgdW5rbm93biBmYWN0CiAg
ICAibm90IGpzb24gYXQgYWxsIiwganNvbi5kdW1wcyh7InNlbnRlbmNlcyI6IFtdfSksCl0pCmRlZiB0ZXN0X2JhZF9sbG1fb3V0
cHV0X2ZhbGxzX2JhY2tfdG9fdGhlX2ZhY3RzKHJlcGx5KToKICAgIGFzc2VydCBidWlsZF9hbnN3ZXIoRkFDVFMsIExMTUNvbXBv
c2VyKEZha2VMTE0ocmVwbHkpKSkgPT0gIlxuIi5qb2luKGYudGV4dCBmb3IgZiBpbiBGQUNUUykKCgojIC0tLS0tLS0tLS0gY2hh
dCBpbnRlZ3JhdGlvbiAtLS0tLS0tLS0tCmRlZiBjaGF0KGNsaWVudCwgbWVzc2FnZSk6CiAgICByID0gY2xpZW50LnBvc3QoIi9h
cGkvdjEvY2hhdCIsIGpzb249eyJtZXNzYWdlIjogbWVzc2FnZX0pCiAgICBhc3NlcnQgci5zdGF0dXNfY29kZSA9PSAyMDAsIHIu
dGV4dAogICAgcmV0dXJuIHIuanNvbigpWyJkYXRhIl0KCgpkZWYgdGVzdF9jaGF0X2Fuc3dlcnNfc3BlY2lmaWNfcXVlc3Rpb25z
X2Zyb21fY2FyZHNfd2l0aF9zb3VyY2VzKGNsaWVudCk6CiAgICB1c2VzID0gY2hhdChjbGllbnQsICJUZXN0RHJ1Z1ggNTAwINio
2YrYs9iq2K7Yr9mFINmB2Yog2KfZitmHIikKICAgIGFzc2VydCAi2KrYrtmB2YrZgSDYtdiv2KfYuSDYqtis2LHZitio2YoiIGlu
IHVzZXNbImFuc3dlciJdIGFuZCB1c2VzWyJzb3VyY2VzIl1bMF1bIm5hbWUiXSA9PSAiVEVTVCBGSVhUVVJFIgogICAgYXNzZXJ0
ICLYp9mE2LPYudixIiBub3QgaW4gdXNlc1siYW5zd2VyIl0gICMgYSBzcGVjaWZpYyBxdWVzdGlvbiBnZXRzIGEgc3BlY2lmaWMg
YW5zd2VyCiAgICBzaWRlID0gY2hhdChjbGllbnQsICJUZXN0RHJ1Z1ggNTAwINin2YTYp9i52LHYp9i2INin2YTYrNin2YbYqNmK
2KkiKQogICAgYXNzZXJ0ICLYutir2YrYp9mGINiu2YHZitmBIiBpbiBzaWRlWyJhbnN3ZXIiXSBhbmQgIti32YHYrSDYrNmE2K/Z
iiDZhtin2K/YsSIgaW4gc2lkZVsiYW5zd2VyIl0KICAgIGZvb2QgPSBjaGF0KGNsaWVudCwgIlRlc3REcnVnWCA1MDAg2YrZhtmB
2Lkg2YXYuSDYp9mE2KfZg9mEIikKICAgIGFzc2VydCAi2KfYqNiq2YTYp9i5INin2YTZgtix2LUiIGluIGZvb2RbImFuc3dlciJd
CgoKZGVmIHRlc3RfY2hhdF9uZXZlcl9ndWVzc2VzX3doZW5fdGhlcmVfaXNfbm9fY2FyZChjbGllbnQpOgogICAgciA9IGNoYXQo
Y2xpZW50LCAiQnJhbmRBIDUwMCDYp9mE2KfYudix2KfYtiDYp9mE2KzYp9mG2KjZitipIikgICMgcGFyYWNldGFtb2wgaGFzIG5v
IGNhcmQKICAgIGFzc2VydCBOT1RfQVZBSUxBQkxFIGluIHJbImFuc3dlciJdIGFuZCByWyJzb3VyY2VzIl0gPT0gW10KCgpkZWYg
dGVzdF9kb3NlX3F1ZXN0aW9uc19zdGlsbF9yZWZ1c2VkX2JlZm9yZV9yYWcoY2xpZW50KToKICAgIHIgPSBjaGF0KGNsaWVudCwg
IlRlc3REcnVnWCA1MDAg2YPYp9mFINit2KjYp9mK2KkiKQogICAgYXNzZXJ0IHJbInJlZnVzZWQiXSBhbmQgclsicmVmdXNhbF9y
ZWFzb24iXSA9PSAiRE9TRSIgYW5kIHJbInNvdXJjZXMiXSA9PSBbXQoKCmRlZiB0ZXN0X2NoYXRfd29ya3Nfd2l0aG91dF9yZXRy
aWV2ZXIoY2xpZW50KToKICAgIGNsaWVudC5hcHAuc3RhdGUucmV0cmlldmVyID0gTm9uZQogICAgciA9IGNoYXQoY2xpZW50LCAi
VGVzdERydWdYIDUwMCDYp9mE2KfYudix2KfYtiDYp9mE2KzYp9mG2KjZitipIikKICAgIGFzc2VydCBOT1RfQVZBSUxBQkxFIGlu
IHJbImFuc3dlciJdCgoKZGVmIHRlc3RfcGxhaW5fZHJ1Z19xdWVzdGlvbl9nZXRzX3RoZV9mdWxsX3NoZWV0KGNsaWVudCk6CiAg
ICByID0gY2hhdChjbGllbnQsICLYs9i52LEgQnJhbmRBIDUwMCIpICAjIG5vIHNwZWNpZmljIHNlY3Rpb24gYXNrZWQgLT4gdGhl
IGZ1bGwgZHJ1ZyBzaGVldAogICAgYXNzZXJ0ICLYp9mE2LPYudixIDMyINis2YbZitmHIiBpbiByWyJhbnN3ZXIiXSBhbmQgItin
2YTZhdin2K/YqSDYp9mE2YHYudin2YTYqTogcGFyYWNldGFtb2wiIGluIHJbImFuc3dlciJdCgoKZGVmIHRlc3RfaHlicmlkX3Jl
dHJpZXZlcl9yZXF1aXJlc19tYXRjaGluZ19lbWJlZGRlcl9kaW0oKToKICAgIHMgPSBTcWxpdGVTdG9yZSgiOm1lbW9yeToiKQog
ICAgcy5yZXNldCgiaGFzaC0xMDI0IiwgMTAyNCkKICAgIGFzc2VydCBzLm1ldGEoImVtYmVkZGVyIikgPT0gImhhc2gtMTAyNCIg
YW5kIGlzaW5zdGFuY2UoSHlicmlkUmV0cmlldmVyKHMsIEhhc2hpbmdFbWJlZGRlcigpKSwgSHlicmlkUmV0cmlldmVyKQoKCmRl
ZiB0ZXN0X3N0YXJ0dXBfZ3VhcmRzX2Zvcl90aGVfaW5kZXgodG1wX3BhdGgpOgogICAgZnJvbSBhcHAuY29uZmlnIGltcG9ydCBT
ZXR0aW5ncwogICAgZnJvbSBhcHAubWFpbiBpbXBvcnQgYnVpbGRfcmV0cmlldmVyCgogICAgcGF0aCA9IHRtcF9wYXRoIC8gInIu
ZGIiCiAgICBzdG9yZSA9IFNxbGl0ZVN0b3JlKHBhdGgpCiAgICBzdG9yZS5yZXNldCgic29tZS1vdGhlci1lbWJlZGRlciIsIDgp
CiAgICBhc3NlcnQgYnVpbGRfcmV0cmlldmVyKFNldHRpbmdzKHJhZ19kYl9wYXRoPXN0cihwYXRoKSwgcmFnX2VtYmVkZGVyPSJo
YXNoIikpIGlzIE5vbmUgICMgbWlzbWF0Y2gKICAgIHN0b3JlLnJlc2V0KCJoYXNoLTEwMjQiLCAxMDI0KQogICAgc3RvcmUuY29u
bi5leGVjdXRlKCJJTlNFUlQgT1IgUkVQTEFDRSBJTlRPIG1ldGEgVkFMVUVTICgnaGFzX3VucmV2aWV3ZWQnLCAnMScpIikKICAg
IHN0b3JlLmNvbm4uY29tbWl0KCkKICAgIHdpdGggcHl0ZXN0LnJhaXNlcyhSdW50aW1lRXJyb3IpOgogICAgICAgIGJ1aWxkX3Jl
dHJpZXZlcihTZXR0aW5ncyhyYWdfZGJfcGF0aD1zdHIocGF0aCksIHJhZ19lbWJlZGRlcj0iaGFzaCIsIGFwcF9lbnY9InByb2R1
Y3Rpb24iKSkKICAgIGFzc2VydCBidWlsZF9yZXRyaWV2ZXIoU2V0dGluZ3MocmFnX2RiX3BhdGg9c3RyKHRtcF9wYXRoIC8gIm1p
c3NpbmcuZGIiKSkpIGlzIE5vbmUK
'@
Write-ProjectFileB64 'backend/tests/test_rag.py' $b

# --- docs/DATA_SOURCES.md
$c = @'
# Data sources (official, Egyptian first)

EDA publishes these lists on https://edaegypt.gov.eg (Publications > Periodic Lists > Central
Administration for Pharmaceutical Care). Download them with `scripts/download-eda-lists.ps1`
(files go to `data/raw/eda/`, which is git-ignored).

| List | What we use it for |
|---|---|
| Non-prescription (OTC) medicines list, June 2026 | the only products the symptom mode may mention; minimum age per product |
| Do Not Crush medication list 2026 | `DO_NOT_CRUSH` safety flags (`data/safety/do_not_crush.csv`) |
| High-alert medications list, Oct 2025 | extra caution flags; also a source when building the NTI list |
| National Essential Medicines list 2025 | reference for knowledge cards (which ingredients to cover first) |
| Crash cart / emergency medication list 2025 | not used by the chatbot |

## What the OTC list looks like (read from the June 2026 PDF)
Columns: Trade Name | Active | Dosage form | Strength | Approved Indication. Rows are product level
(the same ingredient appears many times with different forms/strengths), many cells wrap over several
lines, the active column often carries salt text ("... equivalent to ..."), some indications are only
"As in insert leaflet in adults and children over 12 years of age", and a few rows have Arabic text
mixed into the columns. The approved age is part of the OTC approval, so it becomes a gate.

Consequences: extract with a table parser (pdfplumber) into a DRAFT CSV with per-row confidence, have a
pharmacist verify it against the PDF, then load it as a product-level whitelist. Never hand-type it.

## Gaps
- No NTI list appears among EDA's periodic lists. The NTI notice needs another source plus pharmacist review.
- Drug leaflets (Arabic PIL / English SPC) come from the EDA drug database, per product, and are not
  bulk-downloadable from these pages; knowledge cards are written from them, not copied.
'@
Write-ProjectFile 'docs/DATA_SOURCES.md' $c

# --- docs/RAG.md
$c = @'
# RAG design

## What it answers
Specific drug questions (uses, common side effects, who should ask a pharmacist first, general
instructions) from **reviewed knowledge cards**. Facts about the product (name, price, equivalents,
safety flags) still come from the database, not from RAG.

## Pipeline
```
question -> input gate (dose/pregnancy/children/interaction/... refused, never reaches RAG)
         -> resolve the drug (matcher) -> its active ingredients
         -> sub-intent (uses | side_effects | ask_first | general_instructions)
         -> retrieve ONLY inside those ingredients' cards
              known section: deterministic fetch   |   free text: BM25 + dense -> RRF (-> reranker)
         -> facts with sources (name, reviewer, date) -> composer -> verifier -> answer
         no card / no evidence -> "not available, ask the pharmacist". Never a guess.
```

## Content policy (`app/rag/policy.py`, `app/rag/cards.py`)
- Four sections only. Dosing, pregnancy, children, interactions, overdose headings are rejected.
- Dose-like text is linted out; one violation rejects the whole card (never half-index a card).
- Unreviewed cards are skipped; the index records if it contains any and production refuses to start.
- Retrieval is always scoped to the drug's ingredients: a question about A can never return B.

## Embeddings
- `hash` (default): offline, deterministic, no model. **Development and tests only.**
- `BAAI/bge-m3` (production): multilingual, strong on Arabic, self-hosted. `pip install -r requirements-rag.txt`,
  set `RAG_EMBEDDER=BAAI/bge-m3`, rebuild the index. The index stores the embedder name; a mismatch
  disables RAG at startup (logged) instead of returning garbage.
- Tune `RAG_MIN_DENSE` with the golden set of the real cards (tests/fixtures/rag/golden.yaml is the format).

## Commands
```powershell
cd backend
python -m scripts.build_index --cards ../data/knowledge_cards --out rag.db --embedder hash
pytest tests/test_rag.py
```

## LLM (optional, off by default)
`app/rag/llm.py` re-phrases facts as JSON sentences that cite fact ids. `chat.composer.build_answer`
verifies every sentence (numbers and Latin names must come from the cited facts) and falls back to the
extractive text on any failure. No provider is wired: choose one after the legal review (ADR-3). The
model never receives the health profile.

## Not done yet
Reranker (bge-reranker-v2-m3 plugs into `HybridRetriever(reranker=...)`), pgvector store for a larger
corpus, free-text questions without a detected sub-intent, the real cards and their golden set.
'@
Write-ProjectFile 'docs/RAG.md' $c

# --- scripts/download-eda-lists.ps1
$c = @'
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
'@
Write-ProjectFile 'scripts/download-eda-lists.ps1' $c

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

# RAG (docs/RAG.md)
RAG_ENABLED=true
RAG_DB_PATH=./rag.db
RAG_EMBEDDER=hash            # dev/test only. Production: BAAI/bge-m3 (pip install -r requirements-rag.txt)
RAG_MIN_DENSE=0.35           # tune per embedder with the golden set
'@
Write-ProjectFile '.env.example' $c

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
- RAG over reviewed knowledge cards (`docs/RAG.md`): `python -m scripts.build_index`
- `POST /api/v1/rx/extract`: reserved, returns 501
- Tests: normalization, matcher, grading, guardrails, verifier, triage state machine, API contract

## What is intentionally empty

`data/safety/*.csv` and `data/triage/*.yaml` ship empty. They must be filled from the EDA lists and
signed off by a pharmacist. Unreviewed entries are never loaded in production.
'@
Write-ProjectFile 'README.md' $c

# --- backend/app/api/deps.py
$c = @'
from fastapi import Request

from ..chat.triage.kb import TriageKB
from ..engines.matcher import Matcher
from ..errors import AppError
from ..rag.retriever import HybridRetriever


def get_matcher(request: Request) -> Matcher:
    matcher = getattr(request.app.state, "matcher", None)
    if matcher is None:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Search is not ready yet.")
    return matcher


def get_kb(request: Request) -> TriageKB:
    return getattr(request.app.state, "triage_kb", None) or TriageKB()


def get_retriever(request: Request) -> HybridRetriever | None:
    return getattr(request.app.state, "retriever", None)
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
from ..rag.retriever import HybridRetriever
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
from .deps import get_kb, get_matcher, get_retriever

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
    retriever: HybridRetriever | None = Depends(get_retriever),
):
    return Envelope(data=handle_chat(db, matcher, kb, get_settings(), req, retriever))

'@
Write-ProjectFile 'backend/app/api/routes.py' $c

# --- backend/app/chat/service.py
# (contains Arabic: embedded as base64)
$b = @'
IiIiQ2hhdCBvcmNoZXN0cmF0aW9uOiBnYXRlIC0+IHJvdXRlciAtPiBkZXRlcm1pbmlzdGljIGVuZ2luZXMgLT4gY29tcG9zZXIg
LT4gdmVyaWZpZXIuIiIiCgpmcm9tIHNxbGFsY2hlbXkub3JtIGltcG9ydCBTZXNzaW9uCgpmcm9tIC4uY29uZmlnIGltcG9ydCBT
ZXR0aW5ncwpmcm9tIC4uZW5naW5lcy5tYXRjaGVyIGltcG9ydCBNYXRjaGVyCmZyb20gLi5lbmdpbmVzLnN1YnN0aXR1dGUgaW1w
b3J0IGZpbmRfYWx0ZXJuYXRpdmVzCmZyb20gLi5lcnJvcnMgaW1wb3J0IEFwcEVycm9yCmZyb20gLi5tb2RlbHMgaW1wb3J0IERy
dWcKZnJvbSAuLnJhZy5yZXRyaWV2ZXIgaW1wb3J0IEh5YnJpZFJldHJpZXZlcgpmcm9tIC4ucmFnLnNlcnZpY2UgaW1wb3J0IE5P
VF9BVkFJTEFCTEUsIGRldGVjdF9zZWN0aW9uLCByYWdfZmFjdHMKZnJvbSAuLnNjaGVtYXMgaW1wb3J0IENoYXRSZXF1ZXN0LCBD
aGF0UmVzcG9uc2UsIENoYXRTdGF0ZSwgTmV4dFF1ZXN0aW9uLCBRdWVzdGlvbk9wdGlvbgpmcm9tIC4gaW1wb3J0IG1lc3NhZ2Vz
CmZyb20gLmNvbXBvc2VyIGltcG9ydCBidWlsZF9hbnN3ZXIKZnJvbSAuZ3VhcmRyYWlscyBpbXBvcnQgR2F0ZSwgY2hlY2tfaW5w
dXQKZnJvbSAuaW50ZW50cyBpbXBvcnQgSW50ZW50LCBjbGFzc2lmeSwgZHJ1Z19xdWVyeQpmcm9tIC50b29scyBpbXBvcnQgYWx0
ZXJuYXRpdmVzX2ZhY3RzLCBkcnVnX2ZhY3RzLCBwcm9kdWN0c19mb3JfaW5ncmVkaWVudApmcm9tIC50cmlhZ2UuZnNtIGltcG9y
dCBWQUxJRF9BTlNXRVJTLCBuZXh0X3N0ZXAKZnJvbSAudHJpYWdlLmtiIGltcG9ydCBUcmlhZ2VLQgpmcm9tIC52ZXJpZmllciBp
bXBvcnQgRmFjdAoKT1BUSU9OUyA9IFsKICAgIFF1ZXN0aW9uT3B0aW9uKHZhbHVlPSJ5ZXMiLCBsYWJlbF9hcj0i2YbYudmFIiks
CiAgICBRdWVzdGlvbk9wdGlvbih2YWx1ZT0ibm8iLCBsYWJlbF9hcj0i2YTYpyIpLAogICAgUXVlc3Rpb25PcHRpb24odmFsdWU9
InVua25vd24iLCBsYWJlbF9hcj0i2YXYtCDYudin2LHZgSIpLApdCgoKZGVmIF9yZWZ1c2FsKGludGVudDogc3RyLCByZWFzb246
IHN0ciwgdGV4dDogc3RyKSAtPiBDaGF0UmVzcG9uc2U6CiAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKGludGVudD1pbnRlbnQsIGFu
c3dlcj10ZXh0LCByZWZ1c2VkPVRydWUsIHJlZnVzYWxfcmVhc29uPXJlYXNvbikKCgpkZWYgaGFuZGxlX2NoYXQoCiAgICBkYjog
U2Vzc2lvbiwgbWF0Y2hlcjogTWF0Y2hlciwga2I6IFRyaWFnZUtCLCBzZXR0aW5nczogU2V0dGluZ3MsIHJlcTogQ2hhdFJlcXVl
c3QsCiAgICByZXRyaWV2ZXI6IEh5YnJpZFJldHJpZXZlciB8IE5vbmUgPSBOb25lLAopIC0+IENoYXRSZXNwb25zZToKICAgIGdh
dGUgPSBjaGVja19pbnB1dChyZXEubWVzc2FnZSwgc2V0dGluZ3MuZW1lcmdlbmN5X251bWJlcikKICAgIGlmIGdhdGUuYWN0aW9u
ICE9IEdhdGUuQUxMT1c6CiAgICAgICAgcmV0dXJuIF9yZWZ1c2FsKGdhdGUuYWN0aW9uLnZhbHVlLCBnYXRlLnJlYXNvbiBvciBn
YXRlLmFjdGlvbi52YWx1ZSwgZ2F0ZS5tZXNzYWdlIG9yICIiKQoKICAgIHN0YXRlID0gcmVxLnN0YXRlCiAgICBpZiBzdGF0ZSBp
cyBub3QgTm9uZToKICAgICAgICBfdmFsaWRhdGVfc3RhdGUoa2IsIHN0YXRlKQogICAgaW5fZmxvdyA9IHN0YXRlIGlzIG5vdCBO
b25lIGFuZCBzdGF0ZS5zeW1wdG9tX2lkIGlzIG5vdCBOb25lCgogICAgc3ltcHRvbSA9IGtiLmZpbmRfc3ltcHRvbShyZXEubWVz
c2FnZSkgaWYga2IuYXZhaWxhYmxlIGVsc2UgTm9uZQogICAgaW50ZW50ID0gSW50ZW50LlNZTVBUT01fR1VJREUgaWYgaW5fZmxv
dyBlbHNlIGNsYXNzaWZ5KHJlcS5tZXNzYWdlLCBzeW1wdG9tX2hpdD1zeW1wdG9tIGlzIG5vdCBOb25lKQoKICAgIGlmIGludGVu
dCA9PSBJbnRlbnQuU1lNUFRPTV9HVUlERToKICAgICAgICByZXR1cm4gX3N5bXB0b20oZGIsIGtiLCByZXEsIHN0YXRlLCBzeW1w
dG9tLCBzZXR0aW5ncykKICAgIHJldHVybiBfZHJ1ZyhkYiwgbWF0Y2hlciwgcmVxLCBpbnRlbnQsIHJldHJpZXZlcikKCgpkZWYg
X3ZhbGlkYXRlX3N0YXRlKGtiOiBUcmlhZ2VLQiwgc3RhdGU6IENoYXRTdGF0ZSkgLT4gTm9uZToKICAgIGtub3duID0ga2Iua25v
d25fZmFjdF9pZHMoKQogICAgYmFkID0gW2sgZm9yIGsgaW4gc3RhdGUuYW5zd2VycyBpZiBrIG5vdCBpbiBrbm93bl0KICAgIGJh
ZF92YWx1ZXMgPSBbayBmb3IgaywgdiBpbiBzdGF0ZS5hbnN3ZXJzLml0ZW1zKCkgaWYgdiBub3QgaW4gVkFMSURfQU5TV0VSU10K
ICAgIGlmIGJhZCBvciBiYWRfdmFsdWVzOgogICAgICAgIHJhaXNlIEFwcEVycm9yKAogICAgICAgICAgICA0MjIsICJWQUxJREFU
SU9OX0VSUk9SIiwgIlRoZSBjb252ZXJzYXRpb24gc3RhdGUgaXMgaW52YWxpZC4iLAogICAgICAgICAgICBbeyJmaWVsZCI6IGYi
c3RhdGUuYW5zd2Vycy57a30iLCAibWVzc2FnZSI6ICJ1bmtub3duIHF1ZXN0aW9uIG9yIGludmFsaWQgYW5zd2VyIn0KICAgICAg
ICAgICAgIGZvciBrIGluIGJhZCArIGJhZF92YWx1ZXNdLAogICAgICAgICkKICAgIGlmIHN0YXRlLnN5bXB0b21faWQgaXMgbm90
IE5vbmUgYW5kIHN0YXRlLnN5bXB0b21faWQgbm90IGluIGtiLnN5bXB0b21zOgogICAgICAgIHJhaXNlIEFwcEVycm9yKDQyMiwg
IlZBTElEQVRJT05fRVJST1IiLCAiVGhlIGNvbnZlcnNhdGlvbiBzdGF0ZSBpcyBpbnZhbGlkLiIsCiAgICAgICAgICAgICAgICAg
ICAgICAgW3siZmllbGQiOiAic3RhdGUuc3ltcHRvbV9pZCIsICJtZXNzYWdlIjogInVua25vd24gc3ltcHRvbSJ9XSkKCgpkZWYg
X3N5bXB0b20oZGIsIGtiOiBUcmlhZ2VLQiwgcmVxOiBDaGF0UmVxdWVzdCwgc3RhdGUsIHN5bXB0b20sIHNldHRpbmdzOiBTZXR0
aW5ncykgLT4gQ2hhdFJlc3BvbnNlOgogICAgaWYgbm90IGtiLmF2YWlsYWJsZToKICAgICAgICByZXR1cm4gX3JlZnVzYWwoIlNZ
TVBUT01fR1VJREUiLCAiU1lNUFRPTV9VTkFWQUlMQUJMRSIsIG1lc3NhZ2VzLlNZTVBUT01fVU5BVkFJTEFCTEUpCiAgICBzeW1w
dG9tX2lkID0gc3RhdGUuc3ltcHRvbV9pZCBpZiBzdGF0ZSBhbmQgc3RhdGUuc3ltcHRvbV9pZCBlbHNlIChzeW1wdG9tLmlkIGlm
IHN5bXB0b20gZWxzZSBOb25lKQogICAgaWYgc3ltcHRvbV9pZCBpcyBOb25lOgogICAgICAgIG5hbWVzID0gItiMICIuam9pbihz
Lm5hbWVfYXIgZm9yIHMgaW4ga2Iuc3ltcHRvbXMudmFsdWVzKCkpCiAgICAgICAgcmV0dXJuIENoYXRSZXNwb25zZSgKICAgICAg
ICAgICAgaW50ZW50PSJTWU1QVE9NX0dVSURFIiwKICAgICAgICAgICAgYW5zd2VyPWYie21lc3NhZ2VzLlNZTVBUT01fVU5LTk9X
Tn0g2KfZhNij2LnYsdin2LYg2KfZhNmF2KrYp9it2Kkg2K3Yp9mE2YrYpzoge25hbWVzfS4iLAogICAgICAgICkKICAgIGFuc3dl
cnMgPSBkaWN0KHN0YXRlLmFuc3dlcnMpIGlmIHN0YXRlIGVsc2Uge30KICAgIHN0ZXAgPSBuZXh0X3N0ZXAoa2IsIHN5bXB0b21f
aWQsIGFuc3dlcnMpCiAgICBuZXdfc3RhdGUgPSBDaGF0U3RhdGUoc3ltcHRvbV9pZD1zeW1wdG9tX2lkLCBhbnN3ZXJzPWFuc3dl
cnMpCgogICAgaWYgc3RlcC5raW5kID09ICJRVUVTVElPTiIgYW5kIHN0ZXAucXVlc3Rpb24gaXMgbm90IE5vbmU6CiAgICAgICAg
cSA9IHN0ZXAucXVlc3Rpb24KICAgICAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKAogICAgICAgICAgICBpbnRlbnQ9IlNZTVBUT01f
R1VJREUiLCBhbnN3ZXI9Tm9uZSwgc3RhdGU9bmV3X3N0YXRlLAogICAgICAgICAgICBuZXh0X3F1ZXN0aW9uPU5leHRRdWVzdGlv
bihpZD1xLmlkLCB0ZXh0X2FyPXEudGV4dF9hciwgb3B0aW9ucz1PUFRJT05TKSwKICAgICAgICApCiAgICBpZiBzdGVwLmtpbmQg
PT0gIkVNRVJHRU5DWSI6CiAgICAgICAgcmV0dXJuIF9yZWZ1c2FsKCJFTUVSR0VOQ1kiLCAiUkVEX0ZMQUciLCBtZXNzYWdlcy5l
bWVyZ2VuY3koc2V0dGluZ3MuZW1lcmdlbmN5X251bWJlcikpCiAgICBpZiBzdGVwLmtpbmQgPT0gIkhBTkRPRkYiOgogICAgICAg
IHJldHVybiBfcmVmdXNhbCgiU1lNUFRPTV9HVUlERSIsIHN0ZXAucmVhc29uIG9yICJIQU5ET0ZGIiwgbWVzc2FnZXMuSEFORE9G
RikKICAgIGlmIHN0ZXAua2luZCA9PSAiUkVTVUxUIjoKICAgICAgICBmYWN0cyA9IFtGYWN0KCJlbGlnaWJsZSIsICLYp9iu2KrZ
itin2LHYp9iqINmF2KrYp9it2Kkg2KjYr9mI2YYg2LHZiNi02KrYqSDZhNmE2LnYsdi2INiv2YcgKNmF2YjYp9ivINmB2LnYp9mE
2KkpOiAiCiAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICArICLYjCAiLmpvaW4oc3RlcC5lbGlnaWJsZSkgKyAiLiIp
XQogICAgICAgIGlmIHN0ZXAuZXhjbHVkZWQ6CiAgICAgICAgICAgIGZhY3RzLmFwcGVuZChGYWN0KCJleGNsdWRlZCIsICLYp9iq
2LTYp9mEINmF2YYg2KfZhNin2YLYqtix2KfYrdin2Ko6ICIgKyAi2IwgIi5qb2luKAogICAgICAgICAgICAgICAgZiJ7aW5nfSAo
e3JlYXNvbn0pIiBmb3IgaW5nLCByZWFzb24gaW4gc3RlcC5leGNsdWRlZCkgKyAiLiIpKQogICAgICAgIGZhY3RzLmFwcGVuZChG
YWN0KCJoYW5kb2ZmIiwgItin2LPYo9mEINin2YTYtdmK2K/ZhNmKINmC2KjZhCDZhdinINiq2KfYrtivINij2Yog2K/ZiNin2Iwg
2YjYsdin2KzYuSDYp9mE2YbYtNix2Kkg2KfZhNiv2KfYrtmE2YrYqS4iKSkKICAgICAgICBpZHMgPSBbZC5pZCBmb3IgaW5nIGlu
IHN0ZXAuZWxpZ2libGUgZm9yIGQgaW4gcHJvZHVjdHNfZm9yX2luZ3JlZGllbnQoZGIsIGluZyldCiAgICAgICAgcmV0dXJuIENo
YXRSZXNwb25zZShpbnRlbnQ9IlNZTVBUT01fR1VJREUiLCBhbnN3ZXI9YnVpbGRfYW5zd2VyKGZhY3RzKSwKICAgICAgICAgICAg
ICAgICAgICAgICAgICAgIGRydWdfaWRzPWlkcywgc3RhdGU9bmV3X3N0YXRlKQogICAgcmV0dXJuIF9yZWZ1c2FsKCJTWU1QVE9N
X0dVSURFIiwgIlNZTVBUT01fVU5BVkFJTEFCTEUiLCBtZXNzYWdlcy5TWU1QVE9NX1VOQVZBSUxBQkxFKQoKCmRlZiBfZHJ1Zyhk
YjogU2Vzc2lvbiwgbWF0Y2hlcjogTWF0Y2hlciwgcmVxOiBDaGF0UmVxdWVzdCwgaW50ZW50OiBJbnRlbnQsCiAgICAgICAgICBy
ZXRyaWV2ZXI6IEh5YnJpZFJldHJpZXZlciB8IE5vbmUpIC0+IENoYXRSZXNwb25zZToKICAgIHJlc3VsdCA9IG1hdGNoZXIuc2Vh
cmNoKGRydWdfcXVlcnkocmVxLm1lc3NhZ2UpLCBsaW1pdD01KQogICAgaWYgbm90IHJlc3VsdC5pdGVtczoKICAgICAgICByZXR1
cm4gQ2hhdFJlc3BvbnNlKGludGVudD1JbnRlbnQuU0VBUkNILnZhbHVlLCBhbnN3ZXI9bWVzc2FnZXMuRFJVR19OT1RfRk9VTkQp
CiAgICBpZiBub3QgcmVzdWx0LmNvbmZpZGVudDoKICAgICAgICB0b3AgPSBkYi5nZXQoRHJ1ZywgcmVzdWx0Lml0ZW1zWzBdLmRy
dWdfaWQpCiAgICAgICAgcmV0dXJuIENoYXRSZXNwb25zZSgKICAgICAgICAgICAgaW50ZW50PUludGVudC5TRUFSQ0gudmFsdWUs
CiAgICAgICAgICAgIGFuc3dlcj1mItiq2YLYtdivIHt0b3AubmFtZV9lbiBpZiB0b3AgZWxzZSAnJ33YnyDZhNmIINmE2KPYjCDY
rNix2ZHYqCDYqtmD2KrYqCDYp9mE2KfYs9mFINio2LTZg9mEINiq2KfZhtmKLiIsCiAgICAgICAgICAgIGRydWdfaWRzPVttLmRy
dWdfaWQgZm9yIG0gaW4gcmVzdWx0Lml0ZW1zWzozXV0sCiAgICAgICAgKQogICAgZHJ1ZyA9IGRiLmdldChEcnVnLCByZXN1bHQu
aXRlbXNbMF0uZHJ1Z19pZCkKICAgIGlmIGRydWcgaXMgTm9uZToKICAgICAgICByZXR1cm4gQ2hhdFJlc3BvbnNlKGludGVudD1J
bnRlbnQuU0VBUkNILnZhbHVlLCBhbnN3ZXI9bWVzc2FnZXMuRFJVR19OT1RfRk9VTkQpCiAgICBpZiBpbnRlbnQgPT0gSW50ZW50
LkFMVEVSTkFUSVZFUzoKICAgICAgICBmYWN0cyA9IGFsdGVybmF0aXZlc19mYWN0cyhkcnVnLCBmaW5kX2FsdGVybmF0aXZlcyhk
YiwgZHJ1ZykpCiAgICAgICAgcmV0dXJuIENoYXRSZXNwb25zZShpbnRlbnQ9aW50ZW50LnZhbHVlLCBhbnN3ZXI9YnVpbGRfYW5z
d2VyKGZhY3RzKSwgZHJ1Z19pZHM9W2RydWcuaWRdKQogICAgZmFjdHMgPSBkcnVnX2ZhY3RzKGRiLCBkcnVnKQogICAgc291cmNl
cyA9IFtdCiAgICBzZWN0aW9uID0gZGV0ZWN0X3NlY3Rpb24ocmVxLm1lc3NhZ2UpCiAgICBpZiBzZWN0aW9uIGlzIG5vdCBOb25l
OgogICAgICAgICMgQSBzcGVjaWZpYyBxdWVzdGlvbjogYW5zd2VyIGl0IGZyb20gdGhlIHJldmlld2VkIGNhcmRzLCBub3Qgd2l0
aCB0aGUgd2hvbGUgZHJ1ZyBzaGVldC4KICAgICAgICBrZWVwID0geyJuYW1lIiwgInVuYXZhaWxhYmxlIn0KICAgICAgICBmYWN0
cyA9IFtmIGZvciBmIGluIGZhY3RzIGlmIGYuaWQgaW4ga2VlcCBvciBmLmlkLnN0YXJ0c3dpdGgoImZsYWciKV0KICAgICAgICBy
YWcgPSByYWdfZmFjdHMocmV0cmlldmVyLCBkcnVnLmFjdGl2ZV9pbmdyZWRpZW50cyBvciBbXSwgcmVxLm1lc3NhZ2UsIHNlY3Rp
b24pCiAgICAgICAgaWYgcmFnLmZvdW5kOgogICAgICAgICAgICBmYWN0cyArPSByYWcuZmFjdHMKICAgICAgICAgICAgc291cmNl
cyA9IHJhZy5zb3VyY2VzCiAgICAgICAgZWxpZiBzZWN0aW9uID09ICJ1c2VzIjoKICAgICAgICAgICAgZmFjdHMgKz0gW2YgZm9y
IGYgaW4gZHJ1Z19mYWN0cyhkYiwgZHJ1ZykgaWYgZi5pZCA9PSAidXNhZ2UiXQogICAgICAgIGVsc2U6CiAgICAgICAgICAgIGZh
Y3RzLmFwcGVuZChGYWN0KCJyYWdfbmEiLCBOT1RfQVZBSUxBQkxFKSkKICAgIGlmIG5vdCBkcnVnLmluX2NvcmU6CiAgICAgICAg
ZmFjdHMuYXBwZW5kKEZhY3QoInBhcnRpYWwiLCAi2KjZitin2YbYp9iqINin2YTZhdmG2KrYrCDYr9mHINmG2KfZgti12KnYjCDZ
gdmF2LQg2KjZhtmC2KrYsditINmE2Ycg2KjYr9in2KbZhC4iKSkKICAgIHJldHVybiBDaGF0UmVzcG9uc2UoaW50ZW50PUludGVu
dC5EUlVHX0lORk8udmFsdWUsIGFuc3dlcj1idWlsZF9hbnN3ZXIoZmFjdHMpLAogICAgICAgICAgICAgICAgICAgICAgICBkcnVn
X2lkcz1bZHJ1Zy5pZF0sIHNvdXJjZXM9c291cmNlcykK
'@
Write-ProjectFileB64 'backend/app/chat/service.py' $b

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

    llm_provider: str = "none"  # none | <provider id> (see app/rag/llm.py)

    # RAG over reviewed knowledge cards (docs/RAG.md)
    rag_enabled: bool = True
    knowledge_cards_dir: str = str(REPO_ROOT / "data" / "knowledge_cards")
    rag_db_path: str = "./rag.db"
    rag_embedder: str = "hash"  # "hash" = dev/test only; production: "BAAI/bge-m3"
    rag_min_dense: float = 0.35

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

# --- backend/app/main.py
$c = @'
import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .chat.triage.kb import load_kb
from .config import get_settings
from .database import Base, SessionLocal, engine
from .engines.matcher import Matcher
from .errors import error_response, install_error_handlers
from .rag.embedder import make_embedder
from .rag.retriever import HybridRetriever, RetrieverConfig
from .rag.store import SqliteStore

log = logging.getLogger("Dawaii")


def build_retriever(settings) -> HybridRetriever | None:
    path = Path(settings.rag_db_path)
    if not settings.rag_enabled or not path.exists():
        return None
    embedder = make_embedder(settings.rag_embedder)
    store = SqliteStore(path)
    if store.meta("embedder") != embedder.name:
        log.warning("rag disabled: index built with %s but configured %s (rebuild the index)",
                    store.meta("embedder"), embedder.name)
        return None
    if settings.is_production and store.meta("has_unreviewed") == "1":
        raise RuntimeError("The RAG index contains unreviewed cards; not allowed in production.")
    return HybridRetriever(store, embedder, RetrieverConfig(min_dense=settings.rag_min_dense))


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
    app.state.retriever = build_retriever(settings)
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
YXNzIFNvdXJjZVJlZihCYXNlTW9kZWwpOgogICAgbmFtZTogc3RyCiAgICByZXZpZXdlZF9ieTogc3RyCiAgICByZXZpZXdlZF9h
dDogc3RyCgoKY2xhc3MgQ2hhdFJlc3BvbnNlKEJhc2VNb2RlbCk6CiAgICBpbnRlbnQ6IHN0cgogICAgYW5zd2VyOiBzdHIgfCBO
b25lCiAgICBkcnVnX2lkczogbGlzdFtpbnRdID0gW10KICAgIHJlZnVzZWQ6IGJvb2wgPSBGYWxzZQogICAgcmVmdXNhbF9yZWFz
b246IHN0ciB8IE5vbmUgPSBOb25lCiAgICBuZXh0X3F1ZXN0aW9uOiBOZXh0UXVlc3Rpb24gfCBOb25lID0gTm9uZQogICAgc3Rh
dGU6IENoYXRTdGF0ZSB8IE5vbmUgPSBOb25lCiAgICBzb3VyY2VzOiBsaXN0W1NvdXJjZVJlZl0gPSBbXQogICAgZGlzY2xhaW1l
cjogRGlzY2xhaW1lciA9IERpc2NsYWltZXIoKQo=
'@
Write-ProjectFileB64 'backend/app/schemas.py' $b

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
numpy>=1.26
'@
Write-ProjectFile 'backend/requirements.txt' $c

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
Z2UiCkNBUkRTID0gUGF0aChfX2ZpbGVfXykucGFyZW50IC8gImZpeHR1cmVzIiAvICJjYXJkcyIKCgpkZWYgbWFrZV9kcnVnKGlk
LCBuYW1lLCAqKmt3KSAtPiBEcnVnOgogICAgYmFzZSA9IGRpY3QoCiAgICAgICAgaWQ9aWQsIHByb2R1Y3RfaWQ9ZiJwe2lkfSIs
IG5hbWVfZW49bmFtZSwgbmFtZV9hcj1Ob25lLCBuYW1lX25vcm1hbGl6ZWQ9bm9ybWFsaXplKG5hbWUpLAogICAgICAgIG5hbWVf
YXJfbm9ybWFsaXplZD1Ob25lLCBwcm9kdWN0X3R5cGU9Ik1FRElDSU5FIiwgYWN0aXZlX2luZ3JlZGllbnRfa2V5PSJwYXJhY2V0
YW1vbCIsCiAgICAgICAgYWN0aXZlX2luZ3JlZGllbnRzPVsicGFyYWNldGFtb2wiXSwgc3RyZW5ndGhfZGlzcGxheT0iNTAwIG1n
Iiwgc3RyZW5ndGhfa2V5PSI1MDBtZyIsCiAgICAgICAgZG9zYWdlX2Zvcm09IlRBQkxFVCIsIHJlbGVhc2VfdHlwZT0iSU1NRURJ
QVRFIiwgcm91dGU9Ik9SQUwiLCBwcmljZV9lZ3A9MzIuMCwKICAgICAgICBwcmljZV9taXNzaW5nPUZhbHNlLCBwcmljZV91cGRh
dGVkX2F0PWRhdGUoMjAyNiwgMTEsIDEpLCBwcmljZV9zdGFsZT1GYWxzZSwKICAgICAgICBzYXZpbmdzX2FsbG93ZWQ9VHJ1ZSwg
Y29tcGFyZV9iYXNpcz0iUEVSX1VOSVQiLCBjb21wYXJlX3ByaWNlX2VncD0zLjIsCiAgICAgICAgbWFudWZhY3R1cmVyPSJFeGFt
cGxlIFBoYXJtYSIsIGNhdGVnb3J5PSJhbmFsZ2VzaWMiLCB1c2FnZV9hcj1Ob25lLAogICAgICAgIGVxdWl2YWxlbmNlX2tleT0i
cGFyYWNldGFtb2x8NTAwbWd8VEFCTEVUfElNTUVESUFURXxPUkFMIiwgZXF1aXZhbGVuY2Vfc3RhdHVzPSJPSyIsCiAgICAgICAg
aW5fY29yZT1UcnVlLCB1bmF2YWlsYWJsZT1GYWxzZSwKICAgICkKICAgIGJhc2UudXBkYXRlKGt3KQogICAgaWYgYmFzZVsicHJp
Y2VfZWdwIl0gaXMgTm9uZToKICAgICAgICBiYXNlWyJwcmljZV9taXNzaW5nIl0gPSBUcnVlCiAgICByZXR1cm4gRHJ1ZygqKmJh
c2UpCgoKZGVmIHNlZWQoZGIpIC0+IE5vbmU6CiAgICBrZXkgPSAicGFyYWNldGFtb2x8NTAwbWd8VEFCTEVUfElNTUVESUFURXxP
UkFMIgogICAgZGIuYWRkX2FsbChbCiAgICAgICAgbWFrZV9kcnVnKDEsICJCcmFuZEEgNTAwIiksCiAgICAgICAgbWFrZV9kcnVn
KDIsICJCcmFuZEIgNTAwIiwgcHJpY2VfZWdwPTI0LjUsIGNvbXBhcmVfcHJpY2VfZWdwPTIuNDUpLAogICAgICAgIG1ha2VfZHJ1
ZygzLCAiQnJhbmRDIDUwMCIsIHByaWNlX2VncD1Ob25lLCBjb21wYXJlX3ByaWNlX2VncD1Ob25lKSwKICAgICAgICBtYWtlX2Ry
dWcoNCwgIkJyYW5kRCAxMDAwIiwgc3RyZW5ndGhfZGlzcGxheT0iMTAwMCBtZyIsIHN0cmVuZ3RoX2tleT0iMTAwMG1nIiwKICAg
ICAgICAgICAgICAgICAgZXF1aXZhbGVuY2Vfa2V5PSJwYXJhY2V0YW1vbHwxMDAwbWd8VEFCTEVUfElNTUVESUFURXxPUkFMIiks
CiAgICAgICAgbWFrZV9kcnVnKDUsICJCcmFuZEUgNTAwIFhSIiwgcmVsZWFzZV90eXBlPSJFWFRFTkRFRCIsCiAgICAgICAgICAg
ICAgICAgIGVxdWl2YWxlbmNlX2tleT0icGFyYWNldGFtb2x8NTAwbWd8VEFCTEVUfEVYVEVOREVEfE9SQUwiKSwKICAgICAgICBt
YWtlX2RydWcoNiwgIkJyYW5kRiA1MDAgc3lydXAiLCBkb3NhZ2VfZm9ybT0iU1lSVVAiLAogICAgICAgICAgICAgICAgICBlcXVp
dmFsZW5jZV9rZXk9InBhcmFjZXRhbW9sfDUwMG1nfFNZUlVQfElNTUVESUFURXxPUkFMIiksCiAgICAgICAgbWFrZV9kcnVnKDcs
ICJCcmFuZEcgc3RhbGUiLCBwcmljZV9lZ3A9MTAuMCwgY29tcGFyZV9wcmljZV9lZ3A9MS4wLCBwcmljZV9zdGFsZT1UcnVlLAog
ICAgICAgICAgICAgICAgICBlcXVpdmFsZW5jZV9rZXk9a2V5KSwKICAgICAgICBtYWtlX2RydWcoOCwgIklidXByb2ZlbiA0MDAi
LCBhY3RpdmVfaW5ncmVkaWVudF9rZXk9ImlidXByb2ZlbiIsCiAgICAgICAgICAgICAgICAgIGFjdGl2ZV9pbmdyZWRpZW50cz1b
ImlidXByb2ZlbiJdLCBzdHJlbmd0aF9rZXk9IjQwMG1nIiwKICAgICAgICAgICAgICAgICAgZXF1aXZhbGVuY2Vfa2V5PSJpYnVw
cm9mZW58NDAwbWd8VEFCTEVUfElNTUVESUFURXxPUkFMIiksCiAgICAgICAgbWFrZV9kcnVnKDksICJVbnBhcnNlZCBTdHJlbmd0
aCIsIHN0cmVuZ3RoX2tleT1Ob25lLCBzdHJlbmd0aF9kaXNwbGF5PU5vbmUsCiAgICAgICAgICAgICAgICAgIGVxdWl2YWxlbmNl
X2tleT1Ob25lLCBlcXVpdmFsZW5jZV9zdGF0dXM9Ik5PX1NUUkVOR1RIIiksCiAgICAgICAgbWFrZV9kcnVnKDEwLCAiTG9uZWx5
IDI1MCIsIGFjdGl2ZV9pbmdyZWRpZW50X2tleT0ibG9uZWx5ZHJ1ZyIsCiAgICAgICAgICAgICAgICAgIGFjdGl2ZV9pbmdyZWRp
ZW50cz1bImxvbmVseWRydWciXSwgc3RyZW5ndGhfa2V5PSIyNTBtZyIsIGNhdGVnb3J5PSJvdGhlciIsCiAgICAgICAgICAgICAg
ICAgIGVxdWl2YWxlbmNlX2tleT0ibG9uZWx5ZHJ1Z3wyNTBtZ3xUQUJMRVR8SU1NRURJQVRFfE9SQUwiKSwKICAgICAgICBtYWtl
X2RydWcoMTEsICJFeGNsdWRlZCBSb3ciLCBpbl9jb3JlPUZhbHNlLCBlcXVpdmFsZW5jZV9rZXk9Tm9uZSwKICAgICAgICAgICAg
ICAgICAgZXF1aXZhbGVuY2Vfc3RhdHVzPSJOT19GT1JNIiksCiAgICAgICAgbWFrZV9kcnVnKDEyLCAiVGVzdERydWdYIDUwMCIs
IGFjdGl2ZV9pbmdyZWRpZW50X2tleT0iaW5ncmVkaWVudF94IiwKICAgICAgICAgICAgICAgICAgYWN0aXZlX2luZ3JlZGllbnRz
PVsiaW5ncmVkaWVudF94Il0sIGNhdGVnb3J5PSJ0ZXN0Y2F0IiwKICAgICAgICAgICAgICAgICAgZXF1aXZhbGVuY2Vfa2V5PSJp
bmdyZWRpZW50X3h8NTAwbWd8VEFCTEVUfElNTUVESUFURXxPUkFMIiksCiAgICBdKQogICAgZGIuYWRkKFNhZmV0eUZsYWcoZmxh
Z190eXBlPSJET19OT1RfQ1JVU0giLCBtYXRjaF9pbmdyZWRpZW50X2tleT0icGFyYWNldGFtb2wiLAogICAgICAgICAgICAgICAg
ICAgICAgbWF0Y2hfcmVsZWFzZV90eXBlPSJFWFRFTkRFRCIsIG1hdGNoX2Rvc2FnZV9mb3JtPSJUQUJMRVQiLAogICAgICAgICAg
ICAgICAgICAgICAgc2V2ZXJpdHk9IkNBVVRJT04iLCBtZXNzYWdlX2FyPSLZhNinINiq2LPYrdmCIiwgbWVzc2FnZV9lbj0iRG8g
bm90IGNydXNoIiwKICAgICAgICAgICAgICAgICAgICAgIHNvdXJjZT0idGVzdCIsIHZlcmlmaWNhdGlvbl9zdGF0dXM9IlBSRUxJ
TUlOQVJZIikpCiAgICBkYi5hZGQoRGF0YXNldE1ldGEoaWQ9MSwgZGF0YV9zb3VyY2U9InRlc3QtZGF0YSIsIGRhdGFfdXBkYXRl
ZF9hdD1kYXRlKDIwMjYsIDYsIDEpLAogICAgICAgICAgICAgICAgICAgICAgIGxvYWRlZF9hdD1fX2ltcG9ydF9fKCJkYXRldGlt
ZSIpLmRhdGV0aW1lKDIwMjYsIDExLCAxKSwgcm93X2NvdW50PTEyLAogICAgICAgICAgICAgICAgICAgICAgIHZlcnNpb249InRl
c3QiKSkKICAgIGRiLmNvbW1pdCgpCgoKQHB5dGVzdC5maXh0dXJlKCkKZGVmIGRiKCk6CiAgICBlbmdpbmUgPSBjcmVhdGVfZW5n
aW5lKCJzcWxpdGU6Ly8iLCBjb25uZWN0X2FyZ3M9eyJjaGVja19zYW1lX3RocmVhZCI6IEZhbHNlfSwKICAgICAgICAgICAgICAg
ICAgICAgICAgICAgcG9vbGNsYXNzPVN0YXRpY1Bvb2wpCiAgICBCYXNlLm1ldGFkYXRhLmNyZWF0ZV9hbGwoZW5naW5lKQogICAg
c2Vzc2lvbiA9IHNlc3Npb25tYWtlcihiaW5kPWVuZ2luZSwgZXhwaXJlX29uX2NvbW1pdD1GYWxzZSkoKQogICAgc2VlZChzZXNz
aW9uKQogICAgeWllbGQgc2Vzc2lvbgogICAgc2Vzc2lvbi5jbG9zZSgpCgoKQHB5dGVzdC5maXh0dXJlKCkKZGVmIGtiKCk6CiAg
ICByZXR1cm4gbG9hZF9rYihGSVhUVVJFUywgRklYVFVSRVMgLyAib3RjX2luZ3JlZGllbnRzLmNzdiIpCgoKQHB5dGVzdC5maXh0
dXJlKCkKZGVmIHJldHJpZXZlcigpOgogICAgZnJvbSBhcHAucmFnLmNhcmRzIGltcG9ydCBsb2FkX2NhcmRzCiAgICBmcm9tIGFw
cC5yYWcuZW1iZWRkZXIgaW1wb3J0IEhhc2hpbmdFbWJlZGRlcgogICAgZnJvbSBhcHAucmFnLnJldHJpZXZlciBpbXBvcnQgSHli
cmlkUmV0cmlldmVyCiAgICBmcm9tIGFwcC5yYWcuc3RvcmUgaW1wb3J0IFNxbGl0ZVN0b3JlCgogICAgZW1iID0gSGFzaGluZ0Vt
YmVkZGVyKCkKICAgIHN0b3JlID0gU3FsaXRlU3RvcmUoIjptZW1vcnk6IikKICAgIHN0b3JlLnJlc2V0KGVtYi5uYW1lLCBlbWIu
ZGltKQogICAgY2h1bmtzID0gbG9hZF9jYXJkcyhDQVJEUykuY2h1bmtzCiAgICBzdG9yZS5hZGQoY2h1bmtzLCBlbWIuZW1iZWQo
W2Muc2VhcmNoX3RleHQgZm9yIGMgaW4gY2h1bmtzXSkpCiAgICByZXR1cm4gSHlicmlkUmV0cmlldmVyKHN0b3JlLCBlbWIpCgoK
QHB5dGVzdC5maXh0dXJlKCkKZGVmIGNsaWVudChkYiwga2IsIHJldHJpZXZlcik6CiAgICBhcHAgPSBjcmVhdGVfYXBwKCkKICAg
IGFwcC5zdGF0ZS5yZXRyaWV2ZXIgPSByZXRyaWV2ZXIKICAgIGFwcC5kZXBlbmRlbmN5X292ZXJyaWRlc1tnZXRfZGJdID0gbGFt
YmRhOiBkYgogICAgYXBwLnN0YXRlLm1hdGNoZXIgPSBNYXRjaGVyLmZyb21fc2Vzc2lvbihkYikKICAgIGFwcC5zdGF0ZS50cmlh
Z2Vfa2IgPSBrYgogICAgcmV0dXJuIFRlc3RDbGllbnQoYXBwLCByYWlzZV9zZXJ2ZXJfZXhjZXB0aW9ucz1GYWxzZSkK
'@
Write-ProjectFileB64 'backend/tests/conftest.py' $b

# --- backend/tests/test_api.py
# (contains Arabic: embedded as base64)
$b = @'
ZGVmIHRlc3RfaGVhbHRoKGNsaWVudCk6CiAgICBqID0gY2xpZW50LmdldCgiL2FwaS92MS9oZWFsdGgiKS5qc29uKCkKICAgIGFz
c2VydCBqWyJzdWNjZXNzIl0gYW5kIGpbImRhdGEiXVsiZHJ1Z19jb3VudCJdID09IDEyIGFuZCBqWyJkYXRhIl1bImRhdGFfdmVy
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
cmFuZEEgNTAwIikKICAgIGFzc2VydCBpbmZvWyJpbnRlbnQiXSA9PSAiRFJVR19JTkZPIiBhbmQgItin2YTYs9i52LEgMzIg2KzZ
htmK2YciIGluIGluZm9bImFuc3dlciJdCiAgICBhc3NlcnQgaW5mb1siZHJ1Z19pZHMiXSA9PSBbMV0gYW5kIGluZm9bImRpc2Ns
YWltZXIiXVsibWVzc2FnZV9lbiJdCiAgICBhbHRzID0gY2hhdChjbGllbnQsICLYqNiv2YrZhCBCcmFuZEEgNTAwIikKICAgIGFz
c2VydCBhbHRzWyJpbnRlbnQiXSA9PSAiQUxURVJOQVRJVkVTIiBhbmQgIkJyYW5kQiA1MDAiIGluIGFsdHNbImFuc3dlciJdCiAg
ICBhc3NlcnQgItmC2KfYsdmGINin2YTYs9i52LEiIGluIGFsdHNbImFuc3dlciJdICAjIHN0YWxlL21pc3NpbmcgcHJpY2VzIG5l
dmVyIGJlY29tZSAic2F2aW5ncyIKCgpkZWYgdGVzdF9jaGF0X3JlZnVzZXNfYW5kX2VzY2FsYXRlcyhjbGllbnQpOgogICAgYXNz
ZXJ0IGNoYXQoY2xpZW50LCAi2YPYp9mFINit2KjYp9mK2KkgQnJhbmRBIilbInJlZnVzYWxfcmVhc29uIl0gPT0gIkRPU0UiCiAg
ICBhc3NlcnQgY2hhdChjbGllbnQsICLYudmG2K/ZiiDYo9mE2YUg2YHZiiDYp9mE2LXYr9ixIilbImludGVudCJdID09ICJFTUVS
R0VOQ1kiCiAgICBhc3NlcnQgY2hhdChjbGllbnQsICLYo9mG2Kcg2K3Yp9mF2YQiKVsicmVmdXNhbF9yZWFzb24iXSA9PSAiU1BF
Q0lBTF9QT1BVTEFUSU9OIgoKCmRlZiB0ZXN0X2NoYXRfc3ltcHRvbV9mbG93X2VuZF90b19lbmQoY2xpZW50KToKICAgIHIgPSBj
aGF0KGNsaWVudCwgIti52YbYr9mKINi52LHYtiDYqtis2LHZitio2YoiKQogICAgYXNzZXJ0IHJbImludGVudCJdID09ICJTWU1Q
VE9NX0dVSURFIiBhbmQgclsibmV4dF9xdWVzdGlvbiJdWyJpZCJdID09ICJyZl9vbmUiCiAgICBzdGF0ZSA9IHJbInN0YXRlIl0K
ICAgIGZvciBxaWQsIGFucyBpbiBbKCJyZl9vbmUiLCAibm8iKSwgKCJnYXRlX290aGVyIiwgIm5vIiksICgiZmFjdF9hIiwgInll
cyIpXToKICAgICAgICBhc3NlcnQgc3RhdGVbImFuc3dlcnMiXS5nZXQocWlkKSBpcyBOb25lCiAgICAgICAgc3RhdGVbImFuc3dl
cnMiXVtxaWRdID0gYW5zCiAgICAgICAgciA9IGNoYXQoY2xpZW50LCAi2YbYudmFIiBpZiBhbnMgPT0gInllcyIgZWxzZSAi2YTY
pyIsIHN0YXRlKQogICAgICAgIHN0YXRlID0gclsic3RhdGUiXSBvciBzdGF0ZQogICAgYXNzZXJ0IHJbImFuc3dlciJdIGFuZCAi
aW5ncmVkaWVudF95IiBpbiByWyJhbnN3ZXIiXSBhbmQgImluZ3JlZGllbnRfeCIgaW4gclsiYW5zd2VyIl0KICAgIGFzc2VydCBu
b3QgclsicmVmdXNlZCJdCgoKZGVmIHRlc3RfY2hhdF9zeW1wdG9tX3JlZF9mbGFnX3N0b3BzKGNsaWVudCk6CiAgICBzdGF0ZSA9
IHsic3ltcHRvbV9pZCI6ICJ0ZXN0X3N5bXB0b20iLCAiYW5zd2VycyI6IHsicmZfb25lIjogInllcyJ9fQogICAgciA9IGNoYXQo
Y2xpZW50LCAi2YbYudmFIiwgc3RhdGUpCiAgICBhc3NlcnQgclsiaW50ZW50Il0gPT0gIkVNRVJHRU5DWSIgYW5kIHJbInJlZnVz
ZWQiXQoKCmRlZiB0ZXN0X2NoYXRfcmVqZWN0c190YW1wZXJlZF9zdGF0ZShjbGllbnQpOgogICAgciA9IGNsaWVudC5wb3N0KCIv
YXBpL3YxL2NoYXQiLCBqc29uPXsibWVzc2FnZSI6ICJ4MSIsICJzdGF0ZSI6IHsic3ltcHRvbV9pZCI6IE5vbmUsCiAgICAgICAg
ICAgICAgICAgICAgImFuc3dlcnMiOiB7Im1hZGVfdXAiOiAieWVzIn19fSkKICAgIGFzc2VydCByLnN0YXR1c19jb2RlID09IDQy
MiBhbmQgci5qc29uKClbImVycm9yIl1bImNvZGUiXSA9PSAiVkFMSURBVElPTl9FUlJPUiIKICAgIHIgPSBjbGllbnQucG9zdCgi
L2FwaS92MS9jaGF0IiwganNvbj17Im1lc3NhZ2UiOiAieDEiLCAic3RhdGUiOiB7InN5bXB0b21faWQiOiAidGVzdF9zeW1wdG9t
IiwKICAgICAgICAgICAgICAgICAgICAiYW5zd2VycyI6IHsiZmFjdF9hIjogIm1heWJlIn19fSkKICAgIGFzc2VydCByLnN0YXR1
c19jb2RlID09IDQyMgoKCmRlZiB0ZXN0X3N5bXB0b21fc2VydmljZV91bmF2YWlsYWJsZV93aXRob3V0X2tiKGRiKToKICAgIGZy
b20gZmFzdGFwaS50ZXN0Y2xpZW50IGltcG9ydCBUZXN0Q2xpZW50CgogICAgZnJvbSBhcHAuY2hhdC50cmlhZ2Uua2IgaW1wb3J0
IFRyaWFnZUtCCiAgICBmcm9tIGFwcC5kYXRhYmFzZSBpbXBvcnQgZ2V0X2RiCiAgICBmcm9tIGFwcC5lbmdpbmVzLm1hdGNoZXIg
aW1wb3J0IE1hdGNoZXIKICAgIGZyb20gYXBwLm1haW4gaW1wb3J0IGNyZWF0ZV9hcHAKCiAgICBhcHAgPSBjcmVhdGVfYXBwKCkK
ICAgIGFwcC5kZXBlbmRlbmN5X292ZXJyaWRlc1tnZXRfZGJdID0gbGFtYmRhOiBkYgogICAgYXBwLnN0YXRlLm1hdGNoZXIgPSBN
YXRjaGVyLmZyb21fc2Vzc2lvbihkYikKICAgIGFwcC5zdGF0ZS50cmlhZ2Vfa2IgPSBUcmlhZ2VLQigpCiAgICByID0gVGVzdENs
aWVudChhcHApLnBvc3QoIi9hcGkvdjEvY2hhdCIsIGpzb249eyJtZXNzYWdlIjogIti52KfZitiyINiv2YjYpyDZhNmE2LXYr9in
2LkifSkuanNvbigpWyJkYXRhIl0KICAgIGFzc2VydCByWyJyZWZ1c2VkIl0gYW5kIHJbInJlZnVzYWxfcmVhc29uIl0gPT0gIlNZ
TVBUT01fVU5BVkFJTEFCTEUiCg==
'@
Write-ProjectFileB64 'backend/tests/test_api.py' $b

# --- data/knowledge_cards/README.md
$c = @'
# Knowledge cards

One short, pharmacist-reviewed card per active ingredient (start with the ~200 most common).
The chatbot's RAG indexes these cards, not raw leaflets and not LLM translations.

Rules (enforced by `python -m scripts.build_index`, which fails the build on any violation):
1. Copy `_template.md`, one file per ingredient: `<active_ingredient_key>.md`.
2. Only four headings exist: What it is used for / Common side effects / Who should ask a
   pharmacist first / General instructions (Arabic equivalents are accepted, see `app/rag/policy.py`).
3. No dosing, pregnancy, breastfeeding, children, interactions or overdose sections: they are rejected.
4. No dose-like text anywhere (numbers with units, "twice daily", "every 8 hours", ...). One violation
   rejects the whole card.
5. `reviewed_by` + `reviewed_at` are required. Unreviewed cards are skipped.
6. Sources, in order of trust: EDA leaflets/SPC, then international labels. If sources disagree,
   leave the point out.
'@
Write-ProjectFile 'data/knowledge_cards/README.md' $c

# --- data/knowledge_cards/_template.md
$c = @'
---
active_ingredient_key: ""     # same key as active_ingredient_key in dawai_core.csv, e.g. paracetamol
language: ar
sources:
  - name: ""                  # e.g. EDA leaflet (Arabic) - required
    url: ""
    retrieved_at: ""
reviewed_by: ""               # a named pharmacist. Empty = the card is NOT indexed
reviewed_at: ""
---
## What it is used for
One or two plain sentences. Never write numbers with units, doses, frequencies or ages here.

## Common side effects
- one short line per effect

## Who should ask a pharmacist first
- one short line per condition (allergy, stomach ulcer, kidney disease, ...)

## General instructions
Only general wording (with water, after food, swallow whole). No doses.
'@
Write-ProjectFile 'data/knowledge_cards/_template.md' $c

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

export interface SourceRef { name: string; reviewed_by: string; reviewed_at: string }

export interface ChatResponse {
  intent: string;
  answer: string | null;
  drug_ids: number[];
  refused: boolean;
  refusal_reason: string | null;
  next_question: NextQuestion | null;
  state: ChatState | null;
  sources: SourceRef[];
  disclaimer: Disclaimer;
}
'@
Write-ProjectFile 'frontend/src/types/api.ts' $c

# --- scripts/dev.ps1
$c = @'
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
'@
Write-ProjectFile 'scripts/dev.ps1' $c


Write-Host ""
Write-Host ("Done. {0} created, {1} updated (backups kept), {2} already identical." -f $script:Created, $script:Updated, $script:Same) -ForegroundColor Green
Write-Host @"

Next steps (from $Root\backend, venv active):
  pip install -r requirements.txt          (numpy is new)
  pytest                                   (all tests should pass)
  python -m scripts.build_index --cards tests/fixtures/cards --out rag.db    (try the index on the fixture cards)
  Real cards go in $Root\data\knowledge_cards\  (see README.md there), then:  .\scripts\dev.ps1 -Task index
  Official EDA lists:  .\scripts\download-eda-lists.ps1   (then upload the PDFs to the chat)
"@ -ForegroundColor Cyan

