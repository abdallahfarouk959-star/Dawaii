"""Transient prescription image sanitization, vision worker client, and catalog matching.

Privacy & security guarantees:
- Strictly in-memory image processing via io.BytesIO (zero disk writes, zero DB writes).
- Never logs image bytes, filenames, worker URLs/tokens, raw responses, or prescription text.
- Validates magic bytes, Pillow decoding, single-frame status, and pixel-bomb limits before
  re-encoding clean EXIF-stripped RGB bytes.
"""

from __future__ import annotations

import io
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import (
    CODE_FILE_TOO_LARGE,
    CODE_LOW_IMAGE_QUALITY,
    CODE_UNSUPPORTED_MEDIA_TYPE,
    CODE_VISION_UNAVAILABLE,
    AppError,
)
from ..models import Drug
from ..schemas import DrugSummary, RxExtractedFields, RxExtractItem, RxExtractResponse, RxMatchStatus
from ..security import RX_MAX_BODY_BYTES
from .matcher import CONFIDENT, Matcher, MatchItem
from .serializers import summary_fields
from .text_norm import normalize

log = logging.getLogger("dawai.vision")
# Prevent Pillow's internal TIFF/EXIF parsers from logging raw EXIF tag values at DEBUG level.
logging.getLogger("PIL").setLevel(logging.WARNING)

MAX_IMAGE_PIXELS = 20_000_000
MAX_CANDIDATES_PER_ITEM = 5
LOW_CONFIDENCE_THRESHOLD = 0.5
CONFIDENT_MARGIN = 5.0
MAX_WORKER_RETRIES = 1  # 1 initial attempt + 1 retry = 2 total attempts

ALLOWED_IMAGE_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
NON_DRUG_TYPES = frozenset({"lab_test", "lab", "test", "investigation", "other"})
INSTRUCTION_TYPES = frozenset({"instruction", "instructions", "note", "notes", "header"})
UNREADABLE_TOKENS = frozenset({"UNREADABLE", "[UNREADABLE]", "ILLEGIBLE", "[ILLEGIBLE]"})

DEFAULT_LOW_QUALITY_AR = (
    "الصورة غير واضحة بما يكفي لقراءة الروشتة. يرجى إعادة التصوير بإضاءة جيدة وزاوية واضحة."
)
VISION_UNAVAILABLE_MSG = (
    "Prescription reading service is temporarily unavailable. Please try again later."
)

WARN_UNREADABLE_AR = (
    "بعض السطور في الروشتة غير واضحة أو غير قابلة للقراءة. يرجى مراجعتها مع الصيدلي."
)
WARN_NOT_FOUND_AR = (
    "لم يتم العثور على بعض الأدوية المستخرجة في قاعدة البيانات. يرجى التأكد من اسم الدواء مع الصيدلي."
)
WARN_LOW_CONFIDENCE_AR = (
    "بعض الأسماء المستخرجة ذات ثقة منخفضة في القراءة. يرجى التحقق من كل دواء قبل الاعتماد عليه."
)
WARN_HIGH_FAILURE_RATE_AR = (
    "نصف الأدوية في الروشتة أو أكثر لم تتم مطابقتها؛ يُنصح بإعادة التصوير بإضاءة أوضح أو مراجعة الصيدلي."
)

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_LATIN_RE = re.compile(r"[A-Za-z]")
_ARABIC_RE = re.compile(r"[\u0600-\u06ff]")
_LEADING_LIST_OR_RX_RE = re.compile(r"^\s*(?:(?:\d+[\)\.\-:]\s*)|(?:[-•*]\s*)|(?:r\s*/\s*)|(?:rx\s*:?\s*))+", re.I)
_COATING_ABBR_RE = re.compile(r"\b[fe]\.c\.?\s*", re.I)
_DOSAGE_EXPR_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*(?:mg|mcg|ug|µg|gm|g|ml|iu|meq|%)\b",
    re.I,
)
_PERCENT_EXPR_RE = re.compile(r"\b\d+(?:\.\d+)?\s*%")
_STRENGTH_NUM_RE = re.compile(r"\b(\d+(?:\.\d+)?)\b")
_WORD_SPLIT_RE = re.compile(r"[\s,;:/()\[\]\-+]+")

_DRUG_NAME_NOISE_TOKENS = frozenset(
    {
        "rx",
        "r",
        "tab",
        "tabs",
        "tablet",
        "tablets",
        "cap",
        "caps",
        "capsule",
        "capsules",
        "gel",
        "cream",
        "oint",
        "ointment",
        "syrup",
        "syr",
        "susp",
        "suspension",
        "amp",
        "amps",
        "ampoule",
        "ampoules",
        "vial",
        "vials",
        "inj",
        "injection",
        "drops",
        "drop",
        "spray",
        "supp",
        "suppository",
        "sachet",
        "sachets",
        "lotion",
        "solution",
        "sol",
        "powder",
        "inhaler",
        "patch",
        "fc",
        "f.c",
        "ec",
        "e.c",
        "mg",
        "mcg",
        "ug",
        "gm",
        "g",
        "ml",
        "iu",
        "meq",
        "od",
        "bd",
        "bid",
        "tid",
        "qid",
        "prn",
        "po",
        "iv",
        "im",
        "sc",
        "oral",
        "topical",
        "box",
        "strip",
        "strips",
        "pack",
        "bottle",
    }
)

_ARABIC_INSTRUCTION_KEYWORDS = frozenset(
    {
        "قرص",
        "قرصين",
        "اقراص",
        "كبسول",
        "كبسوله",
        "كبسولتين",
        "كبسولات",
        "مره",
        "مرتين",
        "مرات",
        "يوم",
        "يوميا",
        "ساعه",
        "ساعات",
        "صباحا",
        "مساء",
        "مساءا",
        "ليلا",
        "بعد",
        "قبل",
        "اكل",
        "الاكل",
        "طعام",
        "الطعام",
        "فطار",
        "فطور",
        "غداء",
        "عشاء",
        "نوم",
        "النوم",
        "لزوم",
        "اللزوم",
        "لمده",
        "مده",
        "ايام",
        "اسبوع",
        "اسبوعين",
        "شهر",
        "ملعقه",
        "معلقه",
        "ملاعق",
        "نقط",
        "نقطه",
        "قطره",
        "دهان",
        "موضعي",
        "موضعيا",
        "استشاره",
        "متابعه",
        "اعاده",
        "جرعه",
        "نصف",
        "نص",
        "واحد",
        "واحده",
        "كل",
        "عند",
        "تؤخذ",
        "يؤخذ",
        "يدهن",
        "يوضع",
        "مضمضه",
        "غرغره",
        "استنشاق",
        "بخاخه",
        "بختين",
        "حقنه",
        "عضل",
        "وريد",
    }
)


_FORM_FROM_RAW_RE = re.compile(
    r"\b(tablets?|tabs?|capsules?|caps?|syrup|syr|suspension|susp|cream|ointment|oint|gel|"
    r"drops?|spray|ampoules?|amps?|vials?|injection|inj|sachets?|suppositor(?:y|ies)|supp|"
    r"lotion|solution|sol|powder|inhaler|patch)\b",
    re.I,
)

_FORM_TOKEN_MAP: dict[str, str] = {
    "tab": "TABLET",
    "tabs": "TABLET",
    "tablet": "TABLET",
    "tablets": "TABLET",
    "cap": "CAPSULE",
    "caps": "CAPSULE",
    "capsule": "CAPSULE",
    "capsules": "CAPSULE",
    "syr": "SYRUP",
    "syrup": "SYRUP",
    "susp": "SUSPENSION",
    "suspension": "SUSPENSION",
    "cream": "CREAM",
    "oint": "OINTMENT",
    "ointment": "OINTMENT",
    "gel": "GEL",
    "drop": "DROPS",
    "drops": "DROPS",
    "spray": "SPRAY",
    "amp": "INJECTION",
    "amps": "INJECTION",
    "ampoule": "INJECTION",
    "ampoules": "INJECTION",
    "vial": "INJECTION",
    "vials": "INJECTION",
    "inj": "INJECTION",
    "injection": "INJECTION",
    "sachet": "SACHET",
    "sachets": "SACHET",
    "supp": "SUPPOSITORY",
    "suppository": "SUPPOSITORY",
    "suppositories": "SUPPOSITORY",
    "lotion": "LOTION",
    "sol": "SOLUTION",
    "solution": "SOLUTION",
    "powder": "POWDER",
    "inhaler": "INHALER",
    "patch": "PATCH",
}


class _WorkerItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    raw_text: str | None = None
    name: str | None = None
    name_guess: str | None = None
    strength: str | None = None
    strength_guess: str | None = None
    form: str | None = None
    form_guess: str | None = None
    instructions: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=100.0)
    type: str = "drug"
    item_type: str | None = None
    status: str | None = None
    unreadable: bool = False

    @model_validator(mode="after")
    def _validate_has_text_or_unreadable(self) -> _WorkerItem:
        if self.confidence > 1.0:
            self.confidence = round(self.confidence / 100.0, 4)
        has_text = any(
            isinstance(val, str) and val.strip()
            for val in (self.raw_text, self.name, self.name_guess)
        )
        is_marked_unreadable = self.unreadable or (self.status or "").strip().upper() == "UNREADABLE"
        if not has_text and not is_marked_unreadable:
            raise ValueError("Worker item must contain text or be marked unreadable.")
        return self


class _WorkerResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    ok: bool | None = None
    success: bool | None = None
    retake_warning: bool = False
    error_code: str | None = None
    message_ar: str | None = None
    message: str | None = None
    items: list[_WorkerItem] | None = None
    drugs: list[_WorkerItem] | None = None
    medications: list[str | _WorkerItem] | None = None
    lab_tests: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    safety_warnings: list[str] = Field(default_factory=list)

    @field_validator("lab_tests", "warnings", "safety_warnings", mode="before")
    @classmethod
    def _coerce_string_entries(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        normalized: list[str] = []
        for entry in value:
            if isinstance(entry, str):
                text = entry.strip()
                if text:
                    normalized.append(text)
            elif isinstance(entry, dict):
                for key in ("message_ar", "message", "text", "label", "name"):
                    candidate = entry.get(key)
                    if isinstance(candidate, str) and candidate.strip():
                        normalized.append(candidate.strip())
                        break
        return normalized

    @model_validator(mode="after")
    def _validate_items_present_when_ok(self) -> _WorkerResponse:
        if self.ok is None:
            self.ok = bool(self.success) if self.success is not None else True
        if self.items is None and self.drugs is not None:
            self.items = self.drugs
        if self.items is None and self.medications is not None:
            converted: list[_WorkerItem] = []
            for entry in self.medications:
                if isinstance(entry, _WorkerItem):
                    converted.append(entry)
                elif isinstance(entry, str) and entry.strip():
                    converted.append(_WorkerItem(raw_text=entry.strip(), confidence=0.85))
            self.items = converted
        if self.ok and self.items is None:
            raise ValueError("Worker response with ok=true must include 'items', 'drugs', or 'medications'.")
        return self


@dataclass
class ExtractedDrugDraft:
    raw_text: str
    extracted: RxExtractedFields
    search_query: str
    confidence: float
    unreadable: bool = False


@dataclass
class VisionExtractionResult:
    drugs: list[ExtractedDrugDraft] = field(default_factory=list)
    lab_tests: list[str] = field(default_factory=list)
    worker_warnings: list[str] = field(default_factory=list)


def _detect_magic_format(data: bytes) -> str | None:
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "JPEG"
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def _sanitize_text(value: str | None, *, max_len: int = 300) -> str:
    if not value:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", value).strip()
    return cleaned[:max_len]


def validate_and_sanitize_image(raw_bytes: bytes) -> bytes:
    """Validate JPEG/PNG/WebP magic bytes + Pillow decode, cap pixels, reject animations, strip EXIF."""
    if not raw_bytes:
        raise AppError(
            415,
            CODE_UNSUPPORTED_MEDIA_TYPE,
            "Only JPEG, PNG, and WebP images are supported.",
        )
    if len(raw_bytes) > RX_MAX_BODY_BYTES:
        raise AppError(413, CODE_FILE_TOO_LARGE, "Request body is too large.")

    magic_fmt = _detect_magic_format(raw_bytes)
    if magic_fmt is None:
        raise AppError(
            415,
            CODE_UNSUPPORTED_MEDIA_TYPE,
            "Only JPEG, PNG, and WebP images are supported.",
        )

    src = io.BytesIO(raw_bytes)
    out = io.BytesIO()
    try:
        with Image.open(src) as img:
            if img.format not in ALLOWED_IMAGE_FORMATS or img.format != magic_fmt:
                raise AppError(
                    415,
                    CODE_UNSUPPORTED_MEDIA_TYPE,
                    "Only JPEG, PNG, and WebP images are supported.",
                )

            if getattr(img, "is_animated", False) or getattr(img, "n_frames", 1) > 1:
                raise AppError(
                    415,
                    CODE_UNSUPPORTED_MEDIA_TYPE,
                    "Animated or multi-frame images are not supported.",
                )

            width, height = img.size
            if width <= 0 or height <= 0:
                raise AppError(
                    415,
                    CODE_UNSUPPORTED_MEDIA_TYPE,
                    "Invalid image dimensions.",
                )
            if width * height > MAX_IMAGE_PIXELS:
                raise AppError(
                    413,
                    CODE_FILE_TOO_LARGE,
                    "Image resolution exceeds the maximum allowed pixel limit.",
                )

            img.load()
            transposed = ImageOps.exif_transpose(img)
            tw, th = transposed.size
            if tw * th > MAX_IMAGE_PIXELS:
                raise AppError(
                    413,
                    CODE_FILE_TOO_LARGE,
                    "Image resolution exceeds the maximum allowed pixel limit.",
                )

            if transposed.mode in ("RGBA", "LA") or (
                transposed.mode == "P" and "transparency" in transposed.info
            ):
                rgba = transposed.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                rgb = background
            else:
                rgb = transposed.convert("RGB")

            # Re-encode clean RGB pixels with no EXIF/ICC/comment metadata.
            rgb.save(out, format="JPEG", quality=92)
            return out.getvalue()
    except AppError:
        raise
    except Image.DecompressionBombError as exc:
        raise AppError(
            413,
            CODE_FILE_TOO_LARGE,
            "Image resolution exceeds the maximum allowed pixel limit.",
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise AppError(
            415,
            CODE_UNSUPPORTED_MEDIA_TYPE,
            "Only valid JPEG, PNG, and WebP images are supported.",
        ) from exc
    finally:
        src.close()
        out.close()


def is_arabic_only_instruction(text: str) -> bool:
    """Return True for Arabic-only dosing/instruction lines (no Latin letters)."""
    if not text or _LATIN_RE.search(text) or not _ARABIC_RE.search(text):
        return False
    norm = normalize(text, strip_definite_article=False)
    tokens = [tok for tok in norm.split(" ") if tok]
    if not tokens:
        return True
    return any(tok in _ARABIC_INSTRUCTION_KEYWORDS for tok in tokens)


def normalize_extracted_drug_name(raw_name: str) -> str:
    """Strip Rx prefixes, embedded dosage units, and dosage/form noise tokens for catalog lookup."""
    text = _sanitize_text(raw_name, max_len=200)
    if not text:
        return ""
    text = _LEADING_LIST_OR_RX_RE.sub("", text)
    text = _COATING_ABBR_RE.sub(" ", text)
    text = _DOSAGE_EXPR_RE.sub(" ", text)
    text = _PERCENT_EXPR_RE.sub(" ", text)

    cleaned_tokens: list[str] = []
    for raw_tok in _WORD_SPLIT_RE.split(text):
        tok = raw_tok.strip().strip(".")
        if not tok:
            continue
        lower = tok.lower()
        if lower in _DRUG_NAME_NOISE_TOKENS:
            continue
        cleaned_tokens.append(tok)

    # Drop standalone trailing numeric tokens left after stripping units (e.g. "Panadol 500").
    while len(cleaned_tokens) > 1 and cleaned_tokens[-1].replace(".", "", 1).isdigit():
        cleaned_tokens.pop()

    return " ".join(cleaned_tokens).strip()


def _parse_worker_result(parsed: _WorkerResponse) -> VisionExtractionResult:
    result = VisionExtractionResult()
    seen_labs: set[str] = set()

    for raw_lab in parsed.lab_tests:
        lab = _sanitize_text(raw_lab, max_len=200)
        if lab and lab.lower() not in seen_labs:
            seen_labs.add(lab.lower())
            result.lab_tests.append(lab)

    for raw_warn in (*parsed.warnings, *parsed.safety_warnings):
        warn = _sanitize_text(raw_warn, max_len=300)
        if warn and warn not in result.worker_warnings:
            result.worker_warnings.append(warn)
    if parsed.retake_warning and DEFAULT_LOW_QUALITY_AR not in result.worker_warnings:
        result.worker_warnings.append(DEFAULT_LOW_QUALITY_AR)

    for item in parsed.items or []:
        kind = (item.item_type or item.type or "drug").strip().lower()
        raw_text = _sanitize_text(item.raw_text or item.name_guess or item.name or "", max_len=250)
        raw_name = _sanitize_text(item.name or item.name_guess or item.raw_text or "", max_len=200)
        strength = _sanitize_text(item.strength or item.strength_guess, max_len=80) or None
        form = _sanitize_text(item.form or item.form_guess, max_len=60) or None
        instructions = _sanitize_text(item.instructions, max_len=200) or None
        if strength is None and raw_text:
            m_str = _DOSAGE_EXPR_RE.search(raw_text) or _PERCENT_EXPR_RE.search(raw_text)
            if m_str:
                strength = _sanitize_text(m_str.group(0), max_len=80) or None
        if form is None and raw_text:
            m_frm = _FORM_FROM_RAW_RE.search(raw_text)
            if m_frm:
                form = _FORM_TOKEN_MAP.get(m_frm.group(1).lower())

        if kind in INSTRUCTION_TYPES:
            continue

        if kind in NON_DRUG_TYPES:
            lab_label = raw_text or raw_name
            if lab_label and lab_label.lower() not in seen_labs:
                seen_labs.add(lab_label.lower())
                result.lab_tests.append(lab_label)
            continue

        is_unreadable = (
            item.unreadable
            or (item.status or "").strip().upper() == "UNREADABLE"
            or raw_text.upper() in UNREADABLE_TOKENS
            or raw_name.upper() in UNREADABLE_TOKENS
            or "UNREADABLE" in raw_text.upper()
            or "UNREADABLE" in raw_name.upper()
        )

        if not is_unreadable and is_arabic_only_instruction(raw_name or raw_text):
            continue

        cleaned_name = "" if is_unreadable else normalize_extracted_drug_name(raw_name)
        if not is_unreadable and not cleaned_name and is_arabic_only_instruction(raw_text):
            continue

        display_name = cleaned_name or ("" if is_unreadable else raw_name)
        extracted = RxExtractedFields(
            name=display_name,
            strength=strength,
            form=form,
            instructions=instructions,
        )
        result.drugs.append(
            ExtractedDrugDraft(
                raw_text=raw_text or display_name or "UNREADABLE",
                extracted=extracted,
                search_query=cleaned_name,
                confidence=round(float(item.confidence), 3),
                unreadable=is_unreadable,
            )
        )

    return result


async def extract_from_image(raw_bytes: bytes, settings: Settings) -> VisionExtractionResult:
    """Validate/sanitize image in memory and call the Qwen3-VL GPU worker with 1 retry."""
    clean_bytes = validate_and_sanitize_image(raw_bytes)

    if not settings.vision_api_url:
        raise AppError(503, CODE_VISION_UNAVAILABLE, VISION_UNAVAILABLE_MSG)

    base_url = settings.vision_api_url.rstrip("/")
    is_analyze_rx = base_url.lower().endswith("/analyze-rx")
    if is_analyze_rx or base_url.lower().endswith("/extract"):
        endpoint = base_url
    else:
        endpoint = f"{base_url}/extract"
    file_field = "file" if is_analyze_rx else "image"
    headers = {"X-Vision-Token": settings.vision_api_token} if settings.vision_api_token else {}
    timeout = httpx.Timeout(settings.vision_timeout_seconds)

    attempts = 1 + MAX_WORKER_RETRIES
    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(1, attempts + 1):
            try:
                response = await client.post(
                    endpoint,
                    files={file_field: ("rx.jpg", clean_bytes, "image/jpeg")},
                    headers=headers,
                )
                payload = response.json()
                parsed = _WorkerResponse.model_validate(payload)
            except (httpx.HTTPError, ValueError, ValidationError) as exc:
                log.warning(
                    "vision worker failure attempt=%d/%d error_type=%s",
                    attempt,
                    attempts,
                    type(exc).__name__,
                )
                if attempt >= attempts:
                    raise AppError(503, CODE_VISION_UNAVAILABLE, VISION_UNAVAILABLE_MSG) from None
                continue

            if not parsed.ok:
                err_code = (parsed.error_code or "").strip().upper()
                if err_code in {
                    CODE_LOW_IMAGE_QUALITY,
                    "NO_MEDICATIONS_DETECTED",
                    "NO_DRUGS_FOUND",
                    "UNREADABLE_IMAGE",
                }:
                    quality_msg = (
                        _sanitize_text(parsed.message_ar or parsed.message, max_len=300)
                        or DEFAULT_LOW_QUALITY_AR
                    )
                    raise AppError(422, CODE_LOW_IMAGE_QUALITY, quality_msg)

                log.warning(
                    "vision worker returned ok=false attempt=%d/%d status=%d",
                    attempt,
                    attempts,
                    response.status_code,
                )
                if attempt >= attempts:
                    raise AppError(503, CODE_VISION_UNAVAILABLE, VISION_UNAVAILABLE_MSG)
                continue

            if response.status_code != 200:
                log.warning(
                    "vision worker non-200 attempt=%d/%d status=%d",
                    attempt,
                    attempts,
                    response.status_code,
                )
                if attempt >= attempts:
                    raise AppError(503, CODE_VISION_UNAVAILABLE, VISION_UNAVAILABLE_MSG)
                continue

            return _parse_worker_result(parsed)

    raise AppError(503, CODE_VISION_UNAVAILABLE, VISION_UNAVAILABLE_MSG)


def _match_draft(draft: ExtractedDrugDraft, matcher: Matcher) -> list[MatchItem]:
    if draft.unreadable:
        return []
    query = draft.search_query
    if len(normalize(query)) < 2:
        return []

    if draft.extracted.strength:
        num_match = _STRENGTH_NUM_RE.search(draft.extracted.strength)
        if num_match and num_match.group(1) not in query.split():
            with_strength = matcher.search(
                f"{query} {num_match.group(1)}", limit=MAX_CANDIDATES_PER_ITEM
            )
            # A shared strength can boost a fuzzy name's score without resolving its identity.
            if with_strength.confident and with_strength.items[0].name_prefix:
                return with_strength.items

    return matcher.search(query, limit=MAX_CANDIDATES_PER_ITEM).items


def _classify_matches(hits: list[MatchItem]) -> tuple[RxMatchStatus, list[MatchItem]]:
    if not hits:
        return "NOT_FOUND", []
    top = hits[0]
    if top.score >= CONFIDENT:
        if len(hits) == 1:
            return "MATCHED", [top]
        second = hits[1]
        if second.score < CONFIDENT or (top.score - second.score) >= CONFIDENT_MARGIN:
            return "MATCHED", [top]
        return "AMBIGUOUS", hits[:MAX_CANDIDATES_PER_ITEM]
    return "AMBIGUOUS", hits[:MAX_CANDIDATES_PER_ITEM]


def resolve_extraction(
    extraction: VisionExtractionResult,
    db: Session,
    matcher: Matcher,
    *,
    expose_image_urls: bool = False,
    allowed_image_hosts: Iterable[str] = (),
) -> RxExtractResponse:
    """Resolve extracted drug drafts through matcher.py against read-only DB and build warnings."""
    matched_per_draft: list[tuple[RxMatchStatus, list[MatchItem]]] = []
    all_ids: list[int] = []
    seen_ids: set[int] = set()

    for draft in extraction.drugs:
        hits = _match_draft(draft, matcher)
        status, selected = _classify_matches(hits)
        matched_per_draft.append((status, selected))
        for m in selected:
            if m.drug_id not in seen_ids:
                seen_ids.add(m.drug_id)
                all_ids.append(m.drug_id)

    drugs_by_id = (
        {d.id: d for d in db.scalars(select(Drug).where(Drug.id.in_(all_ids)))}
        if all_ids
        else {}
    )

    items: list[RxExtractItem] = []
    has_unreadable = False
    has_not_found = False
    has_low_confidence = False
    not_found_count = 0

    for draft, (status, selected) in zip(extraction.drugs, matched_per_draft, strict=True):
        candidates = [
            DrugSummary(
                **summary_fields(
                    drugs_by_id[m.drug_id],
                    expose_image_urls=expose_image_urls,
                    allowed_image_hosts=allowed_image_hosts,
                )
            )
            for m in selected
            if m.drug_id in drugs_by_id
        ]
        if not candidates:
            status = "NOT_FOUND"

        if draft.unreadable:
            has_unreadable = True
        if status == "NOT_FOUND":
            has_not_found = True
            not_found_count += 1
        if draft.confidence < LOW_CONFIDENCE_THRESHOLD:
            has_low_confidence = True

        items.append(
            RxExtractItem(
                raw_text=draft.raw_text,
                extracted=draft.extracted,
                confidence=draft.confidence,
                status=status,
                candidates=candidates,
            )
        )

    warnings: list[str] = list(extraction.worker_warnings)

    def _add_warning(msg: str) -> None:
        if msg not in warnings:
            warnings.append(msg)

    if has_unreadable:
        _add_warning(WARN_UNREADABLE_AR)
    if has_not_found:
        _add_warning(WARN_NOT_FOUND_AR)
    if has_low_confidence:
        _add_warning(WARN_LOW_CONFIDENCE_AR)
    if items and (not_found_count * 2 >= len(items)):
        _add_warning(WARN_HIGH_FAILURE_RATE_AR)

    return RxExtractResponse(
        items=items,
        lab_tests=list(extraction.lab_tests),
        warnings=warnings,
    )
