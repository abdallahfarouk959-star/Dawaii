-- Dawai Web + Mobile Shared Supabase Schema (Additive Migration)
-- Aligns mobile app directly with the existing web patient tables for real-time sync:
--   1. public.patient_profiles    (PK: id = auth.users.id)
--   2. public.patient_medications (user_id -> auth.users.id)
--   3. public.medication_logs     (UNIQUE(medication_id, scheduled_date, scheduled_time))

-- 1. Patient Profiles (additive mobile preferences)
alter table public.patient_profiles
  add column if not exists reminder_lead_minutes integer not null default 10,
  add column if not exists google_calendar_enabled boolean not null default false,
  add column if not exists google_calendar_id text not null default 'primary';

-- 2. Patient Medications (additive mobile display & notification metadata)
alter table public.patient_medications
  add column if not exists drug_name_en text,
  add column if not exists strength_display text,
  add column if not exists dosage_form text,
  add column if not exists image_url text,
  add column if not exists times_per_day integer not null default 1,
  add column if not exists meal_relation text not null default 'ANY',
  add column if not exists is_chronic boolean not null default false,
  add column if not exists local_notification_ids text[] not null default '{}'::text[];

-- 3. Medication Logs (additive snoozed status + acted_at timestamp)
alter table public.medication_logs
  add column if not exists acted_at timestamptz not null default now();

alter table public.medication_logs
  drop constraint if exists medication_logs_status_check;

alter table public.medication_logs
  add constraint medication_logs_status_check
  check (status in ('taken', 'skipped', 'pending', 'snoozed'));
