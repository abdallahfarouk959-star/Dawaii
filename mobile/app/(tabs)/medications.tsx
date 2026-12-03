import React, { useMemo, useState } from "react";
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  AlertTriangle,
  Bell,
  CalendarCheck,
  Check,
  Pill,
  Plus,
  Trash2,
} from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import { DisclaimerBanner } from "../../src/components/DisclaimerBanner";
import { useAuth } from "../../src/context/AuthContext";
import { useMedications } from "../../src/context/MedicationsContext";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";
import { matchDrugAllergies } from "../../src/utils/allergyMatcher";
import { formatCairoDate, formatTime12hAr, MEAL_AR } from "../../src/utils/drugDisplay";

const DAY_NAMES_AR = ["أحد", "إثنين", "ثلاثاء", "أربعاء", "خميس", "جمعة", "سبت"];

export default function MyMedicationsScreen() {
  const router = useRouter();
  const { colors } = useTheme();
  const { googleProviderToken } = useAuth();
  const { medications, doseLogs, profile, logDose, removeMedication } = useMedications();

  const allergyConflicts = useMemo(() => {
    if (profile.allergies.length === 0) return [];
    const list: { medName: string; allergyLabel: string; matchedTerm: string }[] = [];
    for (const med of medications) {
      const hit = matchDrugAllergies(
        {
          name_en: med.drug_name_en,
          name_ar: med.drug_name_ar,
          active_ingredients: med.active_ingredients,
        },
        profile.allergies
      );
      if (hit) {
        list.push({
          medName: med.drug_name_ar || med.drug_name_en,
          allergyLabel: hit.allergyLabel,
          matchedTerm: hit.matchedTerm,
        });
      }
    }
    return list;
  }, [medications, profile.allergies]);

  const days = useMemo(() => {
    const out: { dateStr: string; dayNum: number; label: string }[] = [];
    const base = new Date();
    for (let i = -2; i <= 4; i++) {
      const d = new Date(base);
      d.setDate(base.getDate() + i);
      out.push({
        dateStr: formatCairoDate(d),
        dayNum: d.getDate(),
        label: DAY_NAMES_AR[d.getDay()],
      });
    }
    return out;
  }, []);

  const [selectedDate, setSelectedDate] = useState(() => formatCairoDate());

  const catalogDrugIds = useMemo(
    () =>
      Array.from(
        new Set(
          medications
            .map((m) => m.drug_id)
            .filter((id): id is number => typeof id === "number" && id > 0)
        )
      ),
    [medications]
  );

  // Automatic Drug-to-Drug Interaction Check powered by live Azure API
  const { data: interactionsData } = useQuery({
    queryKey: ["cabinet-interactions", catalogDrugIds.join(",")],
    queryFn: () => dawaiApi.checkInteractions(catalogDrugIds),
    enabled: catalogDrugIds.length >= 2,
  });

  const timelineSlots = useMemo(() => {
    const list: {
      key: string;
      med: (typeof medications)[number];
      time: string;
      minutes: number;
      scheduledIso: string;
      taken: boolean;
    }[] = [];

    for (const med of medications) {
      for (const hhmm of med.dose_times) {
        const [h, m] = hhmm.split(":").map((n) => Number(n) || 0);
        const scheduledIso = `${selectedDate}T${hhmm}:00`;
        const taken = doseLogs.some(
          (l) =>
            l.medication_id === med.id &&
            l.scheduled_for.startsWith(scheduledIso) &&
            l.status === "taken"
        );
        list.push({
          key: `${med.id}_${hhmm}`,
          med,
          time: hhmm,
          minutes: h * 60 + m,
          scheduledIso,
          taken,
        });
      }
    }
    list.sort((a, b) => a.minutes - b.minutes);
    return list;
  }, [medications, doseLogs, selectedDate]);

  const confirmDelete = (id: string, name: string) => {
    Alert.alert("حذف الدواء", `هل تريد حذف «${name}» وإيقاف تنبيهاته؟`, [
      { text: "إلغاء", style: "cancel" },
      {
        text: "حذف",
        style: "destructive",
        onPress: () => removeMedication(id),
      },
    ]);
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={[styles.title, { color: colors.onSurface }]}>أدويتي اليوم</Text>
          <View style={styles.syncRow}>
            <CalendarCheck
              size={14}
              color={googleProviderToken ? colors.emerald : colors.onSurfaceVariant}
            />
            <Text
              style={[
                styles.syncText,
                { color: googleProviderToken ? colors.emerald : colors.onSurfaceVariant },
              ]}
            >
              {googleProviderToken
                ? "متصل بتقويم جوجل ✓"
                : "التنبيه المحلي مفعّل (اربط جوجل من حسابي)"}
            </Text>
          </View>
        </View>

        <Pressable
          onPress={() => router.push("/add-medication")}
          style={[styles.addBtn, { backgroundColor: colors.primary }]}
        >
          <Plus size={18} color={colors.onPrimary} />
          <Text style={[styles.addBtnText, { color: colors.onPrimary }]}>إضافة</Text>
        </Pressable>
      </View>

      {/* 7-Day Calendar Strip */}
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={styles.daysRow}
      >
        {days.map((d) => {
          const active = d.dateStr === selectedDate;
          return (
            <Pressable
              key={d.dateStr}
              onPress={() => setSelectedDate(d.dateStr)}
              style={[
                styles.dayPill,
                {
                  backgroundColor: active ? colors.primary : colors.card,
                  borderColor: active ? colors.primary : colors.outline,
                },
              ]}
            >
              <Text
                style={[
                  styles.dayLabel,
                  { color: active ? colors.onPrimary : colors.onSurfaceVariant },
                ]}
              >
                {d.label}
              </Text>
              <Text
                style={[
                  styles.dayNum,
                  { color: active ? colors.onPrimary : colors.onSurface },
                ]}
              >
                {d.dayNum}
              </Text>
            </Pressable>
          );
        })}
      </ScrollView>

      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* Automatic Allergy Conflict Alert */}
        {allergyConflicts.length > 0 ? (
          <View
            style={[
              styles.interAlert,
              { backgroundColor: colors.coralTint, borderColor: colors.coral },
            ]}
          >
            <View style={styles.interHeader}>
              <AlertTriangle size={20} color={colors.coral} />
              <Text style={[styles.interTitle, { color: colors.coral }]}>
                تنبيه حساسية في أدويتك ({allergyConflicts.length})
              </Text>
            </View>
            {allergyConflicts.map((c, idx) => (
              <View key={idx} style={styles.interItem}>
                <Text style={[styles.interPair, { color: colors.onSurface }]}>
                  {c.medName}
                </Text>
                <Text style={[styles.interMsg, { color: colors.onSurfaceVariant }]}>
                  يحتوي على «{c.matchedTerm}» ويتعارض مع حساسية {c.allergyLabel} المسجلة في حسابك — راجع الطبيب أو الصيدلي فوراً.
                </Text>
              </View>
            ))}
          </View>
        ) : null}

        {/* Automatic Drug-to-Drug Interaction Alert */}
        {interactionsData && interactionsData.total_interactions > 0 ? (
          <View
            style={[
              styles.interAlert,
              { backgroundColor: colors.coralTint, borderColor: colors.coral },
            ]}
          >
            <View style={styles.interHeader}>
              <AlertTriangle size={20} color={colors.coral} />
              <Text style={[styles.interTitle, { color: colors.coral }]}>
                تنبيه تداخل دوائي بين أدويتك ({interactionsData.total_interactions})
              </Text>
            </View>
            {interactionsData.interactions.slice(0, 3).map((it, idx) => (
              <View key={idx} style={styles.interItem}>
                <Text style={[styles.interPair, { color: colors.onSurface }]}>
                  {it.drug_a_name} + {it.drug_b_name}
                </Text>
                <Text style={[styles.interMsg, { color: colors.onSurfaceVariant }]}>
                  {it.message_ar}
                </Text>
              </View>
            ))}
          </View>
        ) : null}

        {timelineSlots.length === 0 ? (
          <View
            style={[
              styles.emptyCard,
              { backgroundColor: colors.card, borderColor: colors.outline },
            ]}
          >
            <Pill size={42} color={colors.sageAccent} />
            <Text style={[styles.emptyTitle, { color: colors.onSurface }]}>
              مفيش أدوية مجدولة لسه
            </Text>
            <Text style={[styles.emptySub, { color: colors.onSurfaceVariant }]}>
              أضف أدويتك عشان نفكّرك بكل جرعة على موبايلك وتقويم جوجل ونفحص التداخلات بينها تلقائياً.
            </Text>
            <Pressable
              onPress={() => router.push("/add-medication")}
              style={[styles.emptyCta, { backgroundColor: colors.primary }]}
            >
              <Plus size={18} color={colors.onPrimary} />
              <Text style={[styles.addBtnText, { color: colors.onPrimary }]}>
                إضافة أول دواء
              </Text>
            </Pressable>
          </View>
        ) : (
          timelineSlots.map((slot) => (
            <View
              key={slot.key}
              style={[
                styles.doseCard,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <View style={styles.doseTop}>
                <View style={[styles.timeTag, { backgroundColor: colors.surfaceLow }]}>
                  <Bell size={13} color={colors.primary} />
                  <Text style={[styles.timeTagText, { color: colors.primary }]}>
                    {formatTime12hAr(slot.time)}
                  </Text>
                </View>

                <Pressable
                  onPress={() =>
                    confirmDelete(
                      slot.med.id,
                      slot.med.drug_name_ar || slot.med.drug_name_en
                    )
                  }
                  hitSlop={10}
                >
                  <Trash2 size={16} color={colors.onSurfaceVariant} />
                </Pressable>
              </View>

              <Text style={[styles.medName, { color: colors.onSurface }]}>
                {slot.med.drug_name_ar || slot.med.drug_name_en}
              </Text>
              <Text style={[styles.medSub, { color: colors.onSurfaceVariant }]}>
                {slot.med.dose_instruction || "جرعة واحدة"} ·{" "}
                {MEAL_AR[slot.med.meal_relation]}
                {slot.med.sync_google_calendar ? " · تقويم جوجل 🔔" : ""}
              </Text>

              <Pressable
                onPress={() => logDose(slot.med.id, slot.scheduledIso, "taken")}
                disabled={slot.taken}
                style={[
                  styles.checkBtn,
                  {
                    backgroundColor: slot.taken ? colors.emeraldTint : colors.primary,
                  },
                ]}
              >
                <Check
                  size={16}
                  color={slot.taken ? colors.emerald : colors.onPrimary}
                />
                <Text
                  style={[
                    styles.checkBtnText,
                    { color: slot.taken ? colors.emerald : colors.onPrimary },
                  ]}
                >
                  {slot.taken ? "تم أخذ الجرعة ✓" : "تسجيل الجرعة"}
                </Text>
              </Pressable>
            </View>
          ))
        )}

        <DisclaimerBanner />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.md,
    paddingBottom: SPACING.sm,
  },
  title: { fontFamily: FONTS.arExtraBold, fontSize: 22, textAlign: "left" },
  syncRow: { flexDirection: "row", alignItems: "center", gap: 5, marginTop: 2 },
  syncText: { fontFamily: FONTS.arSemiBold, fontSize: 11 },
  addBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: RADII.full,
    minHeight: 42,
  },
  addBtnText: { fontFamily: FONTS.arBold, fontSize: 13 },
  daysRow: {
    paddingHorizontal: SPACING.xxl,
    paddingVertical: SPACING.sm,
    gap: SPACING.sm,
  },
  dayPill: {
    width: 56,
    height: 68,
    borderRadius: RADII.lg,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    gap: 2,
  },
  dayLabel: { fontFamily: FONTS.arSemiBold, fontSize: 11 },
  dayNum: { fontFamily: FONTS.enBold, fontSize: 16 },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.sm,
    paddingBottom: 32,
    gap: SPACING.md,
  },
  interAlert: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: SPACING.sm,
  },
  interHeader: { flexDirection: "row", alignItems: "center", gap: SPACING.sm },
  interTitle: { fontFamily: FONTS.arBold, fontSize: 14, flex: 1, textAlign: "left" },
  interItem: { gap: 2, marginTop: 4 },
  interPair: { fontFamily: FONTS.enBold, fontSize: 12, writingDirection: "ltr", textAlign: "left" },
  interMsg: { fontFamily: FONTS.arRegular, fontSize: 12, lineHeight: 19, textAlign: "left" },
  emptyCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.xxl,
    alignItems: "center",
    gap: SPACING.md,
    marginTop: SPACING.md,
  },
  emptyTitle: { fontFamily: FONTS.arBold, fontSize: 18 },
  emptySub: { fontFamily: FONTS.arRegular, fontSize: 14, textAlign: "center", lineHeight: 22 },
  emptyCta: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: RADII.full,
  },
  doseCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: 6,
  },
  doseTop: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  timeTag: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADII.full,
  },
  timeTagText: { fontFamily: FONTS.arBold, fontSize: 12 },
  medName: { fontFamily: FONTS.arBold, fontSize: 16, textAlign: "left" },
  medSub: { fontFamily: FONTS.arRegular, fontSize: 13, textAlign: "left" },
  checkBtn: {
    marginTop: SPACING.sm,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    minHeight: 44,
    borderRadius: RADII.input,
  },
  checkBtnText: { fontFamily: FONTS.arBold, fontSize: 14 },
});
