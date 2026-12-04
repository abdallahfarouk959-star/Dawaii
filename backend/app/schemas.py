"""Pydantic contract and input/URL validation helpers (PRD v0.2 + v0.3).

frontend/src/types/api.ts must mirror these response models field for field.
"""

import re
import unicodedata
from collections.abc import Iterable
from typing import Annotated, Generic, Literal, TypeVar
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from .errors import AppError

T = TypeVar("T")

MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 100
MAX_RAW_QUERY_LENGTH = 1000
MIN_LIMIT = 1
MAX_LIMIT = 25
DEFAULT_LIMIT = 10
MIN_DRUG_ID = 1
MAX_DRUG_ID = 2**53 - 1
MAX_IMAGE_URL_LENGTH = 500
MIN_INTERACTION_DRUGS = 2
MAX_INTERACTION_DRUGS = 10

# Precompiled single character class (linear time, zero backtracking).
_STRIP_UNSAFE_QUERY_CHARS = re.compile(
    r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]+"
)
_URL_DISALLOWED_CHARS = re.compile(r"[\x00-\x20\x7f]")

ReleaseType = Literal["IMMEDIATE", "EXTENDED", "UNSPECIFIED"]
MatchGrade = Literal["A", "B", "C", "D"]
EquivalentsNote = Literal["INSUFFICIENT_DATA", "NONE_FOUND"]
PriceNote = Literal["STALE_PRICE", "PRICE_MISSING", "BASIS_MISMATCH"]
CompareBasis = Literal["PER_UNIT", "PER_ML", "PER_G"]
SafetyFlagType = Literal["NTI", "DO_NOT_CRUSH", "CONTROLLED", "PREGNANCY_RISK"]
SafetySeverity = Literal["INFO", "CAUTION"]
InteractionSeverity = Literal["CONTRAINDICATED", "MAJOR"]
VerificationStatus = Literal["PRELIMINARY", "PHARMACIST_REVIEWED"]
HealthStatus = Literal["ok", "degraded"]
MatchedOn = Literal["name_en", "name_ar", "active_ingredient", "barcode"]
RxMatchStatus = Literal["MATCHED", "AMBIGUOUS", "NOT_FOUND"]

DISCLAIMER_AR = (
    "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، "
    "وتأكد من السعر في الصيدلية."
)
DISCLAIMER_EN = (
    "This information is for guidance only. Consult your pharmacist or doctor before "
    "changing any medicine, and confirm the price at the pharmacy."
)


def sanitize_search_query(raw_q: str) -> str:
    """NFKC-normalize q, strip control/zero-width/bidi chars, and enforce 2 <= len <= 100."""
    if len(raw_q) > MAX_RAW_QUERY_LENGTH:
        raise AppError(
            422,
            "VALIDATION_ERROR",
            "The request contains invalid fields.",
            [{"field": "q", "message": "Maximum length is 100 characters."}],
        )
    normalized = unicodedata.normalize("NFKC", raw_q)
    cleaned = _STRIP_UNSAFE_QUERY_CHARS.sub("", normalized).strip()
    if len(cleaned) < MIN_QUERY_LENGTH:
        raise AppError(
            422,
            "QUERY_TOO_SHORT",
            "Query must be at least 2 characters.",
            [{"field": "q", "message": "Minimum length is 2."}],
        )
    if len(cleaned) > MAX_QUERY_LENGTH:
        raise AppError(
            422,
            "VALIDATION_ERROR",
            "The request contains invalid fields.",
            [{"field": "q", "message": "Maximum length is 100 characters."}],
        )
    return cleaned


def validate_drug_id(drug_id: int) -> int:
    """Enforce JS-safe positive integer bounds (1 <= id < 2**53); else 404 DRUG_NOT_FOUND."""
    if drug_id < MIN_DRUG_ID or drug_id > MAX_DRUG_ID:
        raise AppError(404, "DRUG_NOT_FOUND", "Drug not found.")
    return drug_id


def validate_drug_id_list(raw_ids: str) -> list[int]:
    """Parse 2..10 unique comma-separated JS-safe positive drug IDs; else 422 VALIDATION_ERROR."""
    cleaned = unicodedata.normalize("NFKC", raw_ids or "").strip()
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    unique_ids: list[int] = []
    seen: set[int] = set()
    for part in parts:
        if not part.isdigit():
            raise AppError(
                422,
                "VALIDATION_ERROR",
                "The request contains invalid fields.",
                [{"field": "drug_ids", "message": "All drug IDs must be positive integers."}],
            )
        val = int(part)
        if val < MIN_DRUG_ID or val > MAX_DRUG_ID:
            raise AppError(
                422,
                "VALIDATION_ERROR",
                "The request contains invalid fields.",
                [{"field": "drug_ids", "message": "Drug ID out of valid range."}],
            )
        if val not in seen:
            seen.add(val)
            unique_ids.append(val)
    if len(unique_ids) < MIN_INTERACTION_DRUGS or len(unique_ids) > MAX_INTERACTION_DRUGS:
        raise AppError(
            422,
            "VALIDATION_ERROR",
            "The request contains invalid fields.",
            [
                {
                    "field": "drug_ids",
                    "message": (
                        f"Provide between {MIN_INTERACTION_DRUGS} and "
                        f"{MAX_INTERACTION_DRUGS} unique drug IDs."
                    ),
                }
            ],
        )
    return unique_ids


_BARCODE_RE = re.compile(r"^\d{6,18}$")
_GS1_GTIN14_RE = re.compile(r"^(?:\(01\)|01)(\d{14})(?:$|[\(\x1d]|1[07]|21)")


def validate_barcode(raw_barcode: str) -> str:
    """Validate EAN/GTIN barcode (6..18 digits) or extract GTIN from a GS1 DataMatrix/QR string."""
    cleaned = unicodedata.normalize("NFKC", raw_barcode or "").strip()
    gs1 = _GS1_GTIN14_RE.match(cleaned)
    if gs1:
        gtin14 = gs1.group(1)
        cleaned = gtin14[1:] if gtin14.startswith("0") else gtin14
    elif len(cleaned) == 14 and cleaned.startswith("0") and cleaned.isdigit():
        cleaned = cleaned[1:]
    if not _BARCODE_RE.fullmatch(cleaned) or set(cleaned) == {"0"}:
        raise AppError(
            422,
            "VALIDATION_ERROR",
            "The request contains invalid fields.",
            [{"field": "barcode", "message": "Barcode must be 6 to 18 digits or a valid GS1 GTIN."}],
        )
    return cleaned


def sanitize_image_url(
    url: str | None,
    *,
    expose: bool,
    allowed_hosts: Iterable[str],
) -> str | None:
    """Return url only when exposed, HTTPS, no credentials, len <= 500, and exact allowed host."""
    if not expose or not url:
        return None
    cleaned = url.strip()
    if not cleaned or len(cleaned) > MAX_IMAGE_URL_LENGTH:
        return None
    if _URL_DISALLOWED_CHARS.search(cleaned):
        return None

    safe_hosts = {
        h.strip().lower()
        for h in allowed_hosts
        if h and h.strip() and "*" not in h
    }
    if not safe_hosts:
        return None

    try:
        parsed = urlsplit(cleaned)
    except ValueError:
        return None

    if parsed.scheme.lower() != "https":
        return None
    if not parsed.netloc or "@" in parsed.netloc:
        return None
    hostname = parsed.hostname
    if not hostname:
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    if port is not None or parsed.netloc.lower() != hostname.lower():
        return None
    if hostname.lower() not in safe_hosts:
        return None
    return cleaned


class SearchQueryParams(BaseModel):
    """Validated query parameters for GET /api/v1/drugs/search."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    q: str
    limit: int = Field(default=DEFAULT_LIMIT, ge=MIN_LIMIT, le=MAX_LIMIT)
    page: int = Field(default=1, ge=1, le=20)
    dosage_form: str | None = Field(default=None, max_length=40)
    max_price: float | None = Field(default=None, gt=0, le=1000000)
    exclude_ingredient: str | None = Field(default=None, min_length=2, max_length=100)
    in_core_only: bool = False
    hide_unavailable: bool = False


class Envelope(BaseModel, Generic[T]):
    success: bool = True
    data: T


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []


class ErrorEnvelope(BaseModel):
    success: bool = False
    error: ErrorBody


class Disclaimer(BaseModel):
    message_ar: str = DISCLAIMER_AR
    message_en: str = DISCLAIMER_EN


class DrugSummary(BaseModel):
    id: int
    name_en: str
    name_ar: str | None
    active_ingredients: list[str]
    strength_display: str | None
    dosage_form: str | None
    release_type: ReleaseType
    price_egp: float | None  # null = not available, never 0
    price_updated_at: str | None
    price_stale: bool
    manufacturer: str | None
    in_core: bool
    image_url: str | None = None


class SafetyFlagOut(BaseModel):
    type: SafetyFlagType
    severity: SafetySeverity
    message_ar: str
    message_en: str
    source: str
    verification_status: VerificationStatus


class DrugDetail(DrugSummary):
    category: str | None
    category_name_ar: str | None
    pharmacology_en: str | None
    usage_ar: str | None
    unavailable: bool
    barcode: str | None = None
    old_price_egp: float | None = None
    pack_size: int | None = None
    unit_price_egp: float | None = None
    volume: str | None = None
    usage_source: str | None = None
    pharmacology_source: str | None = None
    pack_size_display: str | None = None
    price_status_ar: str | None = None
    therapeutic_uses: list[str] = []
    dispensing_status: str | None = None
    overview_ar: str | None = None
    ingredients_ar: str | None = None
    dosage_ar: str | None = None
    side_effects_ar: str | None = None
    contraindications_ar: str | None = None
    warnings_ar: str | None = None


class InteractionItem(BaseModel):
    drug_a_id: int
    drug_a_name: str
    drug_b_id: int
    drug_b_name: str
    ingredient_a: str
    ingredient_b: str
    severity: InteractionSeverity
    message_ar: str
    message_en: str
    source: str
    verification_status: VerificationStatus


class InteractionCheckResponse(BaseModel):
    drug_ids: list[int]
    checked_drugs: list[DrugSummary]
    total_interactions: int
    has_contraindicated: bool
    interactions: list[InteractionItem]
    disclaimer: Disclaimer


class DrugCategory(BaseModel):
    slug: str
    name_ar: str
    name_en: str
    description_ar: str
    icon_key: str
    core_count: int
    total_count: int


class CategoryDrugPage(BaseModel):
    slug: str
    page: int
    limit: int
    core_only: bool
    total: int
    total_pages: int
    items: list[DrugSummary]


class Pharmacy(BaseModel):
    id: str
    name: str
    name_en: str | None
    lat: float
    lon: float
    distance_m: float
    address: str | None
    phone: str | None
    opening_hours: str | None
    is_24_7: bool
    navigation_url: str
    district: str | None = None
    has_delivery: bool | None = None


class PharmacyDistrict(BaseModel):
    district: str
    lat: float
    lon: float


class NearbyPharmaciesResponse(BaseModel):
    lat: float
    lon: float
    radius: int
    total: int
    items: list[Pharmacy]
    districts: list[PharmacyDistrict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PharmacyArea(BaseModel):
    id: str
    display_name: str
    lat: float
    lon: float


class SearchItem(DrugSummary):
    match_score: float
    matched_on: MatchedOn
    barcode: str | None = None


class SearchResponse(BaseModel):
    query: str
    normalized_query: str
    did_you_mean: str | None
    total: int
    items: list[SearchItem]


class Evidence(BaseModel):
    data_source: str
    data_updated_at: str | None
    verification_status: VerificationStatus
    bioequivalence: str  # NOT_VERIFIED unless the data says otherwise
    matched_fields: dict[str, bool]


class AlternativeItem(DrugSummary):
    match_grade: MatchGrade
    compare_basis: CompareBasis | None
    compare_price_egp: float | None
    price_difference_egp: float | None  # per compare_basis; negative = cheaper
    price_difference_pct: float | None
    is_cheaper: bool | None  # null when the comparison is not reliable
    price_note: PriceNote | None
    safety_flags: list[SafetyFlagOut]
    evidence: Evidence


class AlternativesResponse(BaseModel):
    drug: DrugDetail
    safety_flags: list[SafetyFlagOut]
    equivalents: list[AlternativeItem]  # grade A
    related_options: list[AlternativeItem]  # grades B and C
    therapeutic_alternatives: list[AlternativeItem]  # grade D
    equivalents_note: EquivalentsNote | None
    insufficient_reason: str | None
    disclaimer: Disclaimer


class HealthData(BaseModel):
    status: HealthStatus
    database: bool
    drug_count: int
    data_version: str | None
    data_source: str | None
    data_updated_at: str | None


class RxExtractedFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    strength: str | None = None
    form: str | None = None
    instructions: str | None = None


class RxExtractItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: str
    extracted: RxExtractedFields
    confidence: float = Field(ge=0.0, le=1.0)
    status: RxMatchStatus
    candidates: list[DrugSummary]


class RxExtractResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[RxExtractItem]
    lab_tests: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChatState(BaseModel):
    """Held by the client. The server stores nothing (see docs/DECISIONS.md, ADR-3)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    symptom_id: str | None = None
    answers: dict[str, str] = {}


class HealthProfile(BaseModel):
    """Optional self-reported facts; never an authorization or a clinical decision."""

    model_config = ConfigDict(extra="forbid")

    adult_confirmed: Literal["yes", "no", "unknown"] = "unknown"
    allergies: Literal["yes", "no", "unknown"] = "unknown"
    chronic_conditions: Literal["yes", "no", "unknown"] = "unknown"
    regular_medicines: Literal["yes", "no", "unknown"] = "unknown"


class AccountMedicationContext(BaseModel):
    """Minimal client-supplied account record used for bounded chat context.

    The API does not persist this data or use it as authorization. It is kept
    deliberately smaller than the Supabase row and never reaches the LLM.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    drug_name: str = Field(min_length=1, max_length=200)
    active_ingredient: str | None = Field(default=None, max_length=300)
    product_id: Annotated[int, Field(strict=True, ge=MIN_DRUG_ID, le=MAX_DRUG_ID)] | None = None
    is_active: bool = True
    schedule_times: list[str] = Field(default_factory=list, max_length=16)


class AccountReminderContext(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    drug_name: str = Field(min_length=1, max_length=200)
    schedule_times: list[str] = Field(default_factory=list, max_length=16)
    start_date: str | None = Field(default=None, max_length=20)
    end_date: str | None = Field(default=None, max_length=20)


class AccountContext(BaseModel):
    """Ephemeral account summary sent by an authenticated frontend session."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    authenticated: bool = False
    user_name: str | None = Field(default=None, max_length=160)
    age: int | None = Field(default=None, ge=0, le=130)
    chronic_conditions: list[str] = Field(default_factory=list, max_length=20)
    allergies: list[str] = Field(default_factory=list, max_length=20)
    medications: list[AccountMedicationContext] = Field(default_factory=list, max_length=50)
    reminders: list[AccountReminderContext] = Field(default_factory=list, max_length=50)


class SuggestedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["add_medication", "create_reminder"]
    drug_id: Annotated[int, Field(strict=True, ge=MIN_DRUG_ID, le=MAX_DRUG_ID)]
    drug_name: str
    active_ingredients: list[str] = Field(default_factory=list)


class ChatHistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=600)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=500)
    state: ChatState | None = None
    # Follow-up identity context is not permission to reuse screening answers.
    recommended_drug_ids: list[Annotated[int, Field(strict=True, ge=MIN_DRUG_ID, le=MAX_DRUG_ID)]] = Field(
        default_factory=list, max_length=20,
    )
    # Identity context for the most recently named drug in this client session.
    # It is only an ID hint; the server re-reads every row and never trusts it
    # as permission to recommend a product or reuse triage answers.
    last_mentioned_drug_ids: list[Annotated[int, Field(strict=True, ge=MIN_DRUG_ID, le=MAX_DRUG_ID)]] = Field(
        default_factory=list, max_length=20,
    )
    history: list[ChatHistoryTurn] = Field(default_factory=list, max_length=12)
    health_profile: HealthProfile | None = None
    account_context: AccountContext | None = None


class QuestionOption(BaseModel):
    value: str
    label_ar: str


class NextQuestion(BaseModel):
    id: str
    text_ar: str
    options: list[QuestionOption]


class SourceRef(BaseModel):
    name: str
    reviewed_by: str
    reviewed_at: str


class ChatResponse(BaseModel):
    intent: str
    answer: str | None
    drug_ids: list[int] = []
    refused: bool = False
    refusal_reason: str | None = None
    next_question: NextQuestion | None = None
    question_group: list[NextQuestion] = Field(default_factory=list)
    state: ChatState | None = None
    sources: list[SourceRef] = []
    suggested_actions: list[SuggestedAction] = Field(default_factory=list)
    disclaimer: Disclaimer = Disclaimer()
