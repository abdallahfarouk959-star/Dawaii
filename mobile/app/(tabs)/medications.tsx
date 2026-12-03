import React, { useMemo, useState } from "react";
import {
  Alert,
  Image,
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
  CalendarCheck,
  Check,
  CheckCircle2,
  Clock,
  CloudSun,
  Moon,
  Pill,
  Plus,
  Sparkles,
  Sun,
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

function getTimePeriodStyle(minutes: number, isDark: boolean) {
  if (minutes >= 300 && minutes < 720) {
    return {
      label: "الصباح",
      icon: Sun,
      accent: isDark ? "#FBBF24" : "#D97706",
      tint: isDark ? "#3B2D14" : "#FEF3C7",
    };
  }
  if (minutes >= 720 && minutes < 1020) {
    return {
      label: "الظهيرة",
      icon: CloudSun,
      accent: isDark ? "#60A5FA" : "#0284C7",
      tint: isDark ? "#172E45" : "#E0F2FE",
    };
  }
  return {
    label: "المساء",
    icon: Moon,
    accent: isDark ? "#C4B5FD" : "#6D28D9",
    tint: isDark ? "#291E47" : "#EDE9FE",
  };
}

export default function MyMedicationsScreen() {
  const router = useRouter();
  const { colors, isDark } = useTheme();
  const { googleProviderToken } = useAuth();
  const { medications, doseLogs, profile, logDose, removeMedication } = useMedications();

  const todayStr = useMemo(() => formatCairoDate(), []);

  const days = useMemo(() => {
    const out: { dateStr: string; dayNum: number; label: string; isToday: boolean }[] = [];
    const base = new Date();
    for (let i = -2; i <= 4; i++) {
      const d = new Date(base);
      d.setDate(base.getDate() + i);
      const dateStr = formatCairoDate(d);
      out.push({
        dateStr,
        dayNum: d.getDate(),
        label: DAY_NAMES_AR[d.getDay()],
        isToday: dateStr === todayStr,
      });
    }
    return out;
  }, [todayStr]);

  const [selectedDate, setSelectedDate] = useState(todayStr);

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

  const stats = useMemo(() => {
    const total = timelineSlots.length;
    const taken = timelineSlots.filter((s) => s.taken).length;
    const remaining = Math.max(0, total - taken);
    const pct = total > 0 ? Math.round((taken / total) * 100) : 0;

    let moodTitle = "يوم جديد بصحة أفضل ☀️";
    let moodSub = "أضف جرعاتك وابدأ روتينك الصحي بسهولة";
    if (total > 0 && pct === 100) {
      moodTitle = "أحسنت! أتممت كل جرعاتك اليوم 🎉";
      moodSub = "التزامك اليومي رائع — صحتك أولاً دائماً";
    } else if (total > 0 && pct >= 50) {
      moodTitle = "ممتاز! أنت في منتصف الطريق 💪";
      moodSub = `تبقّى لك ${remaining} ${remaining === 1 ? "جرعة واحدة" : "جرعات"} فقط اليوم`;
    } else if (total > 0 && taken > 0) {
      moodTitle = "بداية رائعة اليوم ✨";
      moodSub = `أخذت ${taken} من ${total} — كمّل باقي مواعيدك`;
    } else if (total > 0) {
      moodTitle = "جدولك الصحي جاهز اليوم 🌿";
      moodSub = `لديك ${total} ${total === 1 ? "جرعة مجدولة" : "جرعات مجدولة"} — بالتوفيق!`;
    }

    return { total, taken, remaining, pct, moodTitle, moodSub };
  }, [timelineSlots]);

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
        <View style={{ flex: 1 }}>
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
              numberOfLines={1}
            >
              {googleProviderToken
                ? "متصل بتقويم جوجل ✓"
                : "التنبيه المحلي مفعّل · اربط جوجل من حسابي"}
            </Text>
          </View>
        </View>

        <Pressable
          onPress={() => router.push("/add-medication")}
          style={({ pressed }) => [
            styles.addBtn,
            { backgroundColor: colors.primary, opacity: pressed ? 0.9 : 1 },
          ]}
        >
          <Plus size={18} color={colors.onPrimary} />
          <Text style={[styles.addBtnText, { color: colors.onPrimary }]}>دواء جديد</Text>
        </Pressable>
      </View>

      {/* 7-Day Calendar Strip */}
      <View>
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
                    backgroundColor: active
                      ? isDark
                        ? "#2E7D52"
                        : "#1E4635"
                      : colors.card,
                    borderColor: active
                      ? isDark
                        ? "#6EE7B7"
                        : "#1E4635"
                      : d.isToday
                        ? colors.emerald
                        : colors.outline,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.dayLabel,
                    { color: active ? "#DDF5E5" : colors.onSurfaceVariant },
                  ]}
                >
                  {d.isToday ? "اليوم" : d.label}
                </Text>
                <Text
                  style={[
                    styles.dayNum,
                    { color: active ? "#FFFFFF" : colors.onSurface },
                  ]}
                >
                  {d.dayNum}
                </Text>
                {d.isToday ? (
                  <View
                    style={[
                      styles.todayDot,
                      { backgroundColor: active ? "#6EE7B7" : colors.emerald },
                    ]}
                  />
                ) : null}
              </Pressable>
            );
          })}
        </ScrollView>
      </View>

      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* Joyful Progress Celebration Hero Card */}
        {timelineSlots.length > 0 ? (
          <View
            style={[
              styles.progressHero,
              {
                backgroundColor:
                  stats.pct === 100
                    ? isDark
                      ? "#1D4D37"
                      : "#1E6F46"
                    : isDark
                      ? "#223F30"
                      : "#1E4635",
              },
            ]}
          >
            <View style={styles.heroTopRow}>
              <View style={{ flex: 1, gap: 3 }}>
                <View style={styles.heroBadge}>
                  <Sparkles size={13} color="#A7F3D0" />
                  <Text style={styles.heroBadgeText}>متابعة التزامك اليومي</Text>
                </View>
                <Text style={styles.heroMoodTitle}>{stats.moodTitle}</Text>
                <Text style={styles.heroMoodSub}>{stats.moodSub}</Text>
              </View>

              <View style={styles.pctCircle}>
                <Text style={styles.pctValue}>{stats.pct}%</Text>
                <Text style={styles.pctLabel}>إنجاز</Text>
              </View>
            </View>

            {/* Progress Bar */}
            <View style={styles.barTrack}>
              <View style={[styles.barFill, { width: `${Math.max(stats.pct, 4)}%` }]} />
            </View>

            {/* Quick Stat Pills */}
            <View style={styles.statPillsRow}>
              <View style={styles.statPill}>
                <CheckCircle2 size={14} color="#6EE7B7" />
                <Text style={styles.statPillText}>تم أخذها: {stats.taken}</Text>
              </View>
              <View style={styles.statPill}>
                <Clock size={14} color="#FDE68A" />
                <Text style={styles.statPillText}>متبقي: {stats.remaining}</Text>
              </View>
              <View style={styles.statPill}>
                <Pill size={14} color="#BAE6FD" />
                <Text style={styles.statPillText}>أدويتك: {medications.length}</Text>
              </View>
            </View>
          </View>
        ) : null}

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
            <View style={[styles.emptyHalo, { backgroundColor: colors.emeraldTint }]}>
              <View style={[styles.emptyIconCircle, { backgroundColor: colors.primary }]}>
                <Pill size={30} color={colors.onPrimary} />
              </View>
            </View>
            <Text style={[styles.emptyTitle, { color: colors.onSurface }]}>
              ابدأ جدولك الصحي بكل سهولة ✨
            </Text>
            <Text style={[styles.emptySub, { color: colors.onSurfaceVariant }]}>
              أضف أدويتك عشان نفكّرك بكل جرعة في ميعادها على الموبايل وتقويم جوجل، ونفحص التداخلات والحساسيات تلقائياً.
            </Text>
            <Pressable
              onPress={() => router.push("/add-medication")}
              style={({ pressed }) => [
                styles.emptyCta,
                { backgroundColor: colors.primary, opacity: pressed ? 0.9 : 1 },
              ]}
            >
              <Plus size={18} color={colors.onPrimary} />
              <Text style={[styles.addBtnText, { color: colors.onPrimary }]}>
                إضافة أول دواء الآن
              </Text>
            </Pressable>
          </View>
        ) : (
          timelineSlots.map((slot) => {
            const period = getTimePeriodStyle(slot.minutes, isDark);
            const PeriodIcon = period.icon;
            const stripeColor = slot.taken ? colors.emerald : period.accent;

            return (
              <View
                key={slot.key}
                style={[
                  styles.doseCard,
                  {
                    backgroundColor: slot.taken
                      ? isDark
                        ? "#1A3326"
                        : "#F3FBF6"
                      : colors.card,
                    borderColor: slot.taken ? colors.emerald : colors.outline,
                  },
                ]}
              >
                {/* Colored Vertical Accent Stripe */}
                <View style={[styles.accentStripe, { backgroundColor: stripeColor }]} />

                <View style={styles.doseBody}>
                  <View style={styles.doseTop}>
                    <View style={styles.doseBadges}>
                      <View style={[styles.timeTag, { backgroundColor: period.tint }]}>
                        <PeriodIcon size={13} color={period.accent} />
                        <Text
                          style={[styles.timeTagText, { color: period.accent }]}
                          numberOfLines={1}
                          textBreakStrategy="simple"
                        >
                          {`${period.label} · ${formatTime12hAr(slot.time)}`}
                        </Text>
                      </View>
                      {slot.taken ? (
                        <View style={[styles.doneTag, { backgroundColor: colors.emeraldTint }]}>
                          <Check size={12} color={colors.emerald} />
                          <Text style={[styles.doneTagText, { color: colors.emerald }]}>
                            مكتملة
                          </Text>
                        </View>
                      ) : null}
                    </View>

                    <Pressable
                      onPress={() =>
                        confirmDelete(
                          slot.med.id,
                          slot.med.drug_name_ar || slot.med.drug_name_en
                        )
                      }
                      hitSlop={10}
                      style={[styles.trashBtn, { backgroundColor: colors.surface }]}
                    >
                      <Trash2 size={15} color={colors.onSurfaceVariant} />
                    </Pressable>
                  </View>

                  <Pressable
                    onPress={() =>
                      slot.med.drug_id ? router.push(`/drugs/${slot.med.drug_id}`) : undefined
                    }
                    style={styles.medRow}
                  >
                    <View
                      style={[
                        styles.medThumb,
                        { backgroundColor: period.tint, borderColor: colors.outline },
                      ]}
                    >
                      {slot.med.image_url ? (
                        <Image
                          source={{ uri: slot.med.image_url }}
                          style={styles.medImg}
                          resizeMode="contain"
                        />
                      ) : (
                        <Pill size={22} color={period.accent} />
                      )}
                    </View>
                    <View style={{ flex: 1, gap: 2 }}>
                      <Text
                        style={[styles.medName, { color: colors.onSurface }]}
                        numberOfLines={1}
                      >
                        {slot.med.drug_name_ar || slot.med.drug_name_en}
                      </Text>
                      <Text
                        style={[styles.medSub, { color: colors.onSurfaceVariant }]}
                        numberOfLines={2}
                      >
                        {slot.med.dose_instruction || "جرعة واحدة"} ·{" "}
                        {MEAL_AR[slot.med.meal_relation]}
                        {slot.med.sync_google_calendar ? " · تقويم جوجل 🔔" : ""}
                      </Text>
                    </View>
                  </Pressable>

                  <Pressable
                    onPress={() => logDose(slot.med.id, slot.scheduledIso, "taken")}
                    disabled={slot.taken}
                    style={({ pressed }) => [
                      styles.checkBtn,
                      {
                        backgroundColor: slot.taken
                          ? colors.emeraldTint
                          : colors.emerald,
                        opacity: pressed ? 0.9 : 1,
                      },
                    ]}
                  >
                    <Check
                      size={16}
                      color={slot.taken ? colors.emerald : "#FFFFFF"}
                    />
                    <Text
                      style={[
                        styles.checkBtnText,
                        { color: slot.taken ? colors.emerald : "#FFFFFF" },
                      ]}
                    >
                      {slot.taken ? "تم أخذ الجرعة بنجاح ✓" : "أخذت الجرعة الآن"}
                    </Text>
                  </Pressable>
                </View>
              </View>
            );
          })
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
    gap: SPACING.md,
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.md,
    paddingBottom: SPACING.sm,
  },
  title: { fontFamily: FONTS.arExtraBold, fontSize: 23, textAlign: "left" },
  syncRow: { flexDirection: "row", alignItems: "center", gap: 5, marginTop: 2 },
  syncText: { fontFamily: FONTS.arSemiBold, fontSize: 11.5 },
  addBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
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
    width: 58,
    height: 70,
    borderRadius: RADII.lg,
    borderWidth: 1.2,
    alignItems: "center",
    justifyContent: "center",
    gap: 2,
  },
  dayLabel: { fontFamily: FONTS.arSemiBold, fontSize: 11 },
  dayNum: { fontFamily: FONTS.enBold, fontSize: 16 },
  todayDot: { width: 5, height: 5, borderRadius: 2.5, marginTop: 1 },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.sm,
    paddingBottom: 98,
    gap: SPACING.md,
  },
  progressHero: {
    borderRadius: RADII.card,
    padding: SPACING.xl,
    gap: SPACING.md,
  },
  heroTopRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
  },
  heroBadge: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    alignSelf: "flex-start",
    backgroundColor: "rgba(255,255,255,0.14)",
    paddingHorizontal: 10,
    paddingVertical: 3,
    borderRadius: RADII.full,
  },
  heroBadgeText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 11,
    color: "#E2F7EB",
  },
  heroMoodTitle: {
    fontFamily: FONTS.arExtraBold,
    fontSize: 16.5,
    lineHeight: 24,
    color: "#FFFFFF",
    textAlign: "left",
    marginTop: 2,
  },
  heroMoodSub: {
    fontFamily: FONTS.arRegular,
    fontSize: 12.5,
    color: "#D5EADF",
    textAlign: "left",
  },
  pctCircle: {
    width: 66,
    height: 66,
    borderRadius: 33,
    backgroundColor: "rgba(255,255,255,0.15)",
    borderWidth: 2,
    borderColor: "#6EE7B7",
    alignItems: "center",
    justifyContent: "center",
  },
  pctValue: {
    fontFamily: FONTS.enBold,
    fontSize: 17,
    color: "#FFFFFF",
  },
  pctLabel: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 10,
    color: "#C6F3DA",
  },
  barTrack: {
    height: 8,
    borderRadius: RADII.full,
    backgroundColor: "rgba(255,255,255,0.18)",
    overflow: "hidden",
  },
  barFill: {
    height: "100%",
    borderRadius: RADII.full,
    backgroundColor: "#6EE7B7",
  },
  statPillsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  statPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: "rgba(255,255,255,0.12)",
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.full,
  },
  statPillText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 11.5,
    color: "#FFFFFF",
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
    marginTop: SPACING.sm,
  },
  emptyHalo: {
    width: 88,
    height: 88,
    borderRadius: 44,
    alignItems: "center",
    justifyContent: "center",
  },
  emptyIconCircle: {
    width: 62,
    height: 62,
    borderRadius: 31,
    alignItems: "center",
    justifyContent: "center",
  },
  emptyTitle: { fontFamily: FONTS.arExtraBold, fontSize: 18, textAlign: "center" },
  emptySub: { fontFamily: FONTS.arRegular, fontSize: 13.5, lineHeight: 22, textAlign: "center" },
  emptyCta: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 22,
    paddingVertical: 13,
    borderRadius: RADII.full,
    marginTop: 4,
  },
  doseCard: {
    flexDirection: "row",
    borderWidth: 1,
    borderRadius: RADII.card,
    overflow: "hidden",
  },
  accentStripe: {
    width: 5,
  },
  doseBody: {
    flex: 1,
    padding: SPACING.lg,
    gap: SPACING.md,
  },
  doseTop: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  doseBadges: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    flexWrap: "wrap",
    flex: 1,
  },
  timeTag: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADII.full,
  },
  timeTagText: {
    fontFamily: FONTS.arBold,
    fontSize: 11.5,
    lineHeight: 16,
    includeFontPadding: false,
  },
  doneTag: {
    flexDirection: "row",
    alignItems: "center",
    gap: 3,
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: RADII.full,
  },
  doneTagText: {
    fontFamily: FONTS.arBold,
    fontSize: 11,
    lineHeight: 15,
    includeFontPadding: false,
  },
  trashBtn: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: "center",
    justifyContent: "center",
  },
  medRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
  },
  medThumb: {
    width: 50,
    height: 50,
    borderRadius: 15,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  medImg: {
    width: 42,
    height: 42,
  },
  medName: { fontFamily: FONTS.arBold, fontSize: 16, textAlign: "left" },
  medSub: { fontFamily: FONTS.arRegular, fontSize: 12.5, lineHeight: 19, textAlign: "left" },
  checkBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    minHeight: 44,
    borderRadius: RADII.input,
  },
  checkBtnText: { fontFamily: FONTS.arBold, fontSize: 13.5 },
});
