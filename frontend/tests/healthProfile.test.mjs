import assert from "node:assert/strict";
import test from "node:test";

import {
  HEALTH_PROFILE_STORAGE_KEY,
  HEALTH_PROFILE_TTL_MS,
  browserProfileStorage,
  emptyHealthProfile,
  loadSavedHealthProfile,
  removeSavedHealthProfile,
  saveHealthProfile,
  validatedHealthProfile,
} from "../src/lib/healthProfile.ts";

const now = 1_700_000_000_000;
const profile = {
  adult_confirmed: "yes",
  allergies: "no",
  chronic_conditions: "unknown",
  regular_medicines: "no",
};

function memoryStorage() {
  const values = new Map();
  return {
    values,
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  };
}

test("a new optional profile contains only unknown answers", () => {
  assert.deepEqual(Object.values(emptyHealthProfile()), Array(4).fill("unknown"));
  assert.notEqual(emptyHealthProfile(), emptyHealthProfile());
});

test("only the four structured enum fields are accepted", () => {
  assert.deepEqual(validatedHealthProfile(profile), profile);
  for (const invalid of [
    null, [], "yes", {}, { ...profile, allergies: "penicillin" },
    { ...profile, adult_confirmed: true }, { ...profile, patient_name: "a name" },
  ]) {
    assert.equal(validatedHealthProfile(invalid), null);
  }
});

test("saving needs explicit true consent and does not alter unrelated data", () => {
  const storage = memoryStorage();
  storage.values.set("unrelated", "keep");
  assert.equal(saveHealthProfile(storage, profile, false, now), false);
  assert.equal(storage.values.has(HEALTH_PROFILE_STORAGE_KEY), false);
  assert.equal(saveHealthProfile(storage, profile, true, now), true);
  const stored = JSON.parse(storage.values.get(HEALTH_PROFILE_STORAGE_KEY));
  assert.deepEqual(stored.profile, profile);
  assert.equal(stored.version, 1);
  assert.equal(stored.expires_at - stored.saved_at, HEALTH_PROFILE_TTL_MS);
  assert.equal(storage.values.get("unrelated"), "keep");
});

test("loading returns an independent copy without saving or sending anything", () => {
  const storage = memoryStorage();
  saveHealthProfile(storage, profile, true, now);
  const before = storage.values.get(HEALTH_PROFILE_STORAGE_KEY);
  const loaded = loadSavedHealthProfile(storage, now + 1);
  assert.deepEqual(loaded, profile);
  loaded.allergies = "yes";
  assert.equal(storage.values.get(HEALTH_PROFILE_STORAGE_KEY), before);
});

test("expired and future-dated profiles are discarded", () => {
  for (const readTime of [now - 1, now + HEALTH_PROFILE_TTL_MS, now + HEALTH_PROFILE_TTL_MS + 1]) {
    const storage = memoryStorage();
    saveHealthProfile(storage, profile, true, now);
    assert.equal(loadSavedHealthProfile(storage, readTime), null);
    assert.equal(storage.values.has(HEALTH_PROFILE_STORAGE_KEY), false);
  }
});

test("corrupt, unknown-version, overlong and unexpected payloads are removed narrowly", () => {
  const valid = { version: 1, saved_at: now, expires_at: now + HEALTH_PROFILE_TTL_MS, profile };
  for (const raw of [
    "{", "null", "[]", "x".repeat(1025),
    JSON.stringify({ ...valid, version: 2 }),
    JSON.stringify({ ...valid, expires_at: now + HEALTH_PROFILE_TTL_MS + 1 }),
    JSON.stringify({ ...valid, transcript: "must not be stored" }),
    JSON.stringify({ ...valid, profile: { ...profile, symptoms: "free text" } }),
  ]) {
    const storage = memoryStorage();
    storage.values.set(HEALTH_PROFILE_STORAGE_KEY, raw);
    storage.values.set("unrelated", "keep");
    assert.equal(loadSavedHealthProfile(storage, now + 1), null);
    assert.equal(storage.values.has(HEALTH_PROFILE_STORAGE_KEY), false);
    assert.equal(storage.values.get("unrelated"), "keep");
  }
});

test("storage denial and quota errors never interrupt the chat caller", () => {
  const denied = {
    getItem: () => { throw new Error("SecurityError"); },
    setItem: () => { throw new Error("QuotaExceededError"); },
    removeItem: () => { throw new Error("SecurityError"); },
  };
  assert.equal(loadSavedHealthProfile(denied, now), null);
  assert.equal(saveHealthProfile(denied, profile, true, now), false);
  assert.equal(removeSavedHealthProfile(denied), false);
  assert.equal(loadSavedHealthProfile(null, now), null);
  assert.equal(saveHealthProfile(null, profile, true, now), false);
  assert.equal(removeSavedHealthProfile(null), false);
});

test("browser storage access is safe outside the browser or when blocked", () => {
  assert.equal(browserProfileStorage(), null);
  const previous = Object.getOwnPropertyDescriptor(globalThis, "window");
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { get localStorage() { throw new Error("SecurityError"); } },
  });
  try {
    assert.equal(browserProfileStorage(), null);
  } finally {
    if (previous) Object.defineProperty(globalThis, "window", previous);
    else delete globalThis.window;
  }
});

test("deletion removes only this profile key", () => {
  const storage = memoryStorage();
  saveHealthProfile(storage, profile, true, now);
  storage.values.set("another-app", "untouched");
  assert.equal(removeSavedHealthProfile(storage), true);
  assert.equal(storage.values.has(HEALTH_PROFILE_STORAGE_KEY), false);
  assert.equal(storage.values.get("another-app"), "untouched");
});
