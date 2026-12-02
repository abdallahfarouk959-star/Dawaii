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
import { ArrowRight, LayoutGrid } from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";

export default function CategoriesScreen() {
  const router = useRouter();
  const { colors } = useTheme();

  const { data, isLoading, error } = useQuery({
    queryKey: ["categories"],
    queryFn: () => dawaiApi.getCategories(),
  });

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      <View style={styles.header}>
        <Pressable onPress={() => router.back()} style={[styles.backBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}>
          <ArrowRight size={20} color={colors.onSurface} />
        </Pressable>
        <Text style={[styles.title, { color: colors.onSurface }]}>تصنيفات الأدوية</Text>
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
          data={data ?? []}
          keyExtractor={(item) => item.slug}
          numColumns={2}
          columnWrapperStyle={{ gap: SPACING.md }}
          contentContainerStyle={styles.list}
          ItemSeparatorComponent={() => <View style={{ height: SPACING.md }} />}
          renderItem={({ item }) => (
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
              <View style={[styles.iconBox, { backgroundColor: colors.surfaceLow }]}>
                <LayoutGrid size={20} color={colors.primary} />
              </View>
              <Text style={[styles.catName, { color: colors.onSurface }]} numberOfLines={2}>
                {item.name_ar}
              </Text>
              <Text style={[styles.catCount, { color: colors.onSurfaceVariant }]}>
                {item.total_count.toLocaleString()} صنف
              </Text>
            </Pressable>
          )}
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
  title: { fontFamily: FONTS.arExtraBold, fontSize: 21 },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  errText: { fontFamily: FONTS.arBold, fontSize: 14 },
  list: { paddingHorizontal: SPACING.xxl, paddingBottom: 32 },
  card: {
    flex: 1,
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: 6,
  },
  iconBox: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 4,
  },
  catName: { fontFamily: FONTS.arBold, fontSize: 14, lineHeight: 20, textAlign: "left" },
  catCount: { fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
});
