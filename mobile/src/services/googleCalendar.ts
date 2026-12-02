import type { UserMedication } from "../api/types";
import { MEAL_AR } from "../utils/drugDisplay";

const CALENDAR_API_BASE = "https://www.googleapis.com/calendar/v3/calendars/primary/events";

function buildRrule(med: Pick<UserMedication, "is_chronic" | "end_date">): string[] {
  if (med.is_chronic || !med.end_date) {
    return ["RRULE:FREQ=DAILY"];
  }
  const untilCompact = med.end_date.replace(/-/g, "");
  return [`RRULE:FREQ=DAILY;UNTIL=${untilCompact}T235959Z`];
}

function addMinutesToTime(dateYmd: string, hhmm: string, addMinutes: number): string {
  const [h, m] = hhmm.split(":").map((v) => Number(v) || 0);
  const totalMin = h * 60 + m + addMinutes;
  const endH = Math.floor(totalMin / 60) % 24;
  const endM = totalMin % 60;
  return `${dateYmd}T${String(endH).padStart(2, "0")}:${String(endM).padStart(2, "0")}:00`;
}

export async function createMedicationCalendarEvents(
  providerToken: string,
  med: Pick<
    UserMedication,
    | "drug_name_ar"
    | "drug_name_en"
    | "strength_display"
    | "dose_instruction"
    | "meal_relation"
    | "dose_times"
    | "start_date"
    | "end_date"
    | "is_chronic"
  >,
  leadMinutes = 10
): Promise<{ eventIds: string[]; error?: string }> {
  const createdIds: string[] = [];
  const displayName = med.drug_name_ar || med.drug_name_en;
  const mealText = MEAL_AR[med.meal_relation] ?? "";
  const description = [
    med.drug_name_en,
    med.strength_display ? `التركيز: ${med.strength_display}` : null,
    med.dose_instruction ? `الجرعة: ${med.dose_instruction}` : null,
    mealText ? `الموعد: ${mealText}` : null,
    "تنبيه مجدول تلقائياً عبر تطبيق دوائي — استشر طبيبك أو الصيدلي قبل تعديل الجرعة.",
  ]
    .filter(Boolean)
    .join("\n");

  const recurrence = buildRrule(med);

  for (const hhmm of med.dose_times) {
    const startDateTime = `${med.start_date}T${hhmm}:00`;
    const endDateTime = addMinutesToTime(med.start_date, hhmm, 15);

    const response = await fetch(CALENDAR_API_BASE, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${providerToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        summary: `💊 موعد دواء: ${displayName}`,
        description,
        start: { dateTime: startDateTime, timeZone: "Africa/Cairo" },
        end: { dateTime: endDateTime, timeZone: "Africa/Cairo" },
        recurrence,
        reminders: {
          useDefault: false,
          overrides: [{ method: "popup", minutes: leadMinutes }],
        },
      }),
    });

    if (response.status === 401) {
      return {
        eventIds: createdIds,
        error: "انتهت صلاحية ربط تقويم جوجل. أعد تسجيل الدخول بجوجل من شاشة حسابي.",
      };
    }

    if (!response.ok) {
      return {
        eventIds: createdIds,
        error: "تعذر إنشاء الحدث في تقويم جوجل حالياً — تم حفظ التنبيه المحلي على الموبايل.",
      };
    }

    const created = (await response.json()) as { id?: string };
    if (created.id) {
      createdIds.push(created.id);
    }
  }

  return { eventIds: createdIds };
}

export async function deleteMedicationCalendarEvents(
  providerToken: string | null,
  eventIds: string[]
): Promise<void> {
  if (!providerToken || eventIds.length === 0) return;
  await Promise.allSettled(
    eventIds.map((eventId) =>
      fetch(`${CALENDAR_API_BASE}/${encodeURIComponent(eventId)}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${providerToken}` },
      })
    )
  );
}
