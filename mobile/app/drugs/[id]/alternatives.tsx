import React, { useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { SafeAreaView } from "react-native-safe-area-context";
import { ArrowRight, CheckCircle2, ShieldCheck } from "lucide-react-native";
import { dawaiApi } from "../../../src/api/dawaiClient";
import type { AlternativeItem } from "../../../src/api/types";
import { DisclaimerBanner } from "../../../src/components/DisclaimerBanner";
import { useTheme } from "../../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../../src/theme/tokens";
import {
  formatFormAr,
  formatPriceEgp,
  friendlyInsufficientReasonAr,
} from "../../../src/utils/drugDisplay";

type TabKey = "A" | "BC" | "D";

export default function DrugAlternativesScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams<{ id: string }>();
  const drugId = Number(id);
  const { colors } = useTheme();
  const [tab, setTab] = useState<TabKey>("A");

  const { data, isLoading } = useQuery({
    queryKey: ["drug-alternatives-full", drugId],
    queryFn: () => dawaiApi.getAlternatives(drugId),
    enabled: Number.isFinite(drugId) && drugId > 0,
  });

  if (isLoading || !data) {
    return (
      <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]}>
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
        </View>
      </SafeAreaView>
    );
  }

  const activeList: AlternativeItem[] =
    tab === "A"
      ? data.equivalents
      : tab === "BC"
        ? data.related_options
        : data.therapeutic_alternatives;

  const tabMeta: Record<TabKey, { title: string; count: number; note: string }> = {
    A: {
      title: "مثيل مطابق",
      count: data.equivalents.length,
      note: "نفس المادة الفعالة والتركيز والشكل الصيدلي ونوع الإطلاق — مرتبة من الأرخص.",
    },
    BC: {
      title: "تركيز/شكل آخر",
      count: data.related_options.length,
      note: "نفس المادة الفعالة لكن بتركيز أو شكل مختلف — استشر الصيدلي دائماً.",
    },
    D: {
      title: "بديل علاجي",
      count: data.therapeutic_alternatives.length,
      note: "مادة فعالة مختلفة لنفس الاستخدام الطبي — يتطلب قرار الطبيب المعالج.",
    },
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      <View style={styles.header}>
        <Pressable
          onPress={() => router.back()}
          style={[styles.backBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
        >
          <ArrowRight size={20} color={colors.onSurface} />
        </Pressable>
        <View style={{ flex: 1 }}>
          <Text style={[styles.headerTitle, { color: colors.onSurface }]}>
            البدائل والمثائل
          </Text>
          <Text style={[styles.refText, { color: colors.onSurfaceVariant }]} numberOfLines={1}>
            {data.drug.name_ar || data.drug.name_en} · {formatPriceEgp(data.drug.price_egp)}
          </Text>
        </View>
      </View>

      {/* Segmented Tabs */}
      <View style={styles.tabsRow}>
        {(["A", "BC", "D"] as TabKey[]).map((key) => {
          const active = tab === key;
          return (
            <Pressable
              key={key}
              onPress={() => setTab(key)}
              style={[
                styles.tabBtn,
                {
                  backgroundColor: active ? colors.primary : colors.card,
                  borderColor: active ? colors.primary : colors.outline,
                },
              ]}
            >
              <Text
                style={[
                  styles.tabText,
                  { color: active ? colors.onPrimary : colors.onSurface },
                ]}
              >
                {tabMeta[key].title} ({tabMeta[key].count})
              </Text>
            </Pressable>
          );
        })}
      </View>

      <View style={[styles.noteStrip, { backgroundColor: colors.surfaceLow }]}>
        <ShieldCheck size={16} color={colors.primary} />
        <Text style={[styles.noteText, { color: colors.onSurfaceVariant }]}>
          {tabMeta[tab].note}
        </Text>
      </View>

      <FlatList
        data={activeList}
        keyExtractor={(item) => `${item.match_grade}-${item.id}`}
        contentContainerStyle={styles.list}
        ItemSeparatorComponent={() => <View style={{ height: SPACING.md }} />}
        ListEmptyComponent={
          <View style={[styles.emptyCard, { backgroundColor: colors.card, borderColor: colors.outline }]}>
            <Text style={[styles.emptyTitle, { color: colors.onSurface }]}>
              {data.equivalents_note === "INSUFFICIENT_DATA" && tab === "A"
                ? friendlyInsufficientReasonAr(data.insufficient_reason)
                : "لا توجد خيارات متاحة في هذا القسم حالياً."}
            </Text>
            {tab === "A" && data.related_options.length > 0 ? (
              <Pressable
                onPress={() => setTab("BC")}
                style={[styles.switchTabBtn, { backgroundColor: colors.surfaceLow }]}
              >
                <Text style={[styles.switchTabText, { color: colors.primary }]}>
                  عرض خيارات نفس المادة بتركيز/شكل مختلف ({data.related_options.length})
                </Text>
              </Pressable>
            ) : null}
          </View>
        }
        renderItem={({ item }) => (
          <Pressable
            onPress={() => router.push(`/drugs/${item.id}`)}
            style={[
              styles.altCard,
              { backgroundColor: colors.card, borderColor: colors.outline },
            ]}
          >
            <View style={styles.altTop}>
              <View style={{ flex: 1 }}>
                <Text style={[styles.altNameAr, { color: colors.onSurface }]}>
                  {item.name_ar?.trim() || item.name_en}
                </Text>
                <Text style={[styles.altNameEn, { color: colors.onSurfaceVariant }]}>
                  {item.name_en}
                </Text>
                <Text style={[styles.altMeta, { color: colors.onSurfaceVariant }]}>
                  {formatFormAr(item.dosage_form)}
                  {item.strength_display ? ` · ${item.strength_display}` : ""}
                  {item.manufacturer ? ` · ${item.manufacturer}` : ""}
                </Text>
              </View>
              <View style={[styles.gradeBadge, { backgroundColor: colors.surfaceLow }]}>
                <Text style={[styles.gradeText, { color: colors.primary }]}>
                  {item.match_grade}
                </Text>
              </View>
            </View>

            <View style={[styles.altFooter, { borderTopColor: colors.outline }]}>
              <Text style={[styles.altPrice, { color: colors.primary }]}>
                {formatPriceEgp(item.price_egp)}
              </Text>
              {item.is_cheaper && item.price_difference_pct !== null ? (
                <View style={[styles.saveBadge, { backgroundColor: colors.emeraldTint }]}>
                  <CheckCircle2 size={14} color={colors.emerald} />
                  <Text style={[styles.saveText, { color: colors.emerald }]}>
                    أوفر {Math.abs(Math.round(item.price_difference_pct))}%
                  </Text>
                </View>
              ) : item.price_note === "STALE_PRICE" ? (
                <Text style={[styles.staleSmall, { color: colors.amber }]}>
                  تأكد من السعر بالصيدلية
                </Text>
              ) : null}
            </View>
          </Pressable>
        )}
        ListFooterComponent={
          <View style={{ marginTop: SPACING.lg }}>
            <DisclaimerBanner text={data.disclaimer.message_ar} />
          </View>
        }
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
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
  headerTitle: { fontFamily: FONTS.arExtraBold, fontSize: 19, textAlign: "left" },
  refText: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  tabsRow: {
    flexDirection: "row",
    gap: SPACING.sm,
    paddingHorizontal: SPACING.xxl,
    marginBottom: SPACING.sm,
  },
  tabBtn: {
    flex: 1,
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingVertical: 9,
    alignItems: "center",
    justifyContent: "center",
  },
  tabText: { fontFamily: FONTS.arBold, fontSize: 12 },
  noteStrip: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    marginHorizontal: SPACING.xxl,
    marginBottom: SPACING.md,
    padding: SPACING.md,
    borderRadius: RADII.md,
  },
  noteText: { flex: 1, fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  list: { paddingHorizontal: SPACING.xxl, paddingBottom: 32 },
  emptyCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.xl,
    gap: SPACING.md,
    alignItems: "center",
  },
  emptyTitle: { fontFamily: FONTS.arSemiBold, fontSize: 14, textAlign: "center", lineHeight: 22 },
  switchTabBtn: { paddingHorizontal: 14, paddingVertical: 10, borderRadius: RADII.full },
  switchTabText: { fontFamily: FONTS.arBold, fontSize: 13 },
  altCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: SPACING.md,
  },
  altTop: { flexDirection: "row", gap: SPACING.sm, alignItems: "flex-start" },
  altNameAr: { fontFamily: FONTS.arBold, fontSize: 16, textAlign: "left" },
  altNameEn: {
    fontFamily: FONTS.enSemiBold,
    fontSize: 12,
    writingDirection: "ltr",
    textAlign: "left",
  },
  altMeta: { fontFamily: FONTS.arRegular, fontSize: 12, marginTop: 4, textAlign: "left" },
  gradeBadge: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: "center",
    justifyContent: "center",
  },
  gradeText: { fontFamily: FONTS.enBold, fontSize: 14 },
  altFooter: {
    borderTopWidth: 1,
    paddingTop: SPACING.sm,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  altPrice: { fontFamily: FONTS.arExtraBold, fontSize: 17 },
  saveBadge: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADII.full,
  },
  saveText: { fontFamily: FONTS.arBold, fontSize: 12 },
  staleSmall: { fontFamily: FONTS.arSemiBold, fontSize: 11 },
});
