import React from "react";
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { useQuery } from "@tanstack/react-query";
import { SafeAreaView } from "react-native-safe-area-context";
import { ArrowRight } from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";
import { getCategoryVisual } from "../../src/utils/categoryVisuals";

export default function CategoriesScreen() {
  const router = useRouter();
  const { colors, isDark } = useTheme();

  const { data, isLoading, error } = useQuery({
    queryKey: ["categories"],
    queryFn: () => dawaiApi.getCategories(),
  });

  const categories = data ?? [];
  const totalDrugs = categories.reduce((sum, c) => sum + c.total_count, 0);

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
          <Text style={[styles.title, { color: colors.onSurface }]}>تصنيفات الأدوية</Text>
          {categories.length > 0 ? (
            <Text style={[styles.subtitle, { color: colors.onSurfaceVariant }]}>
              {categories.length} تصنيفاً طبياً · {totalDrugs.toLocaleString()} صنف مسجل
            </Text>
          ) : null}
        </View>
      </View>

      {isLoading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
        </View>
      ) : error ? (
        <View style={styles.center}>
          <Text style={[styles.errText, { color: colors.coral }]}>تعذر تحميل التصنيفات.</Text>
        </View>
      ) : (
        <FlatList
          data={categories}
          keyExtractor={(item) => item.slug}
          numColumns={2}
          columnWrapperStyle={{ gap: SPACING.md }}
          contentContainerStyle={styles.list}
          showsVerticalScrollIndicator={false}
          ItemSeparatorComponent={() => <View style={{ height: SPACING.md }} />}
          renderItem={({ item }) => {
            const visual = getCategoryVisual(item.slug);
            const Icon = visual.icon;
            const iconColor = isDark ? visual.darkColor : visual.color;
            const iconBg = isDark ? visual.darkBg : visual.lightBg;

            return (
              <Pressable
                onPress={() =>
                  router.push({
                    pathname: "/categories/[slug]",
                    params: { slug: item.slug, nameAr: item.name_ar },
                  })
                }
                style={({ pressed }) => [
                  styles.card,
                  {
                    backgroundColor: colors.card,
                    borderColor: colors.outline,
                    opacity: pressed ? 0.9 : 1,
                  },
                ]}
              >
                <View style={styles.cardTop}>
                  <View style={[styles.iconBox, { backgroundColor: iconBg }]}>
                    <Icon size={22} color={iconColor} />
                  </View>
                  <View style={[styles.countPill, { backgroundColor: iconBg }]}>
                    <Text
                      style={[styles.countPillText, { color: iconColor }]}
                      numberOfLines={1}
                      textBreakStrategy="simple"
                    >
                      {`${item.total_count.toLocaleString()}\u00A0صنف`}
                    </Text>
                  </View>
                </View>
                <Text style={[styles.catName, { color: colors.onSurface }]} numberOfLines={2}>
                  {item.name_ar}
                </Text>
              </Pressable>
            );
          }}
        />
      )}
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
  title: { fontFamily: FONTS.arExtraBold, fontSize: 21, textAlign: "left" },
  subtitle: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left", marginTop: 2 },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  errText: { fontFamily: FONTS.arBold, fontSize: 14 },
  list: { paddingHorizontal: SPACING.xxl, paddingBottom: 32 },
  card: {
    flex: 1,
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.md,
    gap: 10,
    minHeight: 118,
    justifyContent: "space-between",
  },
  cardTop: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 6,
  },
  iconBox: {
    width: 44,
    height: 44,
    borderRadius: 14,
    alignItems: "center",
    justifyContent: "center",
  },
  countPill: {
    paddingHorizontal: 9,
    paddingVertical: 3,
    borderRadius: RADII.full,
    flexShrink: 0,
  },
  countPillText: {
    fontFamily: FONTS.arBold,
    fontSize: 11,
    lineHeight: 16,
    includeFontPadding: false,
  },
  catName: { fontFamily: FONTS.arBold, fontSize: 13.5, lineHeight: 20, textAlign: "left" },
});
