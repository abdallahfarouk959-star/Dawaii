"""Pydantic contract. frontend/src/types/api.ts must mirror these field for field."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")

DISCLAIMER_AR = (
    "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، "
    "وتأكد من السعر في الصيدلية."
)
DISCLAIMER_EN = (
    "This information is for guidance only. Consult your pharmacist or doctor before "
    "changing any medicine, and confirm the price at the pharmacy."
)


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
    release_type: str  # IMMEDIATE | EXTENDED | UNSPECIFIED
    price_egp: float | None  # null = not available, never 0
    price_updated_at: str | None
    price_stale: bool
    manufacturer: str | None
    in_core: bool


class SafetyFlagOut(BaseModel):
    type: str  # NTI | DO_NOT_CRUSH
    severity: str  # INFO | CAUTION
    message_ar: str
    message_en: str
    source: str
    verification_status: str


class DrugDetail(DrugSummary):
    category: str | None
    usage_ar: str | None
    unavailable: bool


class SearchItem(DrugSummary):
    match_score: float
    matched_on: str


class SearchResponse(BaseModel):
    query: str
    normalized_query: str
    did_you_mean: str | None
    total: int
    items: list[SearchItem]


class Evidence(BaseModel):
    data_source: str
    data_updated_at: str | None
    verification_status: str  # PRELIMINARY | PHARMACIST_REVIEWED
    bioequivalence: str  # NOT_VERIFIED unless the data says otherwise
    matched_fields: dict[str, bool]


class AlternativeItem(DrugSummary):
    match_grade: str  # A | B | C | D
    compare_basis: str | None  # PER_UNIT | PER_ML | PER_G
    compare_price_egp: float | None
    price_difference_egp: float | None  # per compare_basis; negative = cheaper
    price_difference_pct: float | None
    is_cheaper: bool | None  # null when the comparison is not reliable
    price_note: str | None  # STALE_PRICE | PRICE_MISSING | BASIS_MISMATCH | null
    safety_flags: list[SafetyFlagOut]
    evidence: Evidence


class AlternativesResponse(BaseModel):
    drug: DrugDetail
    safety_flags: list[SafetyFlagOut]
    equivalents: list[AlternativeItem]  # grade A
    related_options: list[AlternativeItem]  # grades B and C
    therapeutic_alternatives: list[AlternativeItem]  # grade D
    equivalents_note: str | None  # INSUFFICIENT_DATA | NONE_FOUND | null
    insufficient_reason: str | None
    disclaimer: Disclaimer


class HealthData(BaseModel):
    status: str
    database: bool
    drug_count: int
    data_version: str | None
    data_source: str | None
    data_updated_at: str | None


class ChatState(BaseModel):
    """Held by the client. The server stores nothing (see docs/DECISIONS.md, ADR-3)."""

    symptom_id: str | None = None
    answers: dict[str, str] = {}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    state: ChatState | None = None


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
    state: ChatState | None = None
    sources: list[SourceRef] = []
    disclaimer: Disclaimer = Disclaimer()
