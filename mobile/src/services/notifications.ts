import * as Notifications from "expo-notifications";
import { Platform } from "react-native";
import type { UserMedication } from "../api/types";
import { MEAL_AR } from "../utils/drugDisplay";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

export async function requestNotificationPermissions(): Promise<boolean> {
  if (Platform.OS === "web") return false;
  try {
    const existing = await Notifications.getPermissionsAsync();
    if (existing.granted) return true;
    const requested = await Notifications.requestPermissionsAsync();
    return requested.granted;
  } catch {
    return false;
  }
}

export async function scheduleLocalMedicationReminders(
  med: Pick<
    UserMedication,
    "drug_name_ar" | "drug_name_en" | "dose_instruction" | "meal_relation" | "dose_times"
  >
): Promise<string[]> {
  if (Platform.OS === "web") return [];
  const granted = await requestNotificationPermissions();
  if (!granted) return [];

  const ids: string[] = [];
  const title = `💊 موعد دواء: ${med.drug_name_ar || med.drug_name_en}`;
  const body = [med.dose_instruction || "جرعة مجدولة", MEAL_AR[med.meal_relation]]
    .filter(Boolean)
    .join(" · ");

  for (const hhmm of med.dose_times) {
    const [hourStr, minuteStr] = hhmm.split(":");
    const hour = Number(hourStr);
    const minute = Number(minuteStr);
    if (Number.isNaN(hour) || Number.isNaN(minute)) continue;
    try {
      const id = await Notifications.scheduleNotificationAsync({
        content: {
          title,
          body,
          sound: true,
        },
        trigger: {
          type: Notifications.SchedulableTriggerInputTypes.DAILY,
          hour,
          minute,
        },
      });
      ids.push(id);
    } catch {
      // Ignore scheduling failures in emulators without notification channel support
    }
  }
  return ids;
}

export async function cancelLocalMedicationReminders(ids: string[]): Promise<void> {
  if (Platform.OS === "web" || ids.length === 0) return;
  await Promise.allSettled(
    ids.map((id) => Notifications.cancelScheduledNotificationAsync(id))
  );
}
