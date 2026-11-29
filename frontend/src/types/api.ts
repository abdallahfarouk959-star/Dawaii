// ─────────────────────────────────────────────────────────────
// C03 – Drug Product (snake_case, explicit nulls, decimal strings)
// ─────────────────────────────────────────────────────────────

export type NtiStatus = "yes" | "no" | "unknown";
export type DoNotCrushStatus = "yes" | "no" | "unknown";
export type DosageForm =
  | "tablet"
  | "capsule"
  | "syrup"
  | "injection"
  | "cream"
  | "drops"
  | "suppository"
  | "inhaler"
  | "patch"
  | "other";
export type Route =
  | "oral"
  | "iv"
  | "im"
  | "sc"
  | "topical"
  | "inhalation"
  | "rectal"
  | "ophthalmic"
  | "otic"
  | "nasal"
  | "other";
export type Release = "immediate" | "extended" | "delayed" | "other";

export interface Ingredient {
  inn: string;
  strength: string; // decimal string, e.g. "500.00"
  unit: string;
}

export interface DrugProduct {
  product_id: string;
  name_ar: string;
  name_en: string | null;
  manufacturer: string | null;
  ingredients: Ingredient[];
  dosage_form: DosageForm | null;
  route: Route | null;
  release: Release | null;
  pack_text: string | null;
  price_egp: string | null; // decimal string
  nti_status: NtiStatus;
  do_not_crush_status: DoNotCrushStatus;
  review_required: boolean;
  image_url?: string | null;
}

// ─────────────────────────────────────────────────────────────
// C04 – Search results
// ─────────────────────────────────────────────────────────────

export type MatchMethod =
  | "exact_ingredient"
  | "fuzzy_name"
  | "barcode"
  | "phonetic"
  | "partial_ingredient"
  | "classification";

export interface SearchHit {
  product: DrugProduct;
  score: number; // 0–1
  match_method: MatchMethod;
}

export interface SearchResultData {
  query: string;
  hits: SearchHit[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

// ─────────────────────────────────────────────────────────────
// C05 – Alternatives / Substitutions
// ─────────────────────────────────────────────────────────────

export type Assessment =
  | "candidates_available"
  | "review_required"
  | "no_candidates";

export type ReasonCode =
  | "nti_block"
  | "crush_mismatch"
  | "release_mismatch"
  | "form_mismatch"
  | "strength_mismatch"
  | "no_data"
  | "single_source";

export interface AlternativeCandidate {
  product: DrugProduct;
  score: number;
  match_method: MatchMethod;
}

export interface AlternativesData {
  reference_product_id: string;
  assessment: Assessment;
  reason_codes: ReasonCode[];
  candidates: AlternativeCandidate[];
}

// ─────────────────────────────────────────────────────────────
// C06 – Prescription scan
// ─────────────────────────────────────────────────────────────

export type Action = "navigate" | "search" | "none";

export interface ExtractedLine {
  raw_text: string;
  confidence: number; // 0–1
  ambiguous: boolean;
  matched_product_id: string | null;
  matched_name_ar: string | null;
  matched_name_en: string | null;
  candidates: SearchHit[];
  suggested_action: Action;
}

export interface ScanResultData {
  lines: ExtractedLine[];
  image_hash: string;
}

// ─────────────────────────────────────────────────────────────
// C07 – Evidence metadata
// ─────────────────────────────────────────────────────────────

export interface Evidence {
  label: string;
  source_id: string;
  source_record_id: string | null;
  source_version: string | null;
  source_updated_at: string | null; // ISO 8601
  retrieved_at: string; // ISO 8601
  license: string | null;
  url: string | null;
}

// ─────────────────────────────────────────────────────────────
// C08 – API envelope: success & error
// ─────────────────────────────────────────────────────────────

export interface ApiSuccess<T> {
  request_id: string;
  api_version: string;
  snapshot_id: string;
  data: T;
  evidence: Evidence[];
}

export interface ApiFieldError {
  code: string;
  message: string;
  field: string | null;
  retryable: boolean;
}

export interface ApiError {
  request_id: string;
  api_version: string;
  errors: ApiFieldError[];
}

// ─────────────────────────────────────────────────────────────
// C09 – Chat (FRONTEND_GUIDE.md Section 6)
// ─────────────────────────────────────────────────────────────

export type ChatIntent =
  | "DRUG_INFO"
  | "ALTERNATIVES"
  | "SEARCH"
  | "EMERGENCY"
  | "CRISIS"
  | "REFUSE"
  | "SYMPTOM_GUIDE";

export type ChatRefusalReason =
  | "EMERGENCY"
  | "RED_FLAG"
  | "CRISIS"
  | "DOSE"
  | "SPECIAL_POPULATION"
  | "INTERACTION"
  | "STOP_OR_CHANGE"
  | "DIAGNOSIS"
  | "SYMPTOM_UNAVAILABLE"
  | "HANDOFF"
  | "CONDITION"
  | "CRUSH"
  | (string & {});

export interface ChatQuestionOption {
  value: string;
  label_ar: string;
}

export interface ChatNextQuestion {
  id: string;
  text_ar: string;
  options: ChatQuestionOption[];
}

export interface ChatState {
  symptom_id: string;
  answers: Record<string, string>;
}

export interface ChatDisclaimer {
  message_ar: string;
  message_en?: string;
}

export interface ChatRequest {
  message: string;
  state: ChatState | null;
}

export interface ChatResponse {
  intent: ChatIntent;
  answer: string | null;
  drug_ids: Array<string | number>;
  refused: boolean;
  refusal_reason: ChatRefusalReason | null;
  next_question: ChatNextQuestion | null;
  state: ChatState | null;
  disclaimer: ChatDisclaimer | null;
}
