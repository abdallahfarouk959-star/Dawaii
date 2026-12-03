import assert from "node:assert/strict";
import test from "node:test";

import { sanitizeAccountContext, sanitizeChatRequest } from "../src/lib/chatPayload.ts";

function supabaseMedication(overrides = {}) {
  return {
    id: "00000000-0000-4000-8000-000000000001",
    user_id: "00000000-0000-4000-8000-000000000002",
    product_id: "1559426243199761",
    drug_name: "viagra 50mg 4 f.c. tab",
    active_ingredient: "sildenafil",
    dosage: "قرص واحد",
    schedule_times: ["08:00"],
    start_date: "2026-12-03",
    end_date: null,
    notes: null,
    is_active: true,
    calendar_synced: false,
    google_event_ids: [],
    created_at: "2026-12-03T01:41:24.820806+00:00",
    drug_name_en: null,
    strength_display: null,
    dosage_form: null,
    image_url: null,
    times_per_day: 1,
    meal_relation: "ANY",
    is_chronic: false,
    local_notification_ids: [],
    updated_at: "2026-12-03T01:41:24.820806+00:00",
    ...overrides,
  };
}

function deepFreeze(value) {
  if (value !== null && typeof value === "object") {
    Object.values(value).forEach(deepFreeze);
    Object.freeze(value);
  }
  return value;
}

test("the supplied Supabase row becomes only the medication and reminder API fields", () => {
  const row = supabaseMedication();
  const account = sanitizeAccountContext({
    authenticated: true,
    user_name: "  Account user  ",
    age: 34,
    chronic_conditions: [],
    allergies: [],
    medications: [row],
    reminders: [row],
    user_id: row.user_id,
    google_provider_token: "must-stay-local",
    profile: { regular_medicines: "no" },
  });

  assert.deepEqual(account, {
    authenticated: true,
    user_name: "Account user",
    age: 34,
    chronic_conditions: [],
    allergies: [],
    medications: [{
      drug_name: "viagra 50mg 4 f.c. tab",
      active_ingredient: "sildenafil",
      product_id: 1559426243199761,
      is_active: true,
      schedule_times: ["08:00"],
    }],
    reminders: [{
      drug_name: "viagra 50mg 4 f.c. tab",
      schedule_times: ["08:00"],
      start_date: "2026-12-03",
      end_date: null,
    }],
  });
  assert.equal(Number.isSafeInteger(account.medications[0].product_id), true);
});

test("nulls and malformed arrays become valid optional values without dropping identifiable medication", () => {
  for (const value of [null, undefined, false, "account", [], 1]) {
    assert.equal(sanitizeAccountContext(value), null);
  }
  const account = sanitizeAccountContext({
    authenticated: true,
    user_name: null,
    age: null,
    chronic_conditions: null,
    allergies: "not-an-array",
    medications: [null, [], false, "bad-row", supabaseMedication({
      active_ingredient: null,
      product_id: null,
      schedule_times: null,
      is_active: null,
    })],
    reminders: [supabaseMedication({ schedule_times: null, start_date: null, end_date: null })],
  });

  assert.equal(account.user_name, null);
  assert.equal(account.age, null);
  assert.deepEqual(account.chronic_conditions, []);
  assert.deepEqual(account.allergies, []);
  assert.deepEqual(account.medications, [{
    drug_name: "viagra 50mg 4 f.c. tab",
    active_ingredient: null,
    product_id: null,
    is_active: true,
    schedule_times: [],
  }]);
  assert.deepEqual(account.reminders[0], {
    drug_name: "viagra 50mg 4 f.c. tab",
    schedule_times: [],
    start_date: null,
    end_date: null,
  });
  assert.deepEqual(sanitizeAccountContext({ medications: null, reminders: {} }).medications, []);
  assert.deepEqual(sanitizeAccountContext({ medications: null, reminders: {} }).reminders, []);
});

test("product identity accepts only positive safe integers and decimal integer strings", () => {
  const cases = [
    ["1559426243199761", 1559426243199761],
    [1559426243199761, 1559426243199761],
    [" 00123 ", 123],
    [Number.MAX_SAFE_INTEGER, Number.MAX_SAFE_INTEGER],
    [String(Number.MAX_SAFE_INTEGER), Number.MAX_SAFE_INTEGER],
    [null, null],
    [undefined, null],
    ["", null],
    ["  ", null],
    [0, null],
    ["0", null],
    [-1, null],
    ["-1", null],
    [1.5, null],
    ["1.5", null],
    ["1e3", null],
    ["0x10", null],
    [true, null],
    [false, null],
    [Number.NaN, null],
    [Number.POSITIVE_INFINITY, null],
    [Number.MAX_SAFE_INTEGER + 1, null],
    ["9007199254740993", null],
    ["00000000-0000-4000-8000-000000000001", null],
    [{ valueOf: () => 123 }, null],
  ];
  for (const [value, expected] of cases) {
    const actual = sanitizeAccountContext({ medications: [supabaseMedication({ product_id: value })] });
    assert.equal(actual.medications[0].product_id, expected, `product_id ${String(value)}`);
    assert.equal(actual.medications[0].drug_name, "viagra 50mg 4 f.c. tab");
    assert.equal(actual.medications[0].active_ingredient, "sildenafil");
  }
});

test("account values and collection sizes stay within the backend bounds", () => {
  const row = supabaseMedication({
    drug_name: `  ${"n".repeat(220)}  `,
    active_ingredient: `  ${"i".repeat(320)}  `,
    schedule_times: [null, 8, false, "  ", ...Array(20).fill(" 08:00 ")],
    start_date: "d".repeat(25),
    end_date: "e".repeat(25),
  });
  const account = sanitizeAccountContext({
    authenticated: true,
    user_name: `  ${"u".repeat(180)}  `,
    age: "130",
    chronic_conditions: [null, 1, "", ...Array(25).fill(" condition ")],
    allergies: [null, false, " ", ...Array(25).fill(" allergy ")],
    medications: Array(55).fill(row),
    reminders: Array(55).fill(row),
  });
  assert.equal(account.user_name, "u".repeat(160));
  assert.equal(account.age, 130);
  assert.deepEqual(account.chronic_conditions, Array(20).fill("condition"));
  assert.deepEqual(account.allergies, Array(20).fill("allergy"));
  assert.equal(account.medications.length, 50);
  assert.equal(account.reminders.length, 50);
  assert.equal(account.medications[0].drug_name, "n".repeat(200));
  assert.equal(account.medications[0].active_ingredient, "i".repeat(300));
  assert.deepEqual(account.medications[0].schedule_times, Array(16).fill("08:00"));
  assert.deepEqual(account.reminders[0].schedule_times, Array(16).fill("08:00"));
  assert.equal(account.reminders[0].start_date, "d".repeat(20));
  assert.equal(account.reminders[0].end_date, "e".repeat(20));
  for (const age of [-1, 131, 34.5, true, "not-an-age", Number.POSITIVE_INFINITY]) {
    assert.equal(sanitizeAccountContext({ age }).age, null);
  }
  assert.equal(sanitizeAccountContext({ age: 0 }).age, 0);
  assert.equal(sanitizeAccountContext({ authenticated: "true" }).authenticated, false);
});

test("missing display names retain the medication using the next available identity label", () => {
  const account = sanitizeAccountContext({ medications: [
    supabaseMedication({ drug_name: " ", drug_name_en: " English name " }),
    supabaseMedication({ drug_name: null, drug_name_en: null }),
    supabaseMedication({ drug_name: null, drug_name_en: null, active_ingredient: null }),
    supabaseMedication({ is_active: false }),
  ] });
  assert.deepEqual(account.medications.map((item) => item.drug_name), [
    "English name", "sildenafil", "دواء مسجل", "viagra 50mg 4 f.c. tab",
  ]);
  assert.equal(account.medications[3].is_active, false);
  assert.equal(account.medications[1].product_id, 1559426243199761);
});

test("request projection preserves confirmed profile and triage state independently of account data", () => {
  const state = { symptom_id: "headache", answers: { rf_one: "no", q_adult: "yes" } };
  const healthProfile = {
    adult_confirmed: "yes", allergies: "unknown", chronic_conditions: "no", regular_medicines: "yes",
  };
  const request = sanitizeChatRequest({
    message: "ما أدويتي الحالية؟",
    state,
    recommended_drug_ids: [123],
    last_mentioned_drug_ids: [456],
    health_profile: healthProfile,
    account_context: {
      authenticated: true,
      age: 12,
      medications: [supabaseMedication()],
      adult_confirmed: "no",
      health_profile: { ...healthProfile, adult_confirmed: "no" },
    },
    google_event_ids: ["private-event"],
    local_notification_ids: ["private-notification"],
    user_id: "private-user",
  });
  assert.deepEqual(Object.keys(request).sort(), [
    "account_context", "health_profile", "last_mentioned_drug_ids", "message", "recommended_drug_ids", "state",
  ]);
  assert.deepEqual(request.state, state);
  assert.deepEqual(request.health_profile, healthProfile);
  assert.deepEqual(request.recommended_drug_ids, [123]);
  assert.deepEqual(request.last_mentioned_drug_ids, [456]);
  assert.equal(request.account_context.medications.length, 1);
  assert.equal(request.account_context.age, 12);
  assert.equal("adult_confirmed" in request.account_context, false);
  assert.equal("health_profile" in request.account_context, false);
  assert.equal("google_event_ids" in JSON.parse(JSON.stringify(request)), false);
  assert.equal("google_event_ids" in request.account_context.medications[0], false);
});

test("sanitization does not mutate its input and is idempotent", () => {
  const input = {
    message: "حسابي",
    state: null,
    health_profile: null,
    account_context: {
      authenticated: true,
      user_name: " Account user ",
      medications: [supabaseMedication()],
      reminders: [supabaseMedication()],
    },
    unexpected: "not-on-the-wire",
  };
  const original = structuredClone(input);
  deepFreeze(input);
  const once = sanitizeChatRequest(input);
  const twice = sanitizeChatRequest(once);
  assert.deepEqual(input, original);
  assert.deepEqual(twice, once);
  assert.deepEqual(sanitizeAccountContext(once.account_context), once.account_context);
  assert.notEqual(once.account_context, input.account_context);
  assert.notEqual(once.account_context.medications[0], input.account_context.medications[0]);
  assert.notEqual(once.account_context.medications[0].schedule_times, input.account_context.medications[0].schedule_times);
  assert.notEqual(once.account_context.reminders[0], input.account_context.reminders[0]);
});
