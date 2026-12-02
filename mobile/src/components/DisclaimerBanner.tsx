import React from "react";
import { StyleSheet, Text, View } from "react-native";
import { ShieldAlert } from "lucide-react-native";
import { useTheme } from "../theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../theme/tokens";
import { DISCLAIMER_AR } from "../utils/drugDisplay";

export function DisclaimerBanner({ text = DISCLAIMER_AR }: { text?: string }) {
  const { colors } = useTheme();
  return (
    <View
      style={[
        styles.box,
        {
          backgroundColor: colors.amberTint,
          borderColor: colors.amber,
        },
      ]}
    >
      <ShieldAlert size={18} color={colors.amber} style={{ marginTop: 2 }} />
      <Text style={[styles.text, { color: colors.isDark ? colors.onSurface : colors.onAmber }]}>
        {text}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: SPACING.sm,
    padding: SPACING.md,
    borderRadius: RADII.lg,
    borderWidth: 1,
  },
  text: {
    flex: 1,
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
    lineHeight: 20,
    textAlign: "left",
  },
});
