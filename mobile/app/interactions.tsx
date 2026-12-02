import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { AlertTriangle, ArrowRight, CheckCircle2, Search, X } from "lucide-react-native";
import { dawaiApi } from "../src/api/dawaiClient";
import type { InteractionCheckResponse, SearchItem } from "../src/api/types";
import { DisclaimerBanner } from "../src/components/DisclaimerBanner";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../src/theme/tokens";

export default function InteractionsScreen() {
  const router = useRouter();
  const { colors } = useTheme();

  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchItem[]>([]);
  const [selected, setSelected] = useState<SearchItem[]>([]);
  const [result, setResult] = useState<InteractionCheckResponse | null>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (query.trim().length < 2) {
      setHits([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await dawaiApi.searchDrugs({ q: query.trim(), limit: 5 });
        setHits(res.items);
      } catch {
        setHits([]);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [query]);

  const runCheck = async () => {
    if (selected.length < 2) return;
    setChecking(true);
    try {
      const res = await dawaiApi.checkInteractions(selected.map((s) => s.id));
      setResult(res);
    } catch {
      setResult(null);
    } finally {
      setChecking(false);
    }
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
        <Text style={[styles.title, { color: colors.onSurface }]}>فحص التداخلات الدوائية</Text>
      </View>

      <ScrollView
        contentContainerStyle={styles.scroll}
        keyboardShouldPersistTaps="handled"
      >
        <Text style={[styles.sub, { color: colors.onSurfaceVariant }]}>
          أضف دوائين أو أكثر (حتى 10 أدوية) للتحقق من وجود تداخلات دوائية خطيرة بينها.
        </Text>

        <View
          style={[
            styles.searchBar,
            { backgroundColor: colors.card, borderColor: colors.outline },
          ]}
        >
          <Search size={18} color={colors.onSurfaceVariant} />
          <TextInput
            value={query}
            onChangeText={setQuery}
            placeholder="ابحث لإضافة دواء (مثال: Warfarin أو Brufen)..."
            placeholderTextColor={colors.onSurfaceVariant}
            style={[styles.input, { color: colors.onSurface }]}
          />
        </View>

        {hits.map((h) => (
          <Pressable
            key={h.id}
            onPress={() => {
              if (!selected.some((s) => s.id === h.id) && selected.length < 10) {
                setSelected((prev) => [...prev, h]);
                setResult(null);
              }
              setQuery("");
              setHits([]);
            }}
            style={[styles.hitRow, { backgroundColor: colors.card, borderColor: colors.outline }]}
          >
            <Text style={[styles.hitAr, { color: colors.onSurface }]}>
              {h.name_ar || h.name_en}
            </Text>
            <Text style={[styles.hitEn, { color: colors.onSurfaceVariant }]}>{h.name_en}</Text>
          </Pressable>
        ))}

        {/* Selected Chips */}
        {selected.length > 0 ? (
          <View style={styles.chipsWrap}>
            {selected.map((s) => (
              <View key={s.id} style={[styles.chip, { backgroundColor: colors.surfaceLow }]}>
                <Text style={[styles.chipText, { color: colors.primary }]}>
                  {s.name_ar || s.name_en}
                </Text>
                <Pressable
                  onPress={() => {
                    setSelected((prev) => prev.filter((x) => x.id !== s.id));
                    setResult(null);
                  }}
                >
                  <X size={14} color={colors.primary} />
                </Pressable>
              </View>
            ))}
          </View>
        ) : null}

        <Pressable
          onPress={runCheck}
          disabled={selected.length < 2 || checking}
          style={[
            styles.checkBtn,
            {
              backgroundColor: colors.primary,
              opacity: selected.length < 2 || checking ? 0.5 : 1,
            },
          ]}
        >
          {checking ? (
            <ActivityIndicator color={colors.onPrimary} />
          ) : (
            <Text style={[styles.checkBtnText, { color: colors.onPrimary }]}>
              فحص التداخلات الآن ({selected.length})
            </Text>
          )}
        </Pressable>

        {result ? (
          result.total_interactions === 0 ? (
            <View
              style={[
                styles.okCard,
                { backgroundColor: colors.emeraldTint, borderColor: colors.emerald },
              ]}
            >
              <CheckCircle2 size={22} color={colors.emerald} />
              <Text style={[styles.okText, { color: colors.emerald }]}>
                لم يتم رصد تداخلات كبرى أو ممنوعة في قاعدة البيانات بين هذه الأدوية. مع ذلك يُنصح دائماً بمراجعة الطبيب أو الصيدلي.
              </Text>
            </View>
          ) : (
            result.interactions.map((it, idx) => (
              <View
                key={idx}
                style={[
                  styles.warnCard,
                  { backgroundColor: colors.coralTint, borderColor: colors.coral },
                ]}
              >
                <View style={styles.warnTop}>
                  <AlertTriangle size={18} color={colors.coral} />
                  <Text style={[styles.warnBadge, { color: colors.coral }]}>
                    {it.severity === "CONTRAINDICATED" ? "ممنوع الجمع بينهما" : "تداخل خطير (MAJOR)"}
                  </Text>
                </View>
                <Text style={[styles.warnPair, { color: colors.onSurface }]}>
                  {it.drug_a_name} + {it.drug_b_name}
                </Text>
                <Text style={[styles.warnMsg, { color: colors.onSurfaceVariant }]}>
                  {it.message_ar}
                </Text>
              </View>
            ))
          )
        ) : null}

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
  title: { fontFamily: FONTS.arExtraBold, fontSize: 19 },
  scroll: { paddingHorizontal: SPACING.xxl, paddingBottom: 36, gap: SPACING.md },
  sub: { fontFamily: FONTS.arRegular, fontSize: 14, lineHeight: 22, textAlign: "left" },
  searchBar: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: SPACING.md,
    minHeight: 50,
  },
  input: { flex: 1, fontFamily: FONTS.arRegular, fontSize: 14, textAlign: "right" },
  hitRow: { borderWidth: 1, borderRadius: RADII.md, padding: SPACING.md },
  hitAr: { fontFamily: FONTS.arBold, fontSize: 14, textAlign: "left" },
  hitEn: { fontFamily: FONTS.enSemiBold, fontSize: 12, writingDirection: "ltr", textAlign: "left" },
  chipsWrap: { flexDirection: "row", flexWrap: "wrap", gap: SPACING.sm },
  chip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: RADII.full,
  },
  chipText: { fontFamily: FONTS.arBold, fontSize: 13 },
  checkBtn: {
    minHeight: 50,
    borderRadius: RADII.input,
    alignItems: "center",
    justifyContent: "center",
  },
  checkBtnText: { fontFamily: FONTS.arBold, fontSize: 15 },
  okCard: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: SPACING.sm,
    borderWidth: 1,
    borderRadius: RADII.lg,
    padding: SPACING.lg,
  },
  okText: { flex: 1, fontFamily: FONTS.arSemiBold, fontSize: 13, lineHeight: 21, textAlign: "left" },
  warnCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: 6,
  },
  warnTop: { flexDirection: "row", alignItems: "center", gap: 6 },
  warnBadge: { fontFamily: FONTS.arBold, fontSize: 13 },
  warnPair: { fontFamily: FONTS.enBold, fontSize: 13, writingDirection: "ltr", textAlign: "left" },
  warnMsg: { fontFamily: FONTS.arRegular, fontSize: 13, lineHeight: 21, textAlign: "left" },
});
