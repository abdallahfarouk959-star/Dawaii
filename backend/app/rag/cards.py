"""Knowledge cards: one markdown file per active ingredient, reviewed by a pharmacist.

Format: YAML front matter + `## <heading>` sections (see data/knowledge_cards/_template.md).
A card is indexed only if it is reviewed and passes the content policy. Errors are collected
per card so one bad card never silently disappears."""

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..engines.text_norm import normalize
from .policy import canonical_section, is_forbidden_heading, lint_text

_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", re.S)
_MAX_CHUNK = 420


@dataclass(frozen=True)
class Chunk:
    id: str
    ingredient_key: str
    section: str
    text: str            # patient-facing text, shown as is
    search_text: str     # normalized text used for lexical + dense search
    source_name: str
    reviewed_by: str
    reviewed_at: str


@dataclass
class CardLoad:
    chunks: list[Chunk] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    skipped_unreviewed: list[str] = field(default_factory=list)


def _split_paragraphs(body: str) -> list[str]:
    parts: list[str] = []
    for block in re.split(r"\n\s*\n", body.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        bullets = [ln.lstrip("-*• ").strip() for ln in lines if re.match(r"^[-*•]\s+", ln)]
        parts += bullets if bullets and len(bullets) == len(lines) else [" ".join(lines)]
    out: list[str] = []
    for p in parts:
        while len(p) > _MAX_CHUNK:  # split long paragraphs at a sentence boundary
            cut = max(p.rfind(". ", 0, _MAX_CHUNK), p.rfind("، ", 0, _MAX_CHUNK), _MAX_CHUNK // 2)
            out.append(p[: cut + 1].strip())
            p = p[cut + 1 :].strip()
        if p:
            out.append(p)
    return out


def parse_card(path: Path, allow_unreviewed: bool = False) -> tuple[list[Chunk], list[str], bool]:
    """Returns (chunks, errors, skipped_unreviewed)."""
    m = _FRONT.match(path.read_text(encoding="utf-8-sig"))
    if not m:
        return [], [f"{path.name}: missing front matter"], False
    meta = yaml.safe_load(m.group(1)) or {}
    key = str(meta.get("active_ingredient_key") or "").strip()
    reviewed_by = str(meta.get("reviewed_by") or "").strip()
    reviewed_at = str(meta.get("reviewed_at") or "").strip()
    sources = meta.get("sources") or []
    errors: list[str] = []
    if not key:
        errors.append(f"{path.name}: active_ingredient_key is empty")
    if not any(isinstance(s, dict) and s.get("name") for s in sources):
        errors.append(f"{path.name}: at least one source with a name is required")
    if not (reviewed_by and reviewed_at) and not allow_unreviewed:
        return [], errors, True
    if errors:
        return [], errors, False

    chunks: list[Chunk] = []
    sections = re.split(r"^##\s+(.+?)\s*$", m.group(2), flags=re.M)
    # sections = [preamble, heading1, body1, heading2, body2, ...]
    for heading, body in zip(sections[1::2], sections[2::2], strict=True):
        sid = canonical_section(heading)
        if sid is None:
            why = "forbidden (dosing/pregnancy/children/interactions are never indexed)" \
                if is_forbidden_heading(heading) else "unknown heading"
            errors.append(f"{path.name}: section '{heading}' is {why}")
            continue
        for i, para in enumerate(_split_paragraphs(body)):
            bad = lint_text(para)
            if bad:
                errors.append(f"{path.name}: dose-like text in '{heading}': {bad[:3]}")
                continue
            chunks.append(Chunk(
                id=f"{key}:{sid}:{i}", ingredient_key=key, section=sid, text=para,
                search_text=normalize(para), source_name=str(sources[0]["name"]),
                reviewed_by=reviewed_by or "UNREVIEWED", reviewed_at=reviewed_at or "",
            ))
    if errors:  # one violation invalidates the whole card: never index a partly-bad card
        return [], errors, False
    return chunks, [], False


def load_cards(cards_dir: str | Path, allow_unreviewed: bool = False) -> CardLoad:
    result = CardLoad()
    base = Path(cards_dir)
    for path in sorted(base.glob("*.md")) if base.exists() else []:
        if path.name.startswith("_"):
            continue
        chunks, errors, skipped = parse_card(path, allow_unreviewed)
        result.chunks += chunks
        result.errors += errors
        if skipped:
            result.skipped_unreviewed.append(path.name)
    return result
