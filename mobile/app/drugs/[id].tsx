import React, { useMemo, useState } from "react";
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  AlertTriangle,
  ArrowRight,
  CalendarPlus,
  ChevronDown,
  ChevronUp,
  GitCompareArrows,
  Pill,
  ShieldAlert,
} from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import { DisclaimerBanner } from "../../src/components/DisclaimerBanner";
import { useMedications } from "../../src/context/MedicationsContext";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";
import {
  FLAG_TITLE_AR,
  formatFormAr,
  formatPriceEgp,
  RELEASE_AR,
} from "../../src/utils/drugDisplay";

export default function DrugDetailsScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams<{ id: string }>();
  const drugId = Number(id);
  const { colors } = useTheme();
  const { profile } = useMedications();

  const [imgFailed, setImgFailed] = useState(false);
  const [openSection, setOpenSection] = useState<string | null>("overview");
  const [showEnPharm, setShowEnPharm] = useState(false);

  const { data: altData, isLoading, error } = useQuery({
    queryKey: ["drug-alternatives-full", drugId],
    queryFn: () => dawaiApi.getAlternatives(drugId),
    enabled: Number.isFinite(drugId) && drugId > 0,
  });

  const drug = altData?.drug;
  const safetyFlags = altData?.safety_flags ?? [];
  const totalAlts =
    (altData?.equivalents.length ?? 0) +
    (altData?.related_options.length ?? 0) +
    (altData?.therapeutic_alternatives.length ?? 0);

  const allergyMatch = useMemo(() => {
    if (!drug || profile.allergies.length === 0) return null;
    const lowerIngs = drug.active_ingredients.map((x) => x.toLowerCase());
    const lowerAll = `${drug.name_en} ${drug.name_ar ?? ""} ${lowerIngs.join(" ")}`.toLowerCase();
    return (
      profile.allergies.find((a) => a.trim() && lowerAll.includes(a.trim().toLowerCase())) ??
      null
    );
  }, [drug, profile.allergies]);

  const leafletSections = useMemo(() => {
    if (!drug) return [];
    const list = [
      { key: "overview", title: "نظرة عامة", body: drug.overview_ar || drug.usage_ar },
      { key: "ingredients", title: "المواد الفعالة والمكونات", body: drug.ingredients_ar },
      { key: "dosage", title: "الجرعة وطريقة الاستخدام", body: drug.dosage_ar },
      { key: "side_effects", title: "الأعراض الجانبية", body: drug.side_effects_ar },
      { key: "contraindications", title: "موانع الاستخدام", body: drug.contraindications_ar },
      { key: "warnings", title: "التحذيرات والاحتياطات", body: drug.warnings_ar },
    ];
    return list.filter((s) => Boolean(s.body && s.body.trim()));
  }, [drug]);

  if (isLoading) {
    return (
      <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]}>
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
        </View>
      </SafeAreaView>
    );
  }

  if (error || !drug) {
    return (
      <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]}>
        <View style={styles.center}>
          <Text style={[styles.notFoundTitle, { color: colors.onSurface }]}>
            لم نجد هذا الدواء
          </Text>
          <Text style={[styles.notFoundSub, { color: colors.onSurfaceVariant }]}>
            تأكد من الرابط أو جرّب البحث باسم الدواء أو المادة الفعالة.
          </Text>
          <Pressable
            onPress={() => router.replace("/(tabs)/search")}
            style={[styles.primaryBtn, { backgroundColor: colors.primary, paddingHorizontal: 24 }]}
          >
            <Text style={[styles.primaryBtnText, { color: colors.onPrimary }]}>
              العودة للبحث
            </Text>
          </Pressable>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      {/* Header */}
      <View style={styles.header}>
        <Pressable
          onPress={() => router.back()}
          style={[styles.backBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
        >
          <ArrowRight size={20} color={colors.onSurface} />
        </Pressable>
        <Text style={[styles.headerTitle, { color: colors.onSurface }]} numberOfLines={1}>
          تفاصيل الدواء
        </Text>
      </View>

      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* Hero Card */}
        <View style={[styles.heroCard, { backgroundColor: colors.card, borderColor: colors.outline }]}>
          <View style={[styles.heroImgBox, { backgroundColor: colors.surfaceLow }]}>
            {drug.image_url && !imgFailed ? (
              <Image
                source={{ uri: drug.image_url }}
                style={styles.heroImg}
                resizeMode="contain"
                onError={() => setImgFailed(true)}
              />
            ) : (
              <Pill size={46} color={colors.sageAccent} />
            )}
          </View>

          <Text style={[styles.nameAr, { color: colors.onSurface }]}>
            {drug.name_ar?.trim() || drug.name_en}
          </Text>
          <Text style={[styles.nameEn, { color: colors.onSurfaceVariant }]}>
            {drug.name_en}
          </Text>

          <View style={styles.chipsWrap}>
            {drug.category_name_ar ? (
              <View style={[styles.chip, { backgroundColor: colors.surfaceLow }]}>
                <Text style={[styles.chipTextAr, { color: colors.primary }]}>
                  {drug.category_name_ar}
                </Text>
              </View>
            ) : null}
            <View style={[styles.chip, { backgroundColor: colors.surfaceLow }]}>
              <Text style={[styles.chipTextAr, { color: colors.onSurface }]}>
                {formatFormAr(drug.dosage_form)} · {RELEASE_AR[drug.release_type]}
              </Text>
            </View>
            {drug.strength_display && !drug.strength_display.includes("غير مسجل") ? (
              <View style={[styles.chip, { backgroundColor: colors.surfaceLow }]}>
                <Text style={[styles.chipTextEn, { color: colors.primary }]}>
                  {drug.strength_display}
                </Text>
              </View>
            ) : null}
          </View>

          {drug.manufacturer ? (
            <Text style={[styles.manuf, { color: colors.onSurfaceVariant }]}>
              الشركة المصنعة: {drug.manufacturer}
            </Text>
          ) : null}
        </View>

        {/* Price Summary Card */}
        <View style={[styles.priceCard, { backgroundColor: colors.surfaceLow, borderColor: colors.outline }]}>
          <View style={styles.priceRow}>
            <View>
              <Text style={[styles.priceLabel, { color: colors.onSurfaceVariant }]}>
                السعر الرسمي المسجل
              </Text>
              <Text style={[styles.priceValue, { color: colors.primary }]}>
                {formatPriceEgp(drug.price_egp)}
              </Text>
            </View>
            <View style={{ alignItems: "flex-end", gap: 4 }}>
              {drug.pack_size_display ? (
                <Text style={[styles.packText, { color: colors.onSurface }]}>
                  {drug.pack_size_display}
                </Text>
              ) : null}
              {drug.unit_price_egp ? (
                <Text style={[styles.unitText, { color: colors.onSurfaceVariant }]}>
                  سعر الوحدة: {drug.unit_price_egp.toFixed(2)} ج.م
                </Text>
              ) : null}
              {drug.price_updated_at ? (
                <Text style={[styles.unitText, { color: colors.onSurfaceVariant }]}>
                  آخر تحديث: {drug.price_updated_at}
                </Text>
              ) : null}
            </View>
          </View>
          {drug.price_stale ? (
            <Text style={[styles.staleNote, { color: colors.amber }]}>
              ⚠ قد يكون هذا السعر قديماً — يُرجى التأكد من السعر النهائي بالصيدلية.
            </Text>
          ) : null}
        </View>

        {/* Personal Allergy Alert */}
        {allergyMatch ? (
          <View style={[styles.alertCard, { backgroundColor: colors.coralTint, borderColor: colors.coral }]}>
            <AlertTriangle size={20} color={colors.coral} />
            <View style={{ flex: 1 }}>
              <Text style={[styles.alertTitle, { color: colors.coral }]}>
                تنبيه حساسية مسجلة ({allergyMatch})
              </Text>
              <Text style={[styles.alertBody, { color: colors.onSurface }]}>
                هذا الدواء قد يتعارض مع الحساسية المسجلة في ملفك الطبي. راجع الطبيب أو الصيدلي فوراً قبل الاستخدام.
              </Text>
            </View>
          </View>
        ) : null}

        {/* Safety Flags */}
        {safetyFlags.map((flag, idx) => {
          const isHigh = flag.type === "DO_NOT_CRUSH" || flag.type === "NTI";
          return (
            <View
              key={`${flag.type}-${idx}`}
              style={[
                styles.alertCard,
                {
                  backgroundColor: isHigh ? colors.coralTint : colors.amberTint,
                  borderColor: isHigh ? colors.coral : colors.amber,
                },
              ]}
            >
              <ShieldAlert size={20} color={isHigh ? colors.coral : colors.amber} />
              <View style={{ flex: 1 }}>
                <Text
                  style={[
                    styles.alertTitle,
                    { color: isHigh ? colors.coral : colors.amber },
                  ]}
                >
                  {FLAG_TITLE_AR[flag.type]}
                </Text>
                <Text style={[styles.alertBody, { color: colors.onSurface }]}>
                  {flag.message_ar}
                </Text>
              </View>
            </View>
          );
        })}

        {/* Primary Action Buttons */}
        <View style={styles.actionsRow}>
          <Pressable
            onPress={() => router.push(`/drugs/${drug.id}/alternatives`)}
            style={[styles.primaryBtn, { backgroundColor: colors.primary, flex: 1 }]}
          >
            <GitCompareArrows size={18} color={colors.onPrimary} />
            <Text style={[styles.primaryBtnText, { color: colors.onPrimary }]}>
              البدائل والمثائل ({totalAlts})
            </Text>
          </Pressable>

          <Pressable
            onPress={() =>
              router.push({
                pathname: "/add-medication",
                params: {
                  drugId: String(drug.id),
                  nameAr: drug.name_ar ?? "",
                  nameEn: drug.name_en,
                  strength: drug.strength_display ?? "",
                  form: drug.dosage_form ?? "",
                  imageUrl: drug.image_url ?? "",
                  ingredients: JSON.stringify(drug.active_ingredients),
                },
              })
            }
            style={[
              styles.outlineBtn,
              {
                backgroundColor: colors.card,
                borderColor: colors.primary,
                flex: 1,
              },
            ]}
          >
            <CalendarPlus size={18} color={colors.primary} />
            <Text style={[styles.outlineBtnText, { color: colors.primary }]}>
              أضف لأدويتي
            </Text>
          </Pressable>
        </View>

        {/* 6-Section Arabic Clinical Leaflet */}
        {leafletSections.length > 0 ? (
          <View style={styles.leafletWrap}>
            <Text style={[styles.sectionTitle, { color: colors.onSurface }]}>
              النشرة الطبية المبسطة
            </Text>
            {leafletSections.map((sec) => {
              const isOpen = openSection === sec.key;
              return (
                <View
                  key={sec.key}
                  style={[
                    styles.accordion,
                    { backgroundColor: colors.card, borderColor: colors.outline },
                  ]}
                >
                  <Pressable
                    onPress={() => setOpenSection(isOpen ? null : sec.key)}
                    style={styles.accHeader}
                  >
                    <Text style={[styles.accTitle, { color: colors.onSurface }]}>
                      {sec.title}
                    </Text>
                    {isOpen ? (
                      <ChevronUp size={18} color={colors.primary} />
                    ) : (
                      <ChevronDown size={18} color={colors.onSurfaceVariant} />
                    )}
                  </Pressable>
                  {isOpen ? (
                    <Text style={[styles.accBody, { color: colors.onSurfaceVariant }]}>
                      {sec.body}
                    </Text>
                  ) : null}
                </View>
              );
            })}
          </View>
        ) : null}

        {/* Collapsible English Pharmacology */}
        {drug.pharmacology_en && drug.pharmacology_en.trim() ? (
          <View
            style={[
              styles.accordion,
              { backgroundColor: colors.card, borderColor: colors.outline },
            ]}
          >
            <Pressable
              onPress={() => setShowEnPharm((v) => !v)}
              style={styles.accHeader}
            >
              <Text style={[styles.accTitle, { color: colors.onSurface }]}>
                معلومة علمية (English)
              </Text>
              {showEnPharm ? (
                <ChevronUp size={18} color={colors.primary} />
              ) : (
                <ChevronDown size={18} color={colors.onSurfaceVariant} />
              )}
            </Pressable>
            {showEnPharm ? (
              <Text
                style={[
                  styles.accBody,
                  {
                    color: colors.onSurfaceVariant,
                    fontFamily: FONTS.enRegular,
                    writingDirection: "ltr",
                    textAlign: "left",
                  },
                ]}
              >
                {drug.pharmacology_en}
              </Text>
            ) : null}
          </View>
        ) : null}

        <DisclaimerBanner />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  center: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 32,
    gap: SPACING.md,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
    paddingHorizontal: SPACING.xxl,
    paddingVertical: SPACING.md,
  },
  backBtn: {
    width: 42,
    height: 42,
    borderRadius: 21,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  headerTitle: { fontFamily: FONTS.arExtraBold, fontSize: 19, flex: 1, textAlign: "left" },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingBottom: 36,
    gap: SPACING.lg,
  },
  heroCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.xl,
    alignItems: "center",
    gap: SPACING.sm,
  },
  heroImgBox: {
    width: 148,
    height: 148,
    borderRadius: RADII.lg,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 4,
  },
  heroImg: { width: 132, height: 132 },
  nameAr: { fontFamily: FONTS.arExtraBold, fontSize: 21, textAlign: "center" },
  nameEn: {
    fontFamily: FONTS.enSemiBold,
    fontSize: 13,
    writingDirection: "ltr",
    textAlign: "center",
  },
  chipsWrap: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "center",
    gap: 6,
    marginTop: 6,
  },
  chip: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.full,
  },
  chipTextAr: { fontFamily: FONTS.arSemiBold, fontSize: 12 },
  chipTextEn: { fontFamily: FONTS.enSemiBold, fontSize: 12, writingDirection: "ltr" },
  manuf: { fontFamily: FONTS.arRegular, fontSize: 12, marginTop: 4, textAlign: "center" },
  priceCard: {
    borderWidth: 1,
    borderRadius: RADII.lg,
    padding: SPACING.lg,
    gap: SPACING.sm,
  },
  priceRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: SPACING.sm,
  },
  priceLabel: { fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  priceValue: { fontFamily: FONTS.arExtraBold, fontSize: 24, textAlign: "left" },
  packText: { fontFamily: FONTS.arBold, fontSize: 13 },
  unitText: { fontFamily: FONTS.arRegular, fontSize: 11 },
  staleNote: { fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  alertCard: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: SPACING.md,
    borderWidth: 1,
    borderRadius: RADII.lg,
    padding: SPACING.md,
  },
  alertTitle: { fontFamily: FONTS.arBold, fontSize: 14, textAlign: "left" },
  alertBody: { fontFamily: FONTS.arRegular, fontSize: 13, lineHeight: 21, textAlign: "left" },
  actionsRow: { flexDirection: "row", gap: SPACING.md },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    minHeight: 50,
    borderRadius: RADII.input,
  },
  primaryBtnText: { fontFamily: FONTS.arBold, fontSize: 14 },
  outlineBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    minHeight: 50,
    borderRadius: RADII.input,
    borderWidth: 1.5,
  },
  outlineBtnText: { fontFamily: FONTS.arBold, fontSize: 14 },
  leafletWrap: { gap: SPACING.sm },
  sectionTitle: { fontFamily: FONTS.arBold, fontSize: 17, textAlign: "left" },
  accordion: {
    borderWidth: 1,
    borderRadius: RADII.lg,
    overflow: "hidden",
  },
  accHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    minHeight: 50,
  },
  accTitle: { fontFamily: FONTS.arBold, fontSize: 14 },
  accBody: {
    fontFamily: FONTS.arRegular,
    fontSize: 14,
    lineHeight: 24,
    paddingHorizontal: SPACING.lg,
    paddingBottom: SPACING.lg,
    textAlign: "left",
  },
  notFoundTitle: { fontFamily: FONTS.arExtraBold, fontSize: 20 },
  notFoundSub: { fontFamily: FONTS.arRegular, fontSize: 14, textAlign: "center" },
});
