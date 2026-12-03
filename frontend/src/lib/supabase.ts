import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export interface PatientProfileRow extends Record<string, unknown> {
  id: string;
  full_name: string;
  age: number | null;
  gender: string | null;
  is_pregnant_or_lactating: boolean;
  chronic_conditions: string[];
  allergies: string[];
}

export interface PatientMedicationRow extends Record<string, unknown> {
  id: string;
  user_id: string;
  product_id: number | string | null;
  drug_name: string;
  active_ingredient: string | null;
  dosage: string | null;
  schedule_times: string[];
  start_date: string;
  end_date: string | null;
  notes: string | null;
  is_active: boolean;
  calendar_synced: boolean;
  google_event_ids: string[];
}

export interface MedicationLogRow extends Record<string, unknown> {
  id: string;
  user_id: string;
  medication_id: string;
  scheduled_date: string;
  scheduled_time: string;
  status: "taken" | "skipped" | "pending";
}

type Table<Row, Insert = Partial<Row>, Update = Partial<Row>> = {
  Row: Row;
  Insert: Insert;
  Update: Update;
  Relationships: [];
};

export interface Database {
  public: {
    Tables: {
      patient_profiles: Table<PatientProfileRow, PatientProfileRow, Partial<PatientProfileRow>>;
      patient_medications: Table<PatientMedicationRow, Omit<PatientMedicationRow, "id"> & { id?: string }, Partial<PatientMedicationRow>>;
      medication_logs: Table<MedicationLogRow, Omit<MedicationLogRow, "id"> & { id?: string }, Partial<MedicationLogRow>>;
    };
    Views: Record<string, never>;
    Functions: Record<string, never>;
    Enums: Record<string, never>;
    CompositeTypes: Record<string, never>;
  };
}

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL?.trim();
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY?.trim();

export let supabaseConfigurationError: string | null = !supabaseUrl || !supabaseAnonKey
  ? "لإعداد حساب المريض، أضف VITE_SUPABASE_URL وVITE_SUPABASE_ANON_KEY إلى إعدادات الواجهة ثم أعد تشغيل التطبيق."
  : null;

let client: SupabaseClient<Database> | null = null;

if (supabaseUrl && supabaseAnonKey) {
  try {
    client = createClient<Database>(supabaseUrl, supabaseAnonKey, {
      auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
    });
  } catch {
    client = null;
    supabaseConfigurationError = "تعذر تهيئة Supabase. تحقق من صحة VITE_SUPABASE_URL وVITE_SUPABASE_ANON_KEY.";
  }
}

export const supabase = client;
