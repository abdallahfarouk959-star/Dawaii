import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { ScanBarcode, Search, X } from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import type { SearchItem } from "../../src/api/types";
import { DrugCard } from "../../src/components/DrugCard";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";

const FORM_FILTERS = [
  { key: "", label: "الكل" },
  { key: "TABLET", label: "أقراص" },
  { key: "CAPSULE", label: "كبسولات" },
  { key: "SYRUP", label: "شراب" },
  { key: "SUSPENSION", label: "معلق" },
  { key: "INJECTION", label: "حقن" },
  { key: "CREAM", label: "كريم" },
];

export default function SearchScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ q?: string }>();
  const { colors } = useTheme();

  const [query, setQuery] = useState(params.q ?? "");
  const [debouncedQuery, setDebouncedQuery] = useState(params.q ?? "");
  const [dosageForm, setDosageForm] = useState("");
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<SearchItem[]>([]);
  const [didYouMean, setDidYouMean] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (params.q && params.q !== query) {
      setQuery(params.q);
      setDebouncedQuery(params.q);
    }
  }, [params.q]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(query.trim());
      setPage(1);
    }, 220);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    let cancelled = false;
    async function run() {
      if (debouncedQuery.length < 2) {
        setItems([]);
        setDidYouMean(null);
        setHasMore(false);
        setError(null);
        return;
      }
      if (page === 1) setLoading(true);
      else setLoadingMore(true);
      setError(null);

      try {
        const res = await dawaiApi.searchDrugs({
          q: debouncedQuery,
          limit: 20,
          page,
          dosage_form: dosageForm || undefined,
          hide_unavailable: true,
        });
        if (cancelled) return;
        setDidYouMean(res.did_you_mean);
        setHasMore(res.items.length === 20);
        setItems((prev) => (page === 1 ? res.items : [...prev, ...res.items]));
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "تعذر البحث الآن.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
          setLoadingMore(false);
        }
      }
    }
    run();
    return () => {
      cancelled = true;
    };
  }, [debouncedQuery, dosageForm, page]);

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      {/* Top Search Bar */}
      <View style={styles.topArea}>
        <View
          style={[
            styles.searchBar,
            { backgroundColor: colors.card, borderColor: colors.outline },
          ]}
        >
          <Search size={20} color={colors.onSurfaceVariant} />
          <TextInput
            value={query}
            onChangeText={setQuery}
            placeholder="ابحث باسم الدواء أو المادة الفعالة"
            placeholderTextColor={colors.onSurfaceVariant}
            style={[styles.input, { color: colors.onSurface }]}
            returnKeyType="search"
            autoCorrect={false}
          />
          {query.length > 0 ? (
            <Pressable onPress={() => setQuery("")} hitSlop={8}>
              <X size={18} color={colors.onSurfaceVariant} />
            </Pressable>
          ) : null}
          <Pressable
            onPress={() => router.push("/scan-barcode")}
            style={[styles.barcodeBtn, { backgroundColor: colors.surfaceLow }]}
          >
            <ScanBarcode size={19} color={colors.primary} />
          </Pressable>
        </View>

        {/* Dosage Form Filter Chips */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.chipsRow}
        >
          {FORM_FILTERS.map((f) => {
            const active = dosageForm === f.key;
            return (
              <Pressable
                key={f.key || "all"}
                onPress={() => {
                  setDosageForm(f.key);
                  setPage(1);
                }}
                style={[
                  styles.chip,
                  {
                    backgroundColor: active ? colors.primary : colors.card,
                    borderColor: active ? colors.primary : colors.outline,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.chipText,
                    { color: active ? colors.onPrimary : colors.onSurface },
                  ]}
                >
                  {f.label}
                </Text>
              </Pressable>
            );
          })}
        </ScrollView>

        {didYouMean ? (
          <Pressable
            onPress={() => setQuery(didYouMean)}
            style={[styles.dymPill, { backgroundColor: colors.surfaceLow }]}
          >
            <Text style={[styles.dymText, { color: colors.primary }]}>
              هل تقصد: {didYouMean}؟
            </Text>
          </Pressable>
        ) : null}
      </View>

      {/* Results List */}
      {loading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
          <Text style={[styles.hintText, { color: colors.onSurfaceVariant }]}>
            جاري البحث في أكثر من 30,000 دواء...
          </Text>
        </View>
      ) : error ? (
        <View style={styles.center}>
          <Text style={[styles.errText, { color: colors.coral }]}>{error}</Text>
        </View>
      ) : debouncedQuery.length < 2 ? (
        <View style={styles.center}>
          <Search size={44} color={colors.sageAccent} />
          <Text style={[styles.emptyTitle, { color: colors.onSurface }]}>
            ابحث عن أي دواء في السوق المصري
          </Text>
          <Text style={[styles.hintText, { color: colors.onSurfaceVariant }]}>
            اكتب الاسم بالعربي أو الإنجليزي، أو المادة الفعالة، أو امسح باركود العلبة.
          </Text>
        </View>
      ) : items.length === 0 ? (
        <View style={styles.center}>
          <Text style={[styles.emptyTitle, { color: colors.onSurface }]}>
            لم نجد نتائج لـ «{debouncedQuery}»
          </Text>
          <Text style={[styles.hintText, { color: colors.onSurfaceVariant }]}>
            جرّب الاسم الإنجليزي أو المادة الفعالة أو أزل الفلاتر.
          </Text>
        </View>
      ) : (
        <FlatList
          data={items}
          keyExtractor={(item) => String(item.id)}
          contentContainerStyle={[styles.listContent, { paddingBottom: 98 }]}
          initialNumToRender={8}
          maxToRenderPerBatch={8}
          windowSize={7}
          removeClippedSubviews
          keyboardShouldPersistTaps="handled"
          ItemSeparatorComponent={() => <View style={{ height: SPACING.md }} />}
          renderItem={({ item }) => (
            <DrugCard
              drug={item}
              onPress={() => router.push(`/drugs/${item.id}`)}
              onAddPress={() =>
                router.push({
                  pathname: "/add-medication",
                  params: {
                    drugId: String(item.id),
                    nameAr: item.name_ar ?? "",
                    nameEn: item.name_en,
                    strength: item.strength_display ?? "",
                    form: item.dosage_form ?? "",
                    imageUrl: item.image_url ?? "",
                    ingredients: JSON.stringify(item.active_ingredients),
                  },
                })
              }
            />
          )}
          ListFooterComponent={
            hasMore ? (
              <Pressable
                onPress={() => setPage((p) => p + 1)}
                disabled={loadingMore}
                style={[
                  styles.loadMoreBtn,
                  { backgroundColor: colors.surfaceLow, borderColor: colors.outline },
                ]}
              >
                {loadingMore ? (
                  <ActivityIndicator color={colors.primary} />
                ) : (
                  <Text style={[styles.loadMoreText, { color: colors.primary }]}>
                    عرض المزيد من النتائج
                  </Text>
                )}
              </Pressable>
            ) : (
              <View style={{ height: 24 }} />
            )
          }
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  topArea: {
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.md,
    paddingBottom: SPACING.sm,
    gap: SPACING.sm,
  },
  searchBar: {
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: SPACING.md,
    minHeight: 52,
    gap: SPACING.sm,
  },
  input: {
    flex: 1,
    fontFamily: FONTS.arRegular,
    fontSize: 15,
    textAlign: "right",
  },
  barcodeBtn: {
    width: 38,
    height: 38,
    borderRadius: 19,
    alignItems: "center",
    justifyContent: "center",
  },
  chipsRow: { gap: SPACING.sm, paddingVertical: 4 },
  chip: {
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 14,
    paddingVertical: 7,
    minHeight: 36,
    justifyContent: "center",
  },
  chipText: { fontFamily: FONTS.arSemiBold, fontSize: 13 },
  dymPill: {
    alignSelf: "flex-start",
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: RADII.full,
  },
  dymText: { fontFamily: FONTS.arSemiBold, fontSize: 13 },
  listContent: {
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.sm,
    paddingBottom: 28,
  },
  center: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 32,
    gap: SPACING.sm,
  },
  emptyTitle: { fontFamily: FONTS.arBold, fontSize: 18, textAlign: "center" },
  hintText: { fontFamily: FONTS.arRegular, fontSize: 14, textAlign: "center", lineHeight: 22 },
  errText: { fontFamily: FONTS.arBold, fontSize: 14, textAlign: "center" },
  loadMoreBtn: {
    marginTop: SPACING.lg,
    minHeight: 48,
    borderRadius: RADII.input,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  loadMoreText: { fontFamily: FONTS.arBold, fontSize: 14 },
});
