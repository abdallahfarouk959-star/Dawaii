import React, { useMemo } from "react";
import {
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
  CalendarCheck,
  Camera,
  Check,
  ChevronLeft,
  Clock,
  LayoutGrid,
  MapPin,
  MessageCircleHeart,
  Moon,
  Plus,
  ScanBarcode,
  Search,
  ShieldAlert,
  Sun,
} from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import { DawaiLogoMark } from "../../src/components/DawaiLogoMark";
import { useAuth } from "../../src/context/AuthContext";
import { useMedications } from "../../src/context/MedicationsContext";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";
import { getCategoryVisual } from "../../src/utils/categoryVisuals";
import { formatCairoDate, formatTime12hAr, MEAL_AR } from "../../src/utils/drugDisplay";

const POPULAR_SEARCHES = [
  "Panadol",
  "Augmentin",
  "Concor",
  "Cataflam",
  "Voltaren",
  "Congestal",
  "Antinal",
];

export default function HomeScreen() {
  const router = useRouter();
  const { colors, isDark, toggleTheme } = useTheme();
  const { displayName, googleProviderToken } = useAuth();
  const { medications, doseLogs, logDose } = useMedications();
  const { data: categories } = useQuery({
    queryKey: ["categories"],
    queryFn: () => dawaiApi.getCategories(),
  });

  const nextDose = useMemo(() => {
    const todayStr = formatCairoDate();
    const nowMin = new Date().getHours() * 60 + new Date().getMinutes();

    const slots: {
      med: (typeof medications)[number];
      time: string;
      minutes: number;
      scheduledIso: string;
      taken: boolean;
    }[] = [];

    for (const med of medications) {
      for (const hhmm of med.dose_times) {
        const [h, m] = hhmm.split(":").map((n) => Number(n) || 0);
        const scheduledIso = `${todayStr}T${hhmm}:00`;
        const taken = doseLogs.some(
          (l) =>
            l.medication_id === med.id &&
            l.scheduled_for.startsWith(scheduledIso) &&
            l.status === "taken"
        );
        slots.push({ med, time: hhmm, minutes: h * 60 + m, scheduledIso, taken });
      }
    }

    slots.sort((a, b) => a.minutes - b.minutes);
    return (
      slots.find((s) => !s.taken && s.minutes >= nowMin) ??
      slots.find((s) => !s.taken) ??
      slots[0] ??
      null
    );
  }, [medications, doseLogs]);

  const greeting = useMemo(() => {
    const hour = new Date().getHours();
    return hour < 12 ? "صباح الخير" : "مساء الخير";
  }, []);

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      <ScrollView
        contentContainerStyle={styles.scroll}
        showsVerticalScrollIndicator={false}
      >
        {/* Header */}
        <View style={styles.header}>
          <View style={styles.headerRight}>
            <View
              style={[
                styles.logoBadge,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <DawaiLogoMark size={30} dark={isDark} />
            </View>
            <View>
              <Text style={[styles.greetingSub, { color: colors.onSurfaceVariant }]}>
                {greeting}،
              </Text>
              <Text style={[styles.greetingName, { color: colors.onSurface }]}>
                {displayName}
              </Text>
            </View>
          </View>

          <Pressable
            onPress={toggleTheme}
            accessibilityLabel="تغيير المظهر"
            style={[
              styles.iconBtn,
              { backgroundColor: colors.card, borderColor: colors.outline },
            ]}
          >
            {isDark ? (
              <Sun size={20} color={colors.primary} />
            ) : (
              <Moon size={20} color={colors.primary} />
            )}
          </Pressable>
        </View>

        {/* Search Pill */}
        <View
          style={[
            styles.searchPill,
            { backgroundColor: colors.card, borderColor: colors.outline },
          ]}
        >
          <Pressable
            onPress={() => router.push("/(tabs)/search")}
            style={styles.searchTouch}
          >
            <Search size={20} color={colors.onSurfaceVariant} />
            <Text style={[styles.searchPlaceholder, { color: colors.onSurfaceVariant }]}>
              ابحث باسم الدواء أو المادة الفعالة...
            </Text>
          </Pressable>
          <Pressable
            onPress={() => router.push("/scan-barcode")}
            style={[styles.barcodeBtn, { backgroundColor: colors.surfaceLow }]}
            accessibilityLabel="مسح الباركود"
          >
            <ScanBarcode size={20} color={colors.primary} />
          </Pressable>
        </View>

        {/* Next Dose Card */}
        {nextDose ? (
          <View
            style={[
              styles.nextDoseCard,
              { backgroundColor: isDark ? "#234031" : "#2F4D3C" },
            ]}
          >
            <View style={styles.nextDoseTop}>
              <View style={styles.calPill}>
                <CalendarCheck size={14} color="#FFFFFF" />
                <Text style={styles.calPillText}>
                  {googleProviderToken && nextDose.med.sync_google_calendar
                    ? "متصل بتقويم جوجل ✓"
                    : "تنبيه دوائي مفعّل"}
                </Text>
              </View>
              <View style={styles.timePill}>
                <Clock size={13} color="#16281E" />
                <Text style={styles.timePillText}>
                  {formatTime12hAr(nextDose.time)}
                </Text>
              </View>
            </View>

            <Text style={styles.nextDoseLabel}>الجرعة القادمة</Text>
            <Text style={styles.nextDoseTitle} numberOfLines={1}>
              {nextDose.med.drug_name_ar || nextDose.med.drug_name_en}
            </Text>
            <Text style={styles.nextDoseSub} numberOfLines={1}>
              {nextDose.med.dose_instruction || "جرعة واحدة"} ·{" "}
              {MEAL_AR[nextDose.med.meal_relation]}
            </Text>

            <View style={styles.nextDoseActions}>
              <Pressable
                onPress={() =>
                  logDose(nextDose.med.id, nextDose.scheduledIso, "taken")
                }
                disabled={nextDose.taken}
                style={[
                  styles.takeBtn,
                  { backgroundColor: nextDose.taken ? "#4A6657" : "#2E7D52" },
                ]}
              >
                <Check size={16} color="#FFFFFF" />
                <Text style={styles.takeBtnText}>
                  {nextDose.taken ? "تم أخذ الجرعة ✓" : "تم أخذ الجرعة"}
                </Text>
              </Pressable>

              <Pressable
                onPress={() => router.push("/(tabs)/medications")}
                style={styles.viewMedsBtn}
              >
                <Text style={styles.viewMedsText}>كل الجرعات</Text>
              </Pressable>
            </View>
          </View>
        ) : (
          <Pressable
            onPress={() => router.push("/add-medication")}
            style={[
              styles.nextDoseCard,
              { backgroundColor: isDark ? "#234031" : "#2F4D3C" },
            ]}
          >
            <View style={styles.calPill}>
              <CalendarCheck size={14} color="#FFFFFF" />
              <Text style={styles.calPillText}>منبّه الأدوية + تقويم جوجل</Text>
            </View>
            <Text style={[styles.nextDoseTitle, { marginTop: 8 }]}>
              أضف أدويتك وجدول مواعيدها بسهولة
            </Text>
            <Text style={styles.nextDoseSub}>
              تنبيهات يومية على الموبايل + مزامنة تلقائية مع Google Calendar + فحص تداخلات فوري.
            </Text>
            <View style={[styles.takeBtn, { backgroundColor: "#8CA893", alignSelf: "flex-start", marginTop: 12 }]}>
              <Plus size={16} color="#0D1F16" />
              <Text style={[styles.takeBtnText, { color: "#0D1F16" }]}>
                إضافة أول دواء
              </Text>
            </View>
          </Pressable>
        )}

        {/* Ask Dawai AI Chatbot Banner */}
        <Pressable
          onPress={() => router.push("/chat")}
          style={({ pressed }) => [
            styles.chatBanner,
            {
              backgroundColor: colors.card,
              borderColor: colors.outline,
              opacity: pressed ? 0.92 : 1,
            },
          ]}
        >
          <View style={[styles.chatIconCircle, { backgroundColor: colors.primary }]}>
            <MessageCircleHeart size={22} color={colors.onPrimary} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={[styles.actionTitle, { color: colors.onSurface }]}>
              اسأل دوائي (المساعد الذكي)
            </Text>
            <Text style={[styles.actionSub, { color: colors.onSurfaceVariant }]}>
              استفسر عن الأدوية والبدائل والأعراض فوراً
            </Text>
          </View>
          <ChevronLeft size={20} color={colors.primary} />
        </Pressable>

        {/* Quick Actions 2x2 Grid */}
        <Text style={[styles.sectionTitle, { color: colors.onSurface }]}>
          خدمات دوائي السريعة
        </Text>
        <View style={styles.grid}>
          {[
            {
              title: "مسح الروشتة",
              sub: "قراءة أسماء الأدوية",
              icon: Camera,
              route: "/scan-rx" as const,
            },
            {
              title: "فحص التداخلات",
              sub: "بين أدويتك معاً",
              icon: ShieldAlert,
              route: "/interactions" as const,
            },
            {
              title: "أقرب صيدلية",
              sub: "خريطة + 24 ساعة",
              icon: MapPin,
              route: "/(tabs)/pharmacies" as const,
            },
            {
              title: "التصنيفات",
              sub: "16 تصنيف طبي",
              icon: LayoutGrid,
              route: "/categories" as const,
            },
          ].map(({ title, sub, icon: Icon, route }) => (
            <Pressable
              key={title}
              onPress={() => router.push(route)}
              style={({ pressed }) => [
                styles.actionCard,
                {
                  backgroundColor: colors.card,
                  borderColor: colors.outline,
                  opacity: pressed ? 0.9 : 1,
                },
              ]}
            >
              <View style={[styles.actionIconWrap, { backgroundColor: colors.surfaceLow }]}>
                <Icon size={22} color={colors.primary} />
              </View>
              <Text style={[styles.actionTitle, { color: colors.onSurface }]}>
                {title}
              </Text>
              <Text style={[styles.actionSub, { color: colors.onSurfaceVariant }]}>
                {sub}
              </Text>
            </Pressable>
          ))}
        </View>

        {/* Categories Visual Strip */}
        <View style={styles.sectionHeader}>
          <Text style={[styles.sectionTitle, { color: colors.onSurface, marginTop: 0 }]}>
            تصنيفات الأدوية
          </Text>
          <Pressable
            onPress={() => router.push("/categories")}
            style={styles.seeAllBtn}
            hitSlop={8}
          >
            <Text style={[styles.seeAllText, { color: colors.primary }]}>
              عرض الكل ({categories?.length ?? 16})
            </Text>
            <ChevronLeft size={16} color={colors.primary} />
          </Pressable>
        </View>
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.catStrip}
        >
          {(categories ?? []).map((cat) => {
            const visual = getCategoryVisual(cat.slug);
            const Icon = visual.icon;
            const iconColor = isDark ? visual.darkColor : visual.color;
            const iconBg = isDark ? visual.darkBg : visual.lightBg;
            return (
              <Pressable
                key={cat.slug}
                onPress={() =>
                  router.push({
                    pathname: "/categories/[slug]",
                    params: { slug: cat.slug, nameAr: cat.name_ar },
                  })
                }
                style={({ pressed }) => [
                  styles.catChipCard,
                  {
                    backgroundColor: colors.card,
                    borderColor: colors.outline,
                    opacity: pressed ? 0.9 : 1,
                  },
                ]}
              >
                <View style={[styles.catIconWrap, { backgroundColor: iconBg }]}>
                  <Icon size={20} color={iconColor} />
                </View>
                <Text
                  style={[styles.catChipTitle, { color: colors.onSurface }]}
                  numberOfLines={2}
                >
                  {visual.shortLabel}
                </Text>
                <Text style={[styles.catChipCount, { color: colors.onSurfaceVariant }]}>
                  {cat.total_count.toLocaleString()} صنف
                </Text>
              </Pressable>
            );
          })}
        </ScrollView>

        {/* Popular Searches */}
        <Text style={[styles.sectionTitle, { color: colors.onSurface }]}>
          الأكثر بحثاً في مصر
        </Text>
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.popularRow}
        >
          {POPULAR_SEARCHES.map((term) => (
            <Pressable
              key={term}
              onPress={() =>
                router.push({ pathname: "/(tabs)/search", params: { q: term } })
              }
              style={[
                styles.popularChip,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <Text style={[styles.popularText, { color: colors.primary }]}>
                {term}
              </Text>
            </Pressable>
          ))}
        </ScrollView>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.lg,
    paddingBottom: 32,
    gap: SPACING.lg,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  headerRight: { flexDirection: "row", alignItems: "center", gap: SPACING.md },
  logoBadge: {
    width: 48,
    height: 48,
    borderRadius: 24,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  greetingSub: { fontFamily: FONTS.arRegular, fontSize: 13, textAlign: "left" },
  greetingName: { fontFamily: FONTS.arBold, fontSize: 18, textAlign: "left" },
  iconBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  searchPill: {
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: SPACING.md,
    minHeight: 56,
    gap: SPACING.sm,
  },
  searchTouch: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    paddingVertical: 12,
  },
  searchPlaceholder: { fontFamily: FONTS.arRegular, fontSize: 14 },
  barcodeBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: "center",
    justifyContent: "center",
  },
  nextDoseCard: {
    borderRadius: RADII.card,
    padding: SPACING.xl,
    gap: 6,
  },
  nextDoseTop: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginBottom: 6,
  },
  calPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    backgroundColor: "rgba(255,255,255,0.14)",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADII.full,
    alignSelf: "flex-start",
  },
  calPillText: { fontFamily: FONTS.arSemiBold, fontSize: 11, color: "#FFFFFF" },
  timePill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    backgroundColor: "#EAF1E9",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADII.full,
  },
  timePillText: { fontFamily: FONTS.arBold, fontSize: 12, color: "#16281E" },
  nextDoseLabel: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
    color: "#B6CCBD",
    textAlign: "left",
  },
  nextDoseTitle: {
    fontFamily: FONTS.arExtraBold,
    fontSize: 19,
    color: "#FFFFFF",
    textAlign: "left",
  },
  nextDoseSub: {
    fontFamily: FONTS.arRegular,
    fontSize: 13,
    color: "#DCE5DD",
    lineHeight: 20,
    textAlign: "left",
  },
  nextDoseActions: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    marginTop: SPACING.md,
  },
  takeBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: RADII.full,
    minHeight: 42,
  },
  takeBtnText: { fontFamily: FONTS.arBold, fontSize: 13, color: "#FFFFFF" },
  viewMedsBtn: {
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: RADII.full,
    backgroundColor: "rgba(255,255,255,0.14)",
    minHeight: 42,
    justifyContent: "center",
  },
  viewMedsText: { fontFamily: FONTS.arSemiBold, fontSize: 13, color: "#FFFFFF" },
  sectionTitle: {
    fontFamily: FONTS.arBold,
    fontSize: 17,
    textAlign: "left",
    marginTop: 4,
  },
  chatBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
  },
  chatIconCircle: {
    width: 46,
    height: 46,
    borderRadius: 23,
    alignItems: "center",
    justifyContent: "center",
  },
  grid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: SPACING.md,
  },
  actionCard: {
    width: "48%",
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: 6,
  },
  actionIconWrap: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 4,
  },
  actionTitle: { fontFamily: FONTS.arBold, fontSize: 15, textAlign: "left" },
  actionSub: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  sectionHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginTop: 4,
  },
  seeAllBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 2,
  },
  seeAllText: {
    fontFamily: FONTS.arBold,
    fontSize: 13,
  },
  catStrip: {
    gap: SPACING.sm,
    paddingVertical: 2,
  },
  catChipCard: {
    width: 118,
    borderWidth: 1,
    borderRadius: RADII.lg,
    padding: SPACING.md,
    gap: 6,
    alignItems: "flex-start",
  },
  catIconWrap: {
    width: 38,
    height: 38,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  catChipTitle: {
    fontFamily: FONTS.arBold,
    fontSize: 12.5,
    lineHeight: 18,
    textAlign: "left",
  },
  catChipCount: {
    fontFamily: FONTS.arRegular,
    fontSize: 11,
    textAlign: "left",
  },
  popularRow: { gap: SPACING.sm, paddingVertical: 2 },
  popularChip: {
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 16,
    paddingVertical: 10,
  },
  popularText: { fontFamily: FONTS.enSemiBold, fontSize: 13 },
});
