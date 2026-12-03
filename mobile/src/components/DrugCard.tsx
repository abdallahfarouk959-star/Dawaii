import React, { useMemo, useState } from "react";
import { Image, Pressable, StyleSheet, Text, View } from "react-native";
import { AlertTriangle, Pill, Plus } from "lucide-react-native";
import type { DrugSummary } from "../api/types";
import { useMedications } from "../context/MedicationsContext";
import { useTheme } from "../theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../theme/tokens";
import { matchDrugAllergies } from "../utils/allergyMatcher";
import { formatFormAr, formatPriceEgp } from "../utils/drugDisplay";

interface Props {
  drug: DrugSummary;
  onPress: () => void;
  onAddPress?: () => void;
}

export const DrugCard = React.memo(function DrugCard({ drug, onPress, onAddPress }: Props) {
  const { colors } = useTheme();
  const { profile } = useMedications();
  const [imgFailed, setImgFailed] = useState(false);

  const showImage = Boolean(drug.image_url) && !imgFailed;
  const primaryTitle = drug.name_ar?.trim() || drug.name_en;
  const ingredientsText = drug.active_ingredients.slice(0, 2).join(" + ");
  const allergyHit = useMemo(
    () => matchDrugAllergies(drug, profile.allergies),
    [drug, profile.allergies]
  );

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [
        styles.card,
        {
          backgroundColor: colors.card,
          borderColor: allergyHit ? colors.coral : colors.outline,
          borderWidth: allergyHit ? 1.5 : 1,
          opacity: pressed ? 0.92 : 1,
        },
      ]}
    >
      {allergyHit ? (
        <View style={[styles.allergyBanner, { backgroundColor: colors.coralTint }]}>
          <AlertTriangle size={15} color={colors.coral} />
          <Text style={[styles.allergyBannerText, { color: colors.coral }]}>
            تحذير حساسية ({allergyHit.allergyLabel}): يحتوي على {allergyHit.matchedTerm}
          </Text>
        </View>
      ) : null}
      <View style={styles.topRow}>
        <View
          style={[
            styles.imageBox,
            { backgroundColor: colors.surfaceLow, borderColor: colors.outline },
          ]}
        >
          {showImage ? (
            <Image
              source={{ uri: drug.image_url! }}
              style={styles.image}
              resizeMode="contain"
              onError={() => setImgFailed(true)}
            />
          ) : (
            <Pill size={28} color={colors.sageAccent} />
          )}
        </View>

        <View style={styles.infoCol}>
          <Text
            style={[styles.titleAr, { color: colors.onSurface }]}
            numberOfLines={2}
          >
            {primaryTitle}
          </Text>
          <Text
            style={[styles.titleEn, { color: colors.onSurfaceVariant }]}
            numberOfLines={1}
          >
            {drug.name_en}
          </Text>

          <View style={styles.metaRow}>
            {ingredientsText ? (
              <View style={[styles.chip, { backgroundColor: colors.surfaceLow }]}>
                <Text
                  style={[styles.chipEn, { color: colors.primary }]}
                  numberOfLines={1}
                >
                  {ingredientsText}
                </Text>
              </View>
            ) : null}
            <Text style={[styles.formText, { color: colors.onSurfaceVariant }]}>
              {formatFormAr(drug.dosage_form)}
              {drug.strength_display && !drug.strength_display.includes("غير مسجل")
                ? ` · ${drug.strength_display}`
                : ""}
            </Text>
          </View>
        </View>
      </View>

      <View style={[styles.footer, { borderTopColor: colors.outline }]}>
        <View style={styles.priceWrap}>
          <Text style={[styles.price, { color: colors.primary }]}>
            {formatPriceEgp(drug.price_egp)}
          </Text>
          {drug.price_stale ? (
            <View style={[styles.staleBadge, { backgroundColor: colors.amberTint }]}>
              <Text
                style={[styles.staleText, { color: colors.amber }]}
                numberOfLines={1}
                textBreakStrategy="simple"
              >
                {"تأكد\u00A0من\u00A0السعر"}
              </Text>
            </View>
          ) : drug.price_updated_at ? (
            <Text style={[styles.updatedText, { color: colors.onSurfaceVariant }]}>
              تحديث {drug.price_updated_at.slice(0, 4)}
            </Text>
          ) : null}
        </View>

        {onAddPress ? (
          <Pressable
            onPress={(e) => {
              e.stopPropagation();
              onAddPress();
            }}
            hitSlop={8}
            style={[styles.addBtn, { backgroundColor: colors.surfaceLow }]}
          >
            <Plus size={16} color={colors.primary} />
            <Text style={[styles.addBtnText, { color: colors.primary }]}>أدويتي</Text>
          </Pressable>
        ) : null}
      </View>
    </Pressable>
  );
});

const styles = StyleSheet.create({
  card: {
    borderRadius: RADII.card,
    borderWidth: 1,
    padding: SPACING.lg,
    gap: SPACING.md,
  },
  allergyBanner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: RADII.md,
  },
  allergyBannerText: {
    flex: 1,
    fontFamily: FONTS.arBold,
    fontSize: 12,
    lineHeight: 18,
    textAlign: "left",
  },
  topRow: {
    flexDirection: "row",
    gap: SPACING.md,
    alignItems: "flex-start",
  },
  imageBox: {
    width: 68,
    height: 68,
    borderRadius: RADII.md,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  image: {
    width: 60,
    height: 60,
  },
  infoCol: {
    flex: 1,
    minWidth: 0,
    gap: 3,
  },
  titleAr: {
    fontFamily: FONTS.arBold,
    fontSize: 16,
    lineHeight: 23,
    textAlign: "left",
  },
  titleEn: {
    fontFamily: FONTS.enSemiBold,
    fontSize: 12,
    lineHeight: 17,
    writingDirection: "ltr",
    textAlign: "left",
  },
  metaRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    alignItems: "center",
    gap: 6,
    marginTop: 4,
  },
  chip: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: RADII.full,
    maxWidth: "100%",
  },
  chipEn: {
    fontFamily: FONTS.enSemiBold,
    fontSize: 11,
    writingDirection: "ltr",
  },
  formText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
  },
  footer: {
    borderTopWidth: 1,
    paddingTop: SPACING.md,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: SPACING.sm,
  },
  priceWrap: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    flexWrap: "wrap",
    flex: 1,
  },
  price: {
    fontFamily: FONTS.arExtraBold,
    fontSize: 17,
  },
  staleBadge: {
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: RADII.full,
    flexShrink: 0,
    alignItems: "center",
    justifyContent: "center",
  },
  staleText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 11,
    lineHeight: 17,
    paddingHorizontal: 2,
    includeFontPadding: false,
  },
  updatedText: {
    fontFamily: FONTS.arRegular,
    fontSize: 11,
  },
  addBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: RADII.full,
    minHeight: 36,
  },
  addBtnText: {
    fontFamily: FONTS.arBold,
    fontSize: 12,
  },
});
