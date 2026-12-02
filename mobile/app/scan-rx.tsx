import React, { useState } from "react";
import {
  ActivityIndicator,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import { SafeAreaView } from "react-native-safe-area-context";
import { ArrowRight, Camera, Image as ImageIcon, ShieldCheck } from "lucide-react-native";
import { dawaiApi, DawaiApiError } from "../src/api/dawaiClient";
import type { RxExtractResponse } from "../src/api/types";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../src/theme/tokens";

export default function ScanRxScreen() {
  const router = useRouter();
  const { colors } = useTheme();
  const [imageUri, setImageUri] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<RxExtractResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pickImage = async (fromCamera: boolean) => {
    setError(null);
    setResult(null);
    const fn = fromCamera
      ? ImagePicker.launchCameraAsync
      : ImagePicker.launchImageLibraryAsync;
    const permFn = fromCamera
      ? ImagePicker.requestCameraPermissionsAsync
      : ImagePicker.requestMediaLibraryPermissionsAsync;

    const perm = await permFn();
    if (!perm.granted) {
      setError("يرجى السماح بصلاحية الوصول للكاميرا أو الصور أولاً.");
      return;
    }

    const picked = await fn({
      mediaTypes: ["images"],
      quality: 0.85,
    });
    if (picked.canceled || !picked.assets[0]) return;
    const asset = picked.assets[0];
    setImageUri(asset.uri);
    setLoading(true);
    try {
      const data = await dawaiApi.extractPrescription(
        asset.uri,
        asset.mimeType ?? "image/jpeg"
      );
      setResult(data);
    } catch (err) {
      if (err instanceof DawaiApiError && err.status === 503) {
        setError(
          "خدمة قراءة الروشتة بالذكاء الاصطناعي متوقفة مؤقتاً حالياً. يمكنك البحث باسم الدواء مباشرة من شاشة البحث."
        );
      } else {
        setError(err instanceof Error ? err.message : "تعذر قراءة الصورة.");
      }
    } finally {
      setLoading(false);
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
        <Text style={[styles.title, { color: colors.onSurface }]}>مسح الروشتة</Text>
      </View>

      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={[styles.privacyPill, { backgroundColor: colors.surfaceLow }]}>
          <ShieldCheck size={16} color={colors.emerald} />
          <Text style={[styles.privacyText, { color: colors.primary }]}>
            الصورة تُستخدم للقراءة الفورية فقط ولا يتم تخزينها على الخادم.
          </Text>
        </View>

        <View
          style={[
            styles.uploadBox,
            { backgroundColor: colors.card, borderColor: colors.outline },
          ]}
        >
          {imageUri ? (
            <Image source={{ uri: imageUri }} style={styles.preview} resizeMode="contain" />
          ) : (
            <Camera size={46} color={colors.sageAccent} />
          )}
          <Text style={[styles.uploadHint, { color: colors.onSurfaceVariant }]}>
            صوّر الروشتة في إضاءة واضحة أو اختر صورة من المعرض لاستخراج أسماء الأدوية.
          </Text>
          <View style={styles.btnRow}>
            <Pressable
              onPress={() => pickImage(true)}
              style={[styles.primaryBtn, { backgroundColor: colors.primary, flex: 1 }]}
            >
              <Camera size={18} color={colors.onPrimary} />
              <Text style={[styles.primaryBtnText, { color: colors.onPrimary }]}>التقاط صورة</Text>
            </Pressable>
            <Pressable
              onPress={() => pickImage(false)}
              style={[
                styles.outlineBtn,
                { backgroundColor: colors.surfaceLow, borderColor: colors.outline, flex: 1 },
              ]}
            >
              <ImageIcon size={18} color={colors.primary} />
              <Text style={[styles.outlineBtnText, { color: colors.primary }]}>من المعرض</Text>
            </Pressable>
          </View>
        </View>

        {loading ? (
          <View style={styles.center}>
            <ActivityIndicator size="large" color={colors.primary} />
            <Text style={[styles.uploadHint, { color: colors.onSurfaceVariant }]}>
              جاري قراءة الروشتة ومطابقة الأدوية...
            </Text>
          </View>
        ) : null}

        {error ? (
          <View style={[styles.errCard, { backgroundColor: colors.amberTint, borderColor: colors.amber }]}>
            <Text style={[styles.errText, { color: colors.isDark ? colors.onSurface : colors.onAmber }]}>
              {error}
            </Text>
          </View>
        ) : null}

        {result?.items.map((item, idx) => (
          <View
            key={idx}
            style={[styles.resCard, { backgroundColor: colors.card, borderColor: colors.outline }]}
          >
            <Text style={[styles.resTitle, { color: colors.onSurface }]}>
              {item.extracted.name}
            </Text>
            <Text style={[styles.resMeta, { color: colors.onSurfaceVariant }]}>
              الثقة: {Math.round(item.confidence * 100)}% · الحالة: {item.status}
            </Text>
            {item.candidates.slice(0, 2).map((cand) => (
              <Pressable
                key={cand.id}
                onPress={() => router.push(`/drugs/${cand.id}`)}
                style={[styles.candBtn, { backgroundColor: colors.surfaceLow }]}
              >
                <Text style={[styles.candText, { color: colors.primary }]}>
                  {cand.name_ar || cand.name_en} ←
                </Text>
              </Pressable>
            ))}
          </View>
        ))}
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
  privacyPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    padding: SPACING.md,
    borderRadius: RADII.lg,
  },
  privacyText: { flex: 1, fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  uploadBox: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.xl,
    alignItems: "center",
    gap: SPACING.md,
  },
  preview: { width: "100%", height: 200, borderRadius: RADII.md },
  uploadHint: { fontFamily: FONTS.arRegular, fontSize: 13, textAlign: "center", lineHeight: 21 },
  btnRow: { flexDirection: "row", gap: SPACING.sm, width: "100%" },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    minHeight: 48,
    borderRadius: RADII.input,
  },
  primaryBtnText: { fontFamily: FONTS.arBold, fontSize: 14 },
  outlineBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    minHeight: 48,
    borderRadius: RADII.input,
    borderWidth: 1,
  },
  outlineBtnText: { fontFamily: FONTS.arBold, fontSize: 14 },
  center: { alignItems: "center", gap: 8, paddingVertical: 16 },
  errCard: { borderWidth: 1, borderRadius: RADII.lg, padding: SPACING.md },
  errText: { fontFamily: FONTS.arSemiBold, fontSize: 13, lineHeight: 21, textAlign: "left" },
  resCard: { borderWidth: 1, borderRadius: RADII.card, padding: SPACING.lg, gap: 6 },
  resTitle: { fontFamily: FONTS.enBold, fontSize: 15, writingDirection: "ltr", textAlign: "left" },
  resMeta: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  candBtn: { padding: 10, borderRadius: RADII.md, marginTop: 4 },
  candText: { fontFamily: FONTS.arBold, fontSize: 13, textAlign: "left" },
});
