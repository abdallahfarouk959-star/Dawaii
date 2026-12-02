import type { PatientMedication } from "../context/PatientContext.tsx";

const CALENDAR_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events";
const CAIRO_TIME_ZONE = "Africa/Cairo";

interface GoogleCalendarEventResponse {
  id: string;
}

function shiftLocalDateTime(date: string, time: string, minutes: number) {
  const [year, month, day] = date.split("-").map(Number);
  const [hour, minute] = time.split(":").map(Number);
  const shifted = new Date(Date.UTC(year, month - 1, day, hour, minute + minutes));
  const shiftedDate = `${shifted.getUTCFullYear()}-${String(shifted.getUTCMonth() + 1).padStart(2, "0")}-${String(shifted.getUTCDate()).padStart(2, "0")}`;
  const shiftedTime = `${String(shifted.getUTCHours()).padStart(2, "0")}:${String(shifted.getUTCMinutes()).padStart(2, "0")}:00`;
  return { date: shiftedDate, dateTime: `${shiftedDate}T${shiftedTime}` };
}

function dailyCount(startDate: string, endDate: string) {
  const start = new Date(`${startDate}T00:00:00Z`).getTime();
  const end = new Date(`${endDate}T00:00:00Z`).getTime();
  return Math.max(1, Math.floor((end - start) / 86_400_000) + 1);
}

function eventDescription(medication: PatientMedication) {
  return [
    `الجرعة: ${medication.dosage || "حسب وصف الطبيب"}`,
    medication.active_ingredient ? `المادة الفعالة: ${medication.active_ingredient}` : null,
    medication.notes ? `ملاحظات: ${medication.notes}` : null,
    "تذكير دوائي من دوائي. اتبع تعليمات طبيبك أو الصيدلي.",
  ].filter(Boolean).join("\n");
}

export async function syncMedicationToGoogleCalendar(
  medication: PatientMedication,
  providerToken: string,
): Promise<string[]> {
  if (!providerToken) throw new Error("لا يتوفر رمز Google. سجّل الدخول باستخدام Google أو حمّل ملف التقويم.");
  if (medication.schedule_times.length === 0) throw new Error("أضف وقتًا واحدًا على الأقل للجرعة قبل المزامنة.");

  const recurrence = medication.end_date
    ? `RRULE:FREQ=DAILY;COUNT=${dailyCount(medication.start_date, medication.end_date)}`
    : "RRULE:FREQ=DAILY";
  const eventIds: string[] = [];

  for (const time of medication.schedule_times) {
    const startDateTime = `${medication.start_date}T${time}:00`;
    const end = shiftLocalDateTime(medication.start_date, time, 15);
    const response = await fetch(CALENDAR_EVENTS_URL, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${providerToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        summary: `دوائي: ${medication.drug_name}`,
        description: eventDescription(medication),
        start: { dateTime: startDateTime, timeZone: CAIRO_TIME_ZONE },
        end: { dateTime: end.dateTime, timeZone: CAIRO_TIME_ZONE },
        recurrence: [recurrence],
        reminders: { useDefault: false, overrides: [{ method: "popup", minutes: 0 }] },
      }),
    });
    const payload: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const message = typeof payload === "object" && payload !== null && "error" in payload &&
        typeof payload.error === "object" && payload.error !== null && "message" in payload.error &&
        typeof payload.error.message === "string"
        ? payload.error.message
        : "تعذرت مزامنة هذا الدواء مع تقويم Google.";
      if (eventIds.length > 0) await deleteMedicationCalendarEvents(eventIds, providerToken).catch(() => undefined);
      throw new Error(message);
    }
    const event = payload as GoogleCalendarEventResponse | null;
    if (!event?.id) {
      if (eventIds.length > 0) await deleteMedicationCalendarEvents(eventIds, providerToken).catch(() => undefined);
      throw new Error("لم يُرجع تقويم Google رقم الحدث.");
    }
    eventIds.push(event.id);
  }

  return eventIds;
}

export async function deleteMedicationCalendarEvents(eventIds: string[], providerToken: string) {
  if (!providerToken || eventIds.length === 0) return;
  const results = await Promise.all(eventIds.map(async (eventId) => {
    const response = await fetch(`${CALENDAR_EVENTS_URL}/${encodeURIComponent(eventId)}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${providerToken}` },
    });
    if (!response.ok && response.status !== 404) {
      throw new Error("تعذر حذف بعض تذكيرات الدواء من تقويم Google.");
    }
  }));
  return results;
}

function escapeIcs(value: string) {
  return value.replace(/\\/g, "\\\\").replace(/\n/g, "\\n").replace(/,/g, "\\,").replace(/;/g, "\\;");
}

function icsDate(date: string, time: string) {
  return `${date.replace(/-/g, "")}T${time.replace(":", "")}00`;
}

function createIcs(medication: PatientMedication) {
  const recurrence = medication.end_date
    ? `RRULE:FREQ=DAILY;COUNT=${dailyCount(medication.start_date, medication.end_date)}`
    : "RRULE:FREQ=DAILY";
  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
  const events = medication.schedule_times.map((time, index) => {
    const end = shiftLocalDateTime(medication.start_date, time, 15);
    return [
      "BEGIN:VEVENT",
      `UID:dawaii-${medication.id}-${index}@dawaii.app`,
      `DTSTAMP:${stamp}`,
      `DTSTART;TZID=${CAIRO_TIME_ZONE}:${icsDate(medication.start_date, time)}`,
      `DTEND;TZID=${CAIRO_TIME_ZONE}:${icsDate(end.date, end.dateTime.slice(11, 16))}`,
      recurrence,
      `SUMMARY:${escapeIcs(`دوائي: ${medication.drug_name}`)}`,
      `DESCRIPTION:${escapeIcs(eventDescription(medication))}`,
      "BEGIN:VALARM",
      "TRIGGER:PT0M",
      "ACTION:DISPLAY",
      `DESCRIPTION:${escapeIcs(`موعد جرعة ${medication.drug_name}`)}`,
      "END:VALARM",
      "END:VEVENT",
    ].join("\r\n");
  });
  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Dawaii//Medication Reminders//AR",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    `X-WR-TIMEZONE:${CAIRO_TIME_ZONE}`,
    ...events,
    "END:VCALENDAR",
    "",
  ].join("\r\n");
}

export function downloadMedicationIcs(medication: PatientMedication) {
  if (medication.schedule_times.length === 0) throw new Error("أضف وقتًا واحدًا على الأقل للجرعة قبل تحميل التقويم.");
  const blob = new Blob([createIcs(medication)], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `dawaii-${medication.drug_name.replace(/[^\p{L}\p{N}-]+/gu, "-")}.ics`;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
