import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import AsyncStorage from "@react-native-async-storage/async-storage";
import type {
  DoseLog,
  DoseStatus,
  MealRelation,
  UserMedicalProfile,
  UserMedication,
} from "../api/types";
import {
  createMedicationCalendarEvents,
  deleteMedicationCalendarEvents,
} from "../services/googleCalendar";
import {
  cancelLocalMedicationReminders,
  scheduleLocalMedicationReminders,
} from "../services/notifications";
import { supabase } from "../services/supabase";
import { formatCairoDate } from "../utils/drugDisplay";
import { useAuth } from "./AuthContext";

const LOCAL_MEDS_KEY = "dawai_local_medications_v1";
const LOCAL_LOGS_KEY = "dawai_local_dose_logs_v1";
const LOCAL_PROFILE_KEY = "dawai_local_profile_v1";

export interface NewMedicationInput {
  drug_id: number | null;
  drug_name_ar: string | null;
  drug_name_en: string;
  active_ingredients: string[];
  strength_display: string | null;
  dosage_form: string | null;
  image_url: string | null;
  dose_instruction: string | null;
  times_per_day: number;
  dose_times: string[];
  meal_relation: MealRelation;
  start_date: string;
  end_date: string | null;
  is_chronic: boolean;
  sync_google_calendar: boolean;
}

interface MedicationsContextValue {
  medications: UserMedication[];
  doseLogs: DoseLog[];
  profile: UserMedicalProfile;
  isLoading: boolean;
  addMedication: (input: NewMedicationInput) => Promise<{ calendarWarning?: string }>;
  removeMedication: (id: string) => Promise<void>;
  logDose: (medicationId: string, scheduledFor: string, status: DoseStatus) => Promise<void>;
  updateProfile: (patch: Partial<UserMedicalProfile>) => Promise<void>;
  refresh: () => Promise<void>;
}

const DEFAULT_PROFILE: UserMedicalProfile = {
  full_name: null,
  allergies: [],
  chronic_conditions: [],
  reminder_lead_minutes: 10,
  google_calendar_enabled: false,
};

const MedicationsContext = createContext<MedicationsContextValue>({
  medications: [],
  doseLogs: [],
  profile: DEFAULT_PROFILE,
  isLoading: false,
  addMedication: async () => ({}),
  removeMedication: async () => {},
  logDose: async () => {},
  updateProfile: async () => {},
  refresh: async () => {},
});

function randomId(): string {
  return `med_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

// --- Mappers between shared Supabase web/mobile schema and mobile app models ---

interface PatientMedicationRow {
  id: string;
  user_id: string;
  product_id: number | null;
  drug_name: string;
  drug_name_en: string | null;
  active_ingredient: string | null;
  dosage: string | null;
  schedule_times: string[] | null;
  calendar_synced: boolean | null;
  google_event_ids: string[] | null;
  start_date: string | null;
  end_date: string | null;
  is_active: boolean | null;
  strength_display: string | null;
  dosage_form: string | null;
  image_url: string | null;
  times_per_day: number | null;
  meal_relation: string | null;
  is_chronic: boolean | null;
  local_notification_ids: string[] | null;
}

interface MedicationLogRow {
  id: string;
  medication_id: string;
  scheduled_date: string;
  scheduled_time: string;
  status: string;
  acted_at: string | null;
}

function mapRowToMedication(row: PatientMedicationRow): UserMedication {
  const times =
    Array.isArray(row.schedule_times) && row.schedule_times.length > 0
      ? row.schedule_times
      : ["09:00"];
  const meal = (
    ["BEFORE_MEAL", "AFTER_MEAL", "WITH_MEAL", "ANY"].includes(row.meal_relation ?? "")
      ? row.meal_relation
      : "ANY"
  ) as MealRelation;

  return {
    id: row.id,
    user_id: row.user_id,
    drug_id: row.product_id ?? null,
    drug_name_ar: row.drug_name,
    drug_name_en: row.drug_name_en || row.drug_name,
    active_ingredients: row.active_ingredient
      ? row.active_ingredient
          .split(/[+,]/)
          .map((s) => s.trim())
          .filter(Boolean)
      : [],
    strength_display: row.strength_display ?? null,
    dosage_form: row.dosage_form ?? null,
    image_url: row.image_url ?? null,
    dose_instruction: row.dosage ?? null,
    times_per_day: row.times_per_day ?? times.length,
    dose_times: times,
    meal_relation: meal,
    start_date: row.start_date ?? formatCairoDate(),
    end_date: row.end_date ?? null,
    is_chronic: Boolean(row.is_chronic),
    sync_google_calendar: Boolean(row.calendar_synced),
    google_calendar_event_ids: Array.isArray(row.google_event_ids) ? row.google_event_ids : [],
    local_notification_ids: Array.isArray(row.local_notification_ids)
      ? row.local_notification_ids
      : [],
    is_active: row.is_active !== false,
  };
}

function mapRowToDoseLog(row: MedicationLogRow): DoseLog {
  const status = (
    ["taken", "skipped", "snoozed"].includes(row.status) ? row.status : "taken"
  ) as DoseStatus;
  return {
    id: row.id,
    medication_id: row.medication_id,
    scheduled_for: `${row.scheduled_date}T${row.scheduled_time}:00`,
    status,
    acted_at: row.acted_at ?? new Date().toISOString(),
  };
}

export function MedicationsProvider({ children }: { children: React.ReactNode }) {
  const { user, googleProviderToken } = useAuth();
  const [medications, setMedications] = useState<UserMedication[]>([]);
  const [doseLogs, setDoseLogs] = useState<DoseLog[]>([]);
  const [profile, setProfile] = useState<UserMedicalProfile>(DEFAULT_PROFILE);
  const [isLoading, setIsLoading] = useState(true);

  const loadAll = useCallback(async () => {
    setIsLoading(true);
    try {
      if (supabase && user) {
        const [{ data: medsData }, { data: logsData }, { data: profData }] = await Promise.all([
          supabase
            .from("patient_medications")
            .select("*")
            .eq("user_id", user.id)
            .eq("is_active", true)
            .order("start_date", { ascending: false }),
          supabase
            .from("medication_logs")
            .select("*")
            .eq("user_id", user.id)
            .order("scheduled_date", { ascending: false })
            .limit(150),
          supabase
            .from("patient_profiles")
            .select("*")
            .eq("id", user.id)
            .maybeSingle(),
        ]);

        if (medsData) {
          setMedications((medsData as PatientMedicationRow[]).map(mapRowToMedication));
        }
        if (logsData) {
          setDoseLogs((logsData as MedicationLogRow[]).map(mapRowToDoseLog));
        }
        if (profData) {
          setProfile({
            full_name: profData.full_name ?? null,
            allergies: profData.allergies ?? [],
            chronic_conditions: profData.chronic_conditions ?? [],
            reminder_lead_minutes: profData.reminder_lead_minutes ?? 10,
            google_calendar_enabled: Boolean(profData.google_calendar_enabled),
          });
        }
      } else {
        const [mRaw, lRaw, pRaw] = await Promise.all([
          AsyncStorage.getItem(LOCAL_MEDS_KEY),
          AsyncStorage.getItem(LOCAL_LOGS_KEY),
          AsyncStorage.getItem(LOCAL_PROFILE_KEY),
        ]);
        setMedications(mRaw ? (JSON.parse(mRaw) as UserMedication[]) : []);
        setDoseLogs(lRaw ? (JSON.parse(lRaw) as DoseLog[]) : []);
        setProfile(pRaw ? { ...DEFAULT_PROFILE, ...JSON.parse(pRaw) } : DEFAULT_PROFILE);
      }
    } catch {
      // Keep current state on transient errors
    } finally {
      setIsLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  // Real-time sync with Dawai Web across patient_medications & medication_logs
  useEffect(() => {
    if (!supabase || !user) return;
    const channel = supabase
      .channel(`dawai_patient_${user.id}`)
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "patient_medications", filter: `user_id=eq.${user.id}` },
        () => {
          loadAll();
        }
      )
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "medication_logs", filter: `user_id=eq.${user.id}` },
        () => {
          loadAll();
        }
      )
      .on(
        "postgres_changes",
        { event: "*", schema: "public", table: "patient_profiles", filter: `id=eq.${user.id}` },
        () => {
          loadAll();
        }
      )
      .subscribe();

    return () => {
      supabase?.removeChannel(channel);
    };
  }, [user, loadAll]);

  const addMedication = useCallback(
    async (input: NewMedicationInput): Promise<{ calendarWarning?: string }> => {
      const localIds = await scheduleLocalMedicationReminders(input);
      let calendarEventIds: string[] = [];
      let calendarWarning: string | undefined;

      if (input.sync_google_calendar) {
        if (googleProviderToken) {
          const calRes = await createMedicationCalendarEvents(
            googleProviderToken,
            input,
            profile.reminder_lead_minutes
          );
          calendarEventIds = calRes.eventIds;
          calendarWarning = calRes.error;
        } else {
          calendarWarning =
            "تم حفظ الدواء وتفعيل التنبيه المحلي. للمزامنة مع تقويم جوجل سجّل الدخول بحساب جوجل من شاشة حسابي.";
        }
      }

      const record: UserMedication = {
        id: randomId(),
        user_id: user?.id,
        ...input,
        google_calendar_event_ids: calendarEventIds,
        local_notification_ids: localIds,
        is_active: true,
      };

      if (supabase && user) {
        const { data, error } = await supabase
          .from("patient_medications")
          .insert({
            user_id: user.id,
            product_id: record.drug_id,
            drug_name: record.drug_name_ar || record.drug_name_en,
            drug_name_en: record.drug_name_en,
            active_ingredient:
              record.active_ingredients.length > 0
                ? record.active_ingredients.join(" + ")
                : null,
            dosage: record.dose_instruction,
            schedule_times: record.dose_times,
            calendar_synced: record.sync_google_calendar && calendarEventIds.length > 0,
            google_event_ids: record.google_calendar_event_ids,
            start_date: record.start_date,
            end_date: record.end_date,
            is_active: true,
            strength_display: record.strength_display,
            dosage_form: record.dosage_form,
            image_url: record.image_url,
            times_per_day: record.times_per_day,
            meal_relation: record.meal_relation,
            is_chronic: record.is_chronic,
            local_notification_ids: record.local_notification_ids,
          })
          .select("*")
          .single();

        if (!error && data) {
          setMedications((prev) => [mapRowToMedication(data as PatientMedicationRow), ...prev]);
          return { calendarWarning };
        }
      }

      const next = [record, ...medications];
      setMedications(next);
      await AsyncStorage.setItem(LOCAL_MEDS_KEY, JSON.stringify(next));
      return { calendarWarning };
    },
    [googleProviderToken, medications, profile.reminder_lead_minutes, user]
  );

  const removeMedication = useCallback(
    async (id: string) => {
      const target = medications.find((m) => m.id === id);
      if (target) {
        await cancelLocalMedicationReminders(target.local_notification_ids ?? []);
        await deleteMedicationCalendarEvents(
          googleProviderToken,
          target.google_calendar_event_ids ?? []
        );
      }

      if (supabase && user) {
        await supabase
          .from("patient_medications")
          .update({ is_active: false })
          .eq("id", id)
          .eq("user_id", user.id);
      }

      const next = medications.filter((m) => m.id !== id);
      setMedications(next);
      if (!supabase || !user) {
        await AsyncStorage.setItem(LOCAL_MEDS_KEY, JSON.stringify(next));
      }
    },
    [googleProviderToken, medications, user]
  );

  const logDose = useCallback(
    async (medicationId: string, scheduledFor: string, status: DoseStatus) => {
      const [scheduledDate, timePart] = scheduledFor.split("T");
      const scheduledTime = (timePart ?? "09:00").slice(0, 5);
      const actedAt = new Date().toISOString();

      const entry: DoseLog = {
        id: randomId(),
        medication_id: medicationId,
        scheduled_for: `${scheduledDate}T${scheduledTime}:00`,
        status,
        acted_at: actedAt,
      };

      if (supabase && user) {
        const { data } = await supabase
          .from("medication_logs")
          .upsert(
            {
              user_id: user.id,
              medication_id: medicationId,
              scheduled_date: scheduledDate,
              scheduled_time: scheduledTime,
              status,
              acted_at: actedAt,
            },
            { onConflict: "medication_id,scheduled_date,scheduled_time" }
          )
          .select("*")
          .single();

        if (data) {
          const mapped = mapRowToDoseLog(data as MedicationLogRow);
          setDoseLogs((prev) => [
            mapped,
            ...prev.filter(
              (l) =>
                !(
                  l.medication_id === mapped.medication_id &&
                  l.scheduled_for === mapped.scheduled_for
                )
            ),
          ]);
          return;
        }
      }

      const next = [entry, ...doseLogs];
      setDoseLogs(next);
      await AsyncStorage.setItem(LOCAL_LOGS_KEY, JSON.stringify(next));
    },
    [doseLogs, user]
  );

  const updateProfile = useCallback(
    async (patch: Partial<UserMedicalProfile>) => {
      const merged: UserMedicalProfile = { ...profile, ...patch };
      setProfile(merged);
      if (supabase && user) {
        await supabase.from("patient_profiles").upsert({
          id: user.id,
          full_name: merged.full_name ?? "",
          allergies: merged.allergies,
          chronic_conditions: merged.chronic_conditions,
          reminder_lead_minutes: merged.reminder_lead_minutes,
          google_calendar_enabled: merged.google_calendar_enabled,
        });
      } else {
        await AsyncStorage.setItem(LOCAL_PROFILE_KEY, JSON.stringify(merged));
      }
    },
    [profile, user]
  );

  const value = useMemo<MedicationsContextValue>(
    () => ({
      medications,
      doseLogs,
      profile,
      isLoading,
      addMedication,
      removeMedication,
      logDose,
      updateProfile,
      refresh: loadAll,
    }),
    [medications, doseLogs, profile, isLoading, addMedication, removeMedication, logDose, updateProfile, loadAll]
  );

  return <MedicationsContext.Provider value={value}>{children}</MedicationsContext.Provider>;
}

export function useMedications(): MedicationsContextValue {
  return useContext(MedicationsContext);
}
