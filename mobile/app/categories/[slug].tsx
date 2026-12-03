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
import { ArrowRight } from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import { DrugCard } from "../../src/components/DrugCard";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";

export default function CategoryDrugsScreen() {
  const router = useRouter();
  const { slug, nameAr } = useLocalSearchParams<{ slug: string; nameAr?: string }>();
  const { colors } = useTheme();
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ["category-drugs", slug, page],
    queryFn: () => dawaiApi.getCategoryDrugs(slug, page, 20, true),
    enabled: Boolean(slug),
  });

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
          <Text style={[styles.title, { color: colors.onSurface }]} numberOfLines={1}>
            {nameAr || slug}
          </Text>
          {data ? (
            <Text style={[styles.sub, { color: colors.onSurfaceVariant }]}>
              صفحة {data.page} من {data.total_pages} · {data.total.toLocaleString()} دواء
            </Text>
          ) : null}
        </View>
      </View>

      {isLoading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color={colors.primary} />
        </View>
      ) : (
        <FlatList
          data={data?.items ?? []}
          keyExtractor={(item) => String(item.id)}
          contentContainerStyle={styles.list}
          initialNumToRender={8}
          maxToRenderPerBatch={8}
          windowSize={7}
          removeClippedSubviews
          ItemSeparatorComponent={() => <View style={{ height: SPACING.md }} />}
          renderItem={({ item }) => (
            <DrugCard
              drug={item}
              onPress={() => router.push(`/drugs/${item.id}`)}
            />
          )}
          ListFooterComponent={
            data && data.total_pages > 1 ? (
              <View style={styles.pager}>
                <Pressable
                  disabled={page <= 1}
                  onPress={() => setPage((p) => Math.max(1, p - 1))}
                  style={[
                    styles.pageBtn,
                    {
                      backgroundColor: colors.card,
                      borderColor: colors.outline,
                      opacity: page <= 1 ? 0.45 : 1,
                    },
                  ]}
                >
                  <Text style={[styles.pageBtnText, { color: colors.primary }]}>السابق</Text>
                </Pressable>
                <Text style={[styles.pageNum, { color: colors.onSurface }]}>
                  {page} / {data.total_pages}
                </Text>
                <Pressable
                  disabled={page >= data.total_pages}
                  onPress={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  style={[
                    styles.pageBtn,
                    {
                      backgroundColor: colors.card,
                      borderColor: colors.outline,
                      opacity: page >= data.total_pages ? 0.45 : 1,
                    },
                  ]}
                >
                  <Text style={[styles.pageBtnText, { color: colors.primary }]}>التالي</Text>
                </Pressable>
              </View>
            ) : undefined
          }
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
  title: { fontFamily: FONTS.arExtraBold, fontSize: 19, textAlign: "left" },
  sub: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  list: { paddingHorizontal: SPACING.xxl, paddingBottom: 32 },
  pager: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginTop: SPACING.lg,
  },
  pageBtn: {
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: 18,
    paddingVertical: 10,
    minHeight: 44,
    justifyContent: "center",
  },
  pageBtnText: { fontFamily: FONTS.arBold, fontSize: 14 },
  pageNum: { fontFamily: FONTS.enSemiBold, fontSize: 14 },
});
