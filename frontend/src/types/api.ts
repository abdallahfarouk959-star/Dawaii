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
