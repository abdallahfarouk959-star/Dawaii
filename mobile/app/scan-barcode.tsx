import React, { useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { CameraView, useCameraPermissions } from "expo-camera";
import { SafeAreaView } from "react-native-safe-area-context";
import { Search, X } from "lucide-react-native";
import { dawaiApi } from "../src/api/dawaiClient";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../src/theme/tokens";

export default function ScanBarcodeScreen() {
  const router = useRouter();
  const { colors } = useTheme();
  const [permission, requestPermission] = useCameraPermissions();
  const [manualCode, setManualCode] = useState("");
  const [lookingUp, setLookingUp] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scanned, setScanned] = useState(false);

  const lookupBarcode = async (raw: string) => {
    const code = raw.trim();
    if (!code || lookingUp) return;
    setLookingUp(true);
    setError(null);
    try {
      const drug = await dawaiApi.getDrugByBarcode(code);
      router.replace(`/drugs/${drug.id}`);
    } catch {
      setError(`لم نجد دواء مسجل بالباركود: ${code}`);
      setScanned(false);
    } finally {
      setLookingUp(false);
    }
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: "#0D1F16" }]}>
      <View style={styles.topBar}>
        <Text style={styles.title}>مسح باركود العلبة</Text>
        <Pressable onPress={() => router.back()} style={styles.closeBtn}>
          <X size={22} color="#FFFFFF" />
        </Pressable>
      </View>

      <View style={styles.cameraWrap}>
        {permission?.granted ? (
          <CameraView
            style={StyleSheet.absoluteFill}
            barcodeScannerSettings={{
              barcodeTypes: ["ean13", "ean8", "upc_a", "code128", "datamatrix", "qr"],
            }}
            onBarcodeScanned={
              scanned
                ? undefined
                : (event) => {
                    setScanned(true);
                    lookupBarcode(event.data);
                  }
            }
          />
        ) : (
          <View style={styles.permBox}>
            <Text style={styles.permText}>
              اسمح بالوصول للكاميرا لمسح باركود علبة الدواء، أو أدخل الرقم يدوياً بالأسفل.
            </Text>
            <Pressable
              onPress={requestPermission}
              style={[styles.permBtn, { backgroundColor: colors.sageAccent }]}
            >
              <Text style={styles.permBtnText}>تفعيل الكاميرا</Text>
            </Pressable>
          </View>
        )}
        <View pointerEvents="none" style={styles.frameGuide} />
      </View>

      <View style={[styles.bottomSheet, { backgroundColor: colors.surface }]}>
        {lookingUp ? (
          <ActivityIndicator color={colors.primary} style={{ marginBottom: 8 }} />
        ) : null}
        {error ? (
          <Text style={[styles.errText, { color: colors.coral }]}>{error}</Text>
        ) : null}
        <Text style={[styles.manualLabel, { color: colors.onSurfaceVariant }]}>
          أو أدخل رقم الباركود يدوياً (مثال: 6221025032348)
        </Text>
        <View style={styles.manualRow}>
          <TextInput
            value={manualCode}
            onChangeText={setManualCode}
            placeholder="أدخل أرقام الباركود..."
            placeholderTextColor={colors.onSurfaceVariant}
            keyboardType="number-pad"
            style={[
              styles.manualInput,
              {
                backgroundColor: colors.card,
                borderColor: colors.outline,
                color: colors.onSurface,
              },
            ]}
          />
          <Pressable
            onPress={() => lookupBarcode(manualCode)}
            style={[styles.goBtn, { backgroundColor: colors.primary }]}
          >
            <Search size={18} color={colors.onPrimary} />
          </Pressable>
        </View>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  topBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: SPACING.xl,
    paddingVertical: SPACING.md,
  },
  title: { fontFamily: FONTS.arBold, fontSize: 18, color: "#FFFFFF" },
  closeBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: "rgba(255,255,255,0.16)",
    alignItems: "center",
    justifyContent: "center",
  },
  cameraWrap: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  frameGuide: {
    width: 260,
    height: 150,
    borderRadius: 18,
    borderWidth: 2,
    borderColor: "#8CA893",
  },
  permBox: { alignItems: "center", paddingHorizontal: 32, gap: 14 },
  permText: {
    fontFamily: FONTS.arRegular,
    fontSize: 14,
    color: "#DCE5DD",
    textAlign: "center",
    lineHeight: 22,
  },
  permBtn: {
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: RADII.full,
  },
  permBtnText: { fontFamily: FONTS.arBold, fontSize: 14, color: "#0D1F16" },
  bottomSheet: {
    padding: SPACING.xl,
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    gap: SPACING.sm,
  },
  errText: { fontFamily: FONTS.arBold, fontSize: 13, textAlign: "left" },
  manualLabel: { fontFamily: FONTS.arSemiBold, fontSize: 13, textAlign: "left" },
  manualRow: { flexDirection: "row", gap: SPACING.sm },
  manualInput: {
    flex: 1,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: SPACING.md,
    minHeight: 48,
    fontFamily: FONTS.enSemiBold,
    fontSize: 15,
  },
  goBtn: {
    width: 48,
    height: 48,
    borderRadius: RADII.input,
    alignItems: "center",
    justifyContent: "center",
  },
});
