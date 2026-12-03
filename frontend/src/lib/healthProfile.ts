import type { HealthProfile } from "../types/api.ts";

export const HEALTH_PROFILE_STORAGE_KEY = "dawai.health-profile.v1";
export const HEALTH_PROFILE_TTL_MS = 30 * 24 * 60 * 60 * 1000;
const MAX_STORED_LENGTH = 1024;
const PROFILE_FIELDS = [
  "adult_confirmed",
  "allergies",
  "chronic_conditions",
  "regular_medicines",
] as const;
const ANSWERS = new Set(["yes", "no", "unknown"]);

export type ProfileStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export function emptyHealthProfile(): HealthProfile {
  return {
    adult_confirmed: "unknown",
    allergies: "unknown",
    chronic_conditions: "unknown",
    regular_medicines: "unknown",
  };
}

export function validatedHealthProfile(value: unknown): HealthProfile | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const record = value as Record<string, unknown>;
  if (
    Object.keys(record).length !== PROFILE_FIELDS.length ||
    !PROFILE_FIELDS.every(
      (key) => typeof record[key] === "string" && ANSWERS.has(record[key] as string),
    )
  ) {
    return null;
  }
  return Object.fromEntries(
    PROFILE_FIELDS.map((field) => [field, record[field]]),
  ) as unknown as HealthProfile;
}

export function browserProfileStorage(): ProfileStorage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function removeSavedHealthProfile(storage: ProfileStorage | null): boolean {
  if (!storage) return false;
  try {
    storage.removeItem(HEALTH_PROFILE_STORAGE_KEY);
    return true;
  } catch {
    return false;
  }
}

export function loadSavedHealthProfile(
  storage: ProfileStorage | null,
  now = Date.now(),
): HealthProfile | null {
  if (!storage) return null;
  try {
    const raw = storage.getItem(HEALTH_PROFILE_STORAGE_KEY);
    if (!raw) return null;
    if (raw.length > MAX_STORED_LENGTH) throw new Error("invalid profile");
    const stored = JSON.parse(raw) as Record<string, unknown> | null;
    if (!stored || typeof stored !== "object" || Array.isArray(stored)) {
      throw new Error("invalid profile");
    }
    const profile = validatedHealthProfile(stored.profile);
    if (
      Object.keys(stored).sort().join(",") !== "expires_at,profile,saved_at,version" ||
      stored.version !== 1 ||
      typeof stored.saved_at !== "number" ||
      typeof stored.expires_at !== "number" ||
      !Number.isSafeInteger(stored.saved_at) ||
      !Number.isSafeInteger(stored.expires_at) ||
      stored.saved_at > now ||
      stored.expires_at <= now ||
      stored.expires_at - stored.saved_at !== HEALTH_PROFILE_TTL_MS ||
      !profile
    ) {
      throw new Error("invalid profile");
    }
    return profile;
  } catch {
    removeSavedHealthProfile(storage);
    return null;
  }
}

export function saveHealthProfile(
  storage: ProfileStorage | null,
  profile: HealthProfile,
  consent: boolean,
  now = Date.now(),
): boolean {
  const safeProfile = validatedHealthProfile(profile);
  if (!storage || consent !== true || !safeProfile || !Number.isSafeInteger(now)) return false;
  try {
    storage.setItem(
      HEALTH_PROFILE_STORAGE_KEY,
      JSON.stringify({
        version: 1,
        saved_at: now,
        expires_at: now + HEALTH_PROFILE_TTL_MS,
        profile: safeProfile,
      }),
    );
    return true;
  } catch {
    return false;
  }
}
