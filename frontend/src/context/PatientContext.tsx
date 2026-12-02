import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Session, User } from "@supabase/supabase-js";
import {
  supabase,
  supabaseConfigurationError,
  type MedicationLogRow,
  type PatientMedicationRow,
  type PatientProfileRow,
} from "../lib/supabase.ts";

export type PatientProfile = PatientProfileRow;
export type PatientMedication = PatientMedicationRow;
export type MedicationLog = MedicationLogRow;
export type DoseStatus = MedicationLog["status"];
export type PatientProfileUpdate = Partial<Omit<PatientProfile, "id">>;
export type NewPatientMedication = Omit<PatientMedication, "id" | "user_id">;

interface PatientContextValue {
  user: User | null;
  session: Session | null;
  googleProviderToken: string | null;
  profile: PatientProfile | null;
  medications: PatientMedication[];
  todayLogs: MedicationLog[];
  todayDate: string;
  loading: boolean;
  dataError: string | null;
  authError: string | null;
  isConfigured: boolean;
  configurationError: string | null;
  signInWithGoogle: () => Promise<void>;
  signInWithEmail: (email: string, password: string) => Promise<void>;
  signUpWithEmail: (email: string, password: string, fullName: string) => Promise<void>;
  signOut: () => Promise<void>;
  saveProfile: (updates: PatientProfileUpdate) => Promise<PatientProfile>;
  addMedication: (medication: NewPatientMedication) => Promise<PatientMedication>;
  updateMedication: (id: string, updates: Partial<PatientMedication>) => Promise<PatientMedication>;
  removeMedication: (id: string) => Promise<void>;
  setDoseStatus: (medicationId: string, scheduledTime: string, status: DoseStatus) => Promise<void>;
  refreshPatientData: () => Promise<void>;
  clearAuthError: () => void;
}

const PatientContext = createContext<PatientContextValue | null>(null);

function dateInCairo() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Cairo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}`;
}

function storedGoogleToken() {
  try {
    return sessionStorage.getItem("dawaii-google-provider-token");
  } catch {
    return null;
  }
}

function persistGoogleToken(token: string | null) {
  try {
    if (token) sessionStorage.setItem("dawaii-google-provider-token", token);
    else sessionStorage.removeItem("dawaii-google-provider-token");
  } catch {
    return;
  }
}

function profileDefaults(user: User): PatientProfile {
  const metadataName = user.user_metadata.full_name;
  return {
    id: user.id,
    full_name: typeof metadataName === "string" ? metadataName : user.email?.split("@")[0] ?? "",
    age: null,
    gender: null,
    is_pregnant_or_lactating: false,
    chronic_conditions: [],
    allergies: [],
  };
}

function errorText(error: unknown) {
  return error instanceof Error ? error.message : "حدث خطأ أثناء حفظ البيانات. حاول مرة أخرى.";
}

export function PatientProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [googleProviderToken, setGoogleProviderToken] = useState<string | null>(storedGoogleToken);
  const [profile, setProfile] = useState<PatientProfile | null>(null);
  const [medications, setMedications] = useState<PatientMedication[]>([]);
  const [todayLogs, setTodayLogs] = useState<MedicationLog[]>([]);
  const [loading, setLoading] = useState(Boolean(supabase));
  const [dataError, setDataError] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);

  const loadPatientData = useCallback(async (activeUser: User) => {
    if (!supabase) return;
    setDataError(null);
    const today = dateInCairo();
    const profileResult = await supabase.from("patient_profiles").select("*").eq("id", activeUser.id).maybeSingle();
    if (profileResult.error) throw profileResult.error;
    let nextProfile = profileResult.data;
    if (!nextProfile) {
      const inserted = await supabase.from("patient_profiles").upsert(profileDefaults(activeUser)).select("*").single();
      if (inserted.error) throw inserted.error;
      nextProfile = inserted.data;
    }

    const [medicationResult, logsResult] = await Promise.all([
      supabase.from("patient_medications").select("*").eq("user_id", activeUser.id),
      supabase.from("medication_logs").select("*").eq("user_id", activeUser.id).eq("scheduled_date", today),
    ]);
    if (medicationResult.error) throw medicationResult.error;
    if (logsResult.error) throw logsResult.error;
    setProfile(nextProfile);
    setMedications(medicationResult.data ?? []);
    setTodayLogs(logsResult.data ?? []);
  }, []);

  const acceptSession = useCallback(async (nextSession: Session | null) => {
    setSession(nextSession);
    setUser(nextSession?.user ?? null);
    if (!nextSession) {
      setProfile(null);
      setMedications([]);
      setTodayLogs([]);
      setGoogleProviderToken(null);
      persistGoogleToken(null);
      setLoading(false);
      return;
    }

    setProfile(null);
    setMedications([]);
    setTodayLogs([]);
    setDataError(null);
    const providerToken = nextSession.provider_token ?? storedGoogleToken();
    setGoogleProviderToken(providerToken);
    if (nextSession.provider_token) persistGoogleToken(nextSession.provider_token);
    setLoading(true);
    try {
      await loadPatientData(nextSession.user);
    } catch {
      setDataError("تعذر تحميل بيانات المريض. تحقق من إعداد جداول Supabase وسياسات الوصول ثم أعد المحاولة.");
    } finally {
      setLoading(false);
    }
  }, [loadPatientData]);

  useEffect(() => {
    if (!supabase) {
      setLoading(false);
      return;
    }
    let active = true;
    void supabase.auth.getSession().then(({ data, error }) => {
      if (!active) return;
      if (error) setAuthError(error.message);
      void acceptSession(data.session);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      queueMicrotask(() => {
        if (active) void acceptSession(nextSession);
      });
    });
    return () => {
      active = false;
      data.subscription.unsubscribe();
    };
  }, [acceptSession]);

  const requireClient = useCallback(() => {
    if (!supabase) throw new Error(supabaseConfigurationError ?? "إعداد Supabase غير مكتمل.");
    return supabase;
  }, []);

  const runAuth = useCallback(async (operation: () => Promise<{ error: { message: string } | null }>) => {
    setAuthError(null);
    try {
      const result = await operation();
      if (result.error) throw result.error;
    } catch (error) {
      const message = errorText(error);
      setAuthError(message);
      throw new Error(message);
    }
  }, []);

  const signInWithGoogle = useCallback(async () => {
    const client = requireClient();
    await runAuth(() => client.auth.signInWithOAuth({
      provider: "google",
      options: {
        scopes: "https://www.googleapis.com/auth/calendar.events",
        queryParams: { access_type: "offline", prompt: "consent" },
        redirectTo: `${window.location.origin}/medications`,
      },
    }));
  }, [requireClient, runAuth]);

  const signInWithEmail = useCallback(async (email: string, password: string) => {
    const client = requireClient();
    await runAuth(() => client.auth.signInWithPassword({ email, password }));
  }, [requireClient, runAuth]);

  const signUpWithEmail = useCallback(async (email: string, password: string, fullName: string) => {
    const client = requireClient();
    await runAuth(() => client.auth.signUp({
      email,
      password,
      options: { data: { full_name: fullName } },
    }));
  }, [requireClient, runAuth]);

  const signOut = useCallback(async () => {
    const client = requireClient();
    await runAuth(() => client.auth.signOut());
  }, [requireClient, runAuth]);

  const saveProfile = useCallback(async (updates: PatientProfileUpdate) => {
    const client = requireClient();
    if (!user) throw new Error("سجّل الدخول أولاً لحفظ ملفك الصحي.");
    const current = profile ?? profileDefaults(user);
    const result = await client.from("patient_profiles").upsert({ ...current, ...updates, id: user.id }).select("*").single();
    if (result.error) throw new Error(errorText(result.error));
    setProfile(result.data);
    return result.data;
  }, [profile, requireClient, user]);

  const addMedication = useCallback(async (medication: NewPatientMedication) => {
    const client = requireClient();
    if (!user) throw new Error("سجّل الدخول أولاً لإضافة دواء.");
    const result = await client.from("patient_medications").insert({ ...medication, user_id: user.id }).select("*").single();
    if (result.error) throw new Error(errorText(result.error));
    setMedications((current) => [result.data, ...current]);
    return result.data;
  }, [requireClient, user]);

  const updateMedication = useCallback(async (id: string, updates: Partial<PatientMedication>) => {
    const client = requireClient();
    const result = await client.from("patient_medications").update(updates).eq("id", id).select("*").single();
    if (result.error) throw new Error(errorText(result.error));
    setMedications((current) => current.map((item) => item.id === id ? result.data : item));
    return result.data;
  }, [requireClient]);

  const removeMedication = useCallback(async (id: string) => {
    const client = requireClient();
    const result = await client.from("patient_medications").delete().eq("id", id);
    if (result.error) throw new Error(errorText(result.error));
    setMedications((current) => current.filter((item) => item.id !== id));
    setTodayLogs((current) => current.filter((item) => item.medication_id !== id));
  }, [requireClient]);

  const setDoseStatus = useCallback(async (medicationId: string, scheduledTime: string, status: DoseStatus) => {
    const client = requireClient();
    if (!user) throw new Error("سجّل الدخول أولاً لتحديث الجرعة.");
    const today = dateInCairo();
    const existing = await client.from("medication_logs").select("id").eq("user_id", user.id)
      .eq("medication_id", medicationId).eq("scheduled_date", today).eq("scheduled_time", scheduledTime).maybeSingle();
    if (existing.error) throw new Error(errorText(existing.error));
    const result = existing.data
      ? await client.from("medication_logs").update({ status }).eq("id", existing.data.id).select("*").single()
      : await client.from("medication_logs").insert({
        user_id: user.id,
        medication_id: medicationId,
        scheduled_date: today,
        scheduled_time: scheduledTime,
        status,
      }).select("*").single();
    if (result.error) throw new Error(errorText(result.error));
    setTodayLogs((current) => [
      ...current.filter((item) => item.id !== result.data.id && !(item.medication_id === medicationId && item.scheduled_time === scheduledTime)),
      result.data,
    ]);
  }, [requireClient, user]);

  const refreshPatientData = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    try {
      await loadPatientData(user);
      setDataError(null);
    } catch {
      setDataError("تعذر تحديث بيانات المريض. تحقق من اتصالك ثم حاول مرة أخرى.");
    } finally {
      setLoading(false);
    }
  }, [loadPatientData, user]);

  const value = useMemo<PatientContextValue>(() => ({
    user,
    session,
    googleProviderToken,
    profile,
    medications,
    todayLogs,
    todayDate: dateInCairo(),
    loading,
    dataError,
    authError,
    isConfigured: Boolean(supabase),
    configurationError: supabaseConfigurationError,
    signInWithGoogle,
    signInWithEmail,
    signUpWithEmail,
    signOut,
    saveProfile,
    addMedication,
    updateMedication,
    removeMedication,
    setDoseStatus,
    refreshPatientData,
    clearAuthError: () => setAuthError(null),
  }), [
    user, session, googleProviderToken, profile, medications, todayLogs, loading, dataError, authError,
    signInWithGoogle, signInWithEmail, signUpWithEmail, signOut, saveProfile, addMedication,
    updateMedication, removeMedication, setDoseStatus, refreshPatientData,
  ]);

  return <PatientContext.Provider value={value}>{children}</PatientContext.Provider>;
}

export function usePatient() {
  const context = useContext(PatientContext);
  if (!context) throw new Error("usePatient must be used within a PatientProvider");
  return context;
}
