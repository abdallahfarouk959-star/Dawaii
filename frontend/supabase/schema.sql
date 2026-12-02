create table if not exists public.patient_profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  full_name text not null default '',
  age integer check (age is null or age between 1 and 120),
  gender text,
  is_pregnant_or_lactating boolean not null default false,
  chronic_conditions text[] not null default '{}'::text[],
  allergies text[] not null default '{}'::text[]
);

create table if not exists public.patient_medications (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  product_id bigint,
  drug_name text not null,
  active_ingredient text,
  dosage text,
  schedule_times text[] not null default '{}'::text[],
  start_date date not null,
  end_date date,
  notes text,
  is_active boolean not null default true,
  calendar_synced boolean not null default false,
  google_event_ids text[] not null default '{}'::text[],
  constraint patient_medications_date_order check (end_date is null or end_date >= start_date)
);

create table if not exists public.medication_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  medication_id uuid not null references public.patient_medications (id) on delete cascade,
  scheduled_date date not null,
  scheduled_time text not null check (scheduled_time ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$'),
  status text not null check (status in ('taken', 'skipped', 'pending')),
  constraint medication_logs_dose_unique unique (medication_id, scheduled_date, scheduled_time)
);

alter table public.patient_profiles enable row level security;
alter table public.patient_medications enable row level security;
alter table public.medication_logs enable row level security;

drop policy if exists patient_profiles_owner_access on public.patient_profiles;
create policy patient_profiles_owner_access on public.patient_profiles
  for all to authenticated
  using (id = (select auth.uid()))
  with check (id = (select auth.uid()));

drop policy if exists patient_medications_owner_access on public.patient_medications;
create policy patient_medications_owner_access on public.patient_medications
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists medication_logs_owner_access on public.medication_logs;
create policy medication_logs_owner_access on public.medication_logs
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (
    user_id = (select auth.uid())
    and exists (
      select 1
      from public.patient_medications
      where patient_medications.id = medication_logs.medication_id
        and patient_medications.user_id = (select auth.uid())
    )
  );

grant select, insert, update, delete on public.patient_profiles to authenticated;
grant select, insert, update, delete on public.patient_medications to authenticated;
grant select, insert, update, delete on public.medication_logs to authenticated;
