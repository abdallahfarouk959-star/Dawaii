// Mirrors backend/app/schemas.py. Services return the unwrapped payloads below.
export type ReleaseType = "IMMEDIATE" | "EXTENDED" | "UNSPECIFIED";
export type MatchGrade = "A" | "B" | "C" | "D";
export type EquivalentsNote = "INSUFFICIENT_DATA" | "NONE_FOUND";
export type PriceNote = "STALE_PRICE" | "PRICE_MISSING" | "BASIS_MISMATCH";
export type CompareBasis = "PER_UNIT" | "PER_ML" | "PER_G";
export type SafetyFlagType = "NTI" | "DO_NOT_CRUSH" | "CONTROLLED" | "PREGNANCY_RISK";
export type SafetySeverity = "INFO" | "CAUTION";
export type InteractionSeverity = "CONTRAINDICATED" | "MAJOR";
export type VerificationStatus = "PRELIMINARY" | "PHARMACIST_REVIEWED";
export type HealthStatus = "ok" | "degraded";
export type MatchedOn = "name_en" | "name_ar" | "active_ingredient" | "barcode";
export type RxMatchStatus = "MATCHED" | "AMBIGUOUS" | "NOT_FOUND";

export interface SearchQueryParams {
  q: string;
  limit?: number;
  page?: number;
  dosage_form?: string;
  max_price?: number;
  exclude_ingredient?: string;
  in_core_only?: boolean;
  hide_unavailable?: boolean;
}

export interface SearchFilters {
  dosage_form?: string;
  max_price?: number;
  exclude_ingredient?: string;
  in_core_only?: boolean;
  hide_unavailable?: boolean;
}

export interface Envelope<T> {
  success: true;
  data: T;
}

export interface ErrorDetail {
  field: string | null;
  message: string;
}

export interface ErrorBody {
  code: string;
  message: string;
  details: ErrorDetail[];
}

export interface ErrorEnvelope {
  success: false;
  error: ErrorBody;
}

export interface Disclaimer {
  message_ar: string;
  message_en: string;
}

export interface DrugSummary {
  id: number;
  name_en: string;
  name_ar: string | null;
  active_ingredients: string[];
  strength_display: string | null;
  dosage_form: string | null;
  release_type: ReleaseType;
  price_egp: number | null;
  price_updated_at: string | null;
  price_stale: boolean;
  manufacturer: string | null;
  in_core: boolean;
  image_url: string | null;
}

export interface SafetyFlagOut {
  type: SafetyFlagType;
  severity: SafetySeverity;
  message_ar: string;
  message_en: string;
  source: string;
  verification_status: VerificationStatus;
}

export interface DrugDetail extends DrugSummary {
  category: string | null;
  category_name_ar: string | null;
  pharmacology_en: string | null;
  usage_ar: string | null;
  unavailable: boolean;
  barcode?: string | null;
  old_price_egp?: number | null;
  pack_size?: number | null;
  unit_price_egp?: number | null;
  volume?: string | null;
  usage_source?: string | null;
  pharmacology_source?: string | null;
  pack_size_display?: string | null;
  price_status_ar?: string | null;
  therapeutic_uses?: string[];
  dispensing_status?: string | null;
  overview_ar?: string | null;
  ingredients_ar?: string | null;
  dosage_ar?: string | null;
  side_effects_ar?: string | null;
  contraindications_ar?: string | null;
  warnings_ar?: string | null;
}

export interface InteractionItem {
  drug_a_id: number;
  drug_a_name: string;
  drug_b_id: number;
  drug_b_name: string;
  ingredient_a: string;
  ingredient_b: string;
  severity: InteractionSeverity;
  message_ar: string;
  message_en: string;
  source: string;
  verification_status: VerificationStatus;
}

export interface InteractionCheckResponse {
  drug_ids: number[];
  checked_drugs: DrugSummary[];
  total_interactions: number;
  has_contraindicated: boolean;
  interactions: InteractionItem[];
  disclaimer: Disclaimer;
}

export interface DrugCategory {
  slug: string;
  name_ar: string;
  name_en: string;
  description_ar: string;
  icon_key: string;
  core_count: number;
  total_count: number;
}

export interface CategoryDrugPage {
  slug: string;
  page: number;
  limit: number;
  core_only: boolean;
  total: number;
  total_pages: number;
  items: DrugSummary[];
}

export interface Pharmacy {
  id: string;
  name: string;
  name_en: string | null;
  lat: number;
  lon: number;
  distance_m: number;
  address: string | null;
  phone: string | null;
  opening_hours: string | null;
  is_24_7: boolean;
  navigation_url: string;
  district: string | null;
  has_delivery: boolean | null;
}

export interface PharmacyDistrict {
  district: string;
  lat: number;
  lon: number;
}

export interface NearbyPharmacyFilters {
  only_24_hours?: boolean;
  only_delivery?: boolean;
}

export interface NearbyPharmaciesResponse {
  lat: number;
  lon: number;
  radius: number;
  total: number;
  items: Pharmacy[];
  districts: PharmacyDistrict[];
  warnings: string[];
}

export interface PharmacyArea {
  id: string;
  display_name: string;
  lat: number;
  lon: number;
}

export interface SearchItem extends DrugSummary {
  match_score: number;
  matched_on: MatchedOn;
  barcode?: string | null;
}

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
  verification_status: VerificationStatus;
  bioequivalence: string;
  matched_fields: Record<string, boolean>;
}

export interface AlternativeItem extends DrugSummary {
  match_grade: MatchGrade;
  compare_basis: CompareBasis | null;
  compare_price_egp: number | null;
  price_difference_egp: number | null;
  price_difference_pct: number | null;
  is_cheaper: boolean | null;
  price_note: PriceNote | null;
  safety_flags: SafetyFlagOut[];
  evidence: Evidence;
}

export interface AlternativesResponse {
  drug: DrugDetail;
  safety_flags: SafetyFlagOut[];
  equivalents: AlternativeItem[];
  related_options: AlternativeItem[];
  therapeutic_alternatives: AlternativeItem[];
  equivalents_note: EquivalentsNote | null;
  insufficient_reason: string | null;
  disclaimer: Disclaimer;
}

export interface HealthData {
  status: HealthStatus;
  database: boolean;
  drug_count: number;
  data_version: string | null;
  data_source: string | null;
  data_updated_at: string | null;
}

export interface ChatState {
  symptom_id: string | null;
  answers: Record<string, string>;
}

export interface HealthProfile {
  adult_confirmed: "yes" | "no" | "unknown";
  allergies: "yes" | "no" | "unknown";
  chronic_conditions: "yes" | "no" | "unknown";
  regular_medicines: "yes" | "no" | "unknown";
}

export interface AccountMedicationContext {
  drug_name: string;
  active_ingredient: string | null;
  product_id: number | null;
  is_active: boolean;
  schedule_times: string[];
}

export interface AccountReminderContext {
  drug_name: string;
  schedule_times: string[];
  start_date: string | null;
  end_date: string | null;
}

export interface AccountContext {
  authenticated: boolean;
  user_name: string | null;
  age: number | null;
  chronic_conditions: string[];
  allergies: string[];
  medications: AccountMedicationContext[];
  reminders: AccountReminderContext[];
}

export interface ChatHistoryTurn {
  role: "user" | "assistant";
  text: string;
}

export interface ChatRequest {
  message: string;
  state: ChatState | null;
  recommended_drug_ids?: number[];
  last_mentioned_drug_ids?: number[];
  history?: ChatHistoryTurn[];
  health_profile?: HealthProfile | null;
  account_context?: AccountContext | null;
}

export interface QuestionOption {
  value: string;
  label_ar: string;
}

export interface NextQuestion {
  id: string;
  text_ar: string;
  options: QuestionOption[];
}

export interface SourceRef {
  name: string;
  reviewed_by: string;
  reviewed_at: string;
}

export interface ChatResponse {
  intent: string;
  answer: string | null;
  drug_ids: number[];
  refused: boolean;
  refusal_reason: string | null;
  next_question: NextQuestion | null;
  question_group?: NextQuestion[];
  state: ChatState | null;
  sources: SourceRef[];
  suggested_actions?: SuggestedAction[];
  disclaimer: Disclaimer;
}

export interface SuggestedAction {
  type: "add_medication" | "create_reminder";
  drug_id: number;
  drug_name: string;
  active_ingredients: string[];
}

export interface RxExtractedFields {
  name: string;
  strength: string | null;
  form: string | null;
  instructions: string | null;
}

export interface RxExtractItem {
  raw_text: string;
  extracted: RxExtractedFields;
  confidence: number;
  status: RxMatchStatus;
  candidates: DrugSummary[];
}

export interface RxExtractResponse {
  items: RxExtractItem[];
  lab_tests: string[];
  warnings: string[];
}

// Local prescription demo shape; kept for legacy UI compatibility.
export interface ExtractedLine {
  raw_text: string;
  confidence: number;
  ambiguous: boolean;
  matched_product_id: number | null;
  matched_name_ar: string | null;
  matched_name_en: string | null;
  candidates: SearchItem[];
  suggested_action: "navigate" | "search" | "none";
}

export interface ScanResultData {
  lines: ExtractedLine[];
  image_hash: string;
}
