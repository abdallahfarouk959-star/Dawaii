import type { AccountContext, AccountMedicationContext, ChatRequest } from "../types/api.ts";

type RecordValue = Record<string, unknown>;

function isRecord(value: unknown): value is RecordValue {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function text(value: unknown, maxLength: number): string | null {
  return typeof value === "string" ? value.trim().slice(0, maxLength) || null : null;
}

function strings(value: unknown, maxItems: number): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === "string")
      .map((item) => item.trim()).filter(Boolean).slice(0, maxItems)
    : [];
}

function integer(value: unknown, minimum: number, maximum: number): number | null {
  const number = typeof value === "string" && /^\d+$/.test(value.trim())
    ? Number(value.trim())
    : value;
  return typeof number === "number" && Number.isSafeInteger(number) && number >= minimum && number <= maximum
    ? number
    : null;
}

function drugName(row: RecordValue): string {
  // Preserve a known medication even if its display name is missing.
  return text(row.drug_name, 200) ?? text(row.drug_name_en, 200) ??
    text(row.active_ingredient, 200) ?? "دواء مسجل";
}

function medication(row: RecordValue): AccountMedicationContext {
  return {
    drug_name: drugName(row),
    active_ingredient: text(row.active_ingredient, 300),
    // Supabase bigint columns may arrive as decimal strings. Never use the row UUID.
    product_id: integer(row.product_id, 1, Number.MAX_SAFE_INTEGER),
    is_active: typeof row.is_active === "boolean" ? row.is_active : true,
    schedule_times: strings(row.schedule_times, 16),
  };
}

function rows(value: unknown): RecordValue[] {
  return Array.isArray(value) ? value.filter(isRecord).slice(0, 50) : [];
}

/** Project untrusted account rows onto the bounded backend AccountContext contract. */
export function sanitizeAccountContext(value: unknown): AccountContext | null {
  if (!isRecord(value)) return null;
  return {
    authenticated: value.authenticated === true,
    user_name: text(value.user_name, 160),
    age: integer(value.age, 0, 130),
    chronic_conditions: strings(value.chronic_conditions, 20),
    allergies: strings(value.allergies, 20),
    medications: rows(value.medications).map(medication),
    reminders: rows(value.reminders).map((row) => ({
      drug_name: drugName(row),
      schedule_times: strings(row.schedule_times, 16),
      start_date: text(row.start_date, 20),
      end_date: text(row.end_date, 20),
    })),
  };
}

/** Whitelist request keys at both chat transports; Supabase columns stay local. */
export function sanitizeChatRequest(request: ChatRequest): ChatRequest {
  return {
    message: request.message,
    state: request.state ?? null,
    recommended_drug_ids: request.recommended_drug_ids,
    last_mentioned_drug_ids: request.last_mentioned_drug_ids,
    health_profile: request.health_profile,
    account_context: sanitizeAccountContext(request.account_context),
  };
}
