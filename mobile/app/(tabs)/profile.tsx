import React, { useEffect, useMemo, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  AlertTriangle,
  CalendarCheck,
  Check,
  ChevronLeft,
  LogOut,
  Moon,
  Plus,
  Search,
  ShieldAlert,
  ShieldCheck,
  User,
  X,
} from "lucide-react-native";
import { dawaiApi } from "../../src/api/dawaiClient";
import type { SearchItem } from "../../src/api/types";
import { DisclaimerBanner } from "../../src/components/DisclaimerBanner";
import { useAuth } from "../../src/context/AuthContext";
import { useMedications } from "../../src/context/MedicationsContext";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";
import {
  COMMON_ALLERGY_PRESETS,
  matchDrugAllergies,
} from "../../src/utils/allergyMatcher";

export default function ProfileScreen() {
  const router = useRouter();
  const { colors, isDark, toggleTheme } = useTheme();
  const { user, displayName, googleProviderToken, signInWithGoogle, signOut } = useAuth();
  const { medications, profile, updateProfile } = useMedications();

  const [newAllergy, setNewAllergy] = useState("");
  const [drugHits, setDrugHits] = useState<SearchItem[]>([]);
  const [searchingDrugs, setSearchingDrugs] = useState(false);

  useEffect(() => {
    const q = newAllergy.trim();
    if (q.length < 2) {
      setDrugHits([]);
      return;
    }
    const timer = setTimeout(async () => {
      setSearchingDrugs(true);
      try {
        const res = await dawaiApi.searchDrugs({ q, limit: 4 });
        setDrugHits(res.items);
      } catch {
        setDrugHits([]);
      } finally {
        setSearchingDrugs(false);
      }
    }, 320);
    return () => clearTimeout(timer);
  }, [newAllergy]);

  const addAllergyItems = (items: string[]) => {
    const merged = [...profile.allergies];
    let changed = false;
    for (const raw of items) {
      const cleaned = raw.trim();
      if (!cleaned) continue;
      if (!merged.some((existing) => existing.toLowerCase() === cleaned.toLowerCase())) {
        merged.push(cleaned);
        changed = true;
      }
    }
    if (changed) {
      updateProfile({ allergies: merged });
    }
  };

  const addAllergy = () => {
    const cleaned = newAllergy.trim();
    if (!cleaned) return;
    addAllergyItems([cleaned]);
    setNewAllergy("");
    setDrugHits([]);
  };

  const togglePreset = (labelAr: string) => {
    if (profile.allergies.includes(labelAr)) {
      removeAllergy(labelAr);
    } else {
      addAllergyItems([labelAr]);
    }
  };

  const selectDrugForAllergy = (hit: SearchItem) => {
    const toAdd =
      hit.active_ingredients.length > 0
        ? hit.active_ingredients.slice(0, 2)
        : [hit.name_ar?.trim() || hit.name_en];
    addAllergyItems(toAdd);
    setNewAllergy("");
    setDrugHits([]);
  };

  const removeAllergy = (item: string) => {
    updateProfile({ allergies: profile.allergies.filter((a) => a !== item) });
  };

  // Live instant scan of the user's current saved medications against their allergies
  const cabinetConflicts = useMemo(() => {
    if (profile.allergies.length === 0 || medications.length === 0) return [];
    const hits: { medName: string; allergyLabel: string; matchedTerm: string }[] = [];
    for (const med of medications) {
      const m = matchDrugAllergies(
        {
          name_en: med.drug_name_en,
          name_ar: med.drug_name_ar,
          active_ingredients: med.active_ingredients,
        },
        profile.allergies
      );
      if (m) {
        hits.push({
          medName: med.drug_name_ar || med.drug_name_en,
          allergyLabel: m.allergyLabel,
          matchedTerm: m.matchedTerm,
        });
      }
    }
    return hits;
  }, [medications, profile.allergies]);

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        <Text style={[styles.title, { color: colors.onSurface }]}>حسابي والإعدادات</Text>

        {/* User Card */}
        <View style={[styles.card, { backgroundColor: colors.card, borderColor: colors.outline }]}>
          <View style={styles.userRow}>
            <View style={[styles.avatar, { backgroundColor: colors.surfaceLow }]}>
              <User size={26} color={colors.primary} />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={[styles.userName, { color: colors.onSurface }]}>{displayName}</Text>
              <Text style={[styles.userEmail, { color: colors.onSurfaceVariant }]}>
                {user?.email ?? "تصفح كزائر (الحفظ محلي على الجهاز)"}
              </Text>
              <View style={[styles.syncBadge, { backgroundColor: colors.emeraldTint }]}>
                <Text style={[styles.syncBadgeText, { color: colors.emerald }]}>
                  {user ? "حسابك متزامن بأمان عبر Supabase ✓" : "وضع الزائر"}
                </Text>
              </View>
            </View>
          </View>
        </View>

        {/* Google Calendar Integration Card */}
        <View style={[styles.card, { backgroundColor: colors.card, borderColor: colors.outline }]}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10, flex: 1 }}>
              <CalendarCheck size={22} color={colors.emerald} />
              <View style={{ flex: 1 }}>
                <Text style={[styles.cardTitle, { color: colors.onSurface }]}>
                  تقويم جوجل (Google Calendar)
                </Text>
                <Text style={[styles.cardSub, { color: colors.onSurfaceVariant }]}>
                  {googleProviderToken
                    ? `متصل ✓ · ${medications.length} دواء مجدول`
                    : "اربط حساب جوجل لإضافة تنبيهات الأدوية لتقويمك تلقائياً"}
                </Text>
              </View>
            </View>
            {!googleProviderToken ? (
              <Pressable
                onPress={() => signInWithGoogle()}
                style={[styles.connectBtn, { backgroundColor: colors.surfaceLow }]}
              >
                <Text style={[styles.connectText, { color: colors.primary }]}>ربط</Text>
              </Pressable>
            ) : null}
          </View>
        </View>

        {/* Allergies Safety Profile */}
        <View style={[styles.card, { backgroundColor: colors.card, borderColor: colors.outline }]}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <ShieldAlert size={19} color={colors.amber} />
            <Text style={[styles.cardTitle, { color: colors.onSurface }]}>
              حساسيات الأدوية (تنبيه تلقائي)
            </Text>
          </View>
          <Text style={[styles.cardSub, { color: colors.onSurfaceVariant }]}>
            اختر من الحساسيات الشائعة بضغطة واحدة، أو اكتب اسم أي دواء سبب لك حساسية (مثل: أوجمنتين أو كتافلام) وسنستخرج مادته الفعالة ونحذّرك تلقائياً في البحث والروشتات وأدويتك.
          </Text>

          {/* 1-Tap Quick-Select Common Allergies */}
          <Text style={[styles.subSectionLabel, { color: colors.onSurfaceVariant }]}>
            اختيار سريع (الأكثر شيوعاً في مصر):
          </Text>
          <View style={styles.presetsWrap}>
            {COMMON_ALLERGY_PRESETS.map((preset) => {
              const selected = profile.allergies.includes(preset.labelAr);
              return (
                <Pressable
                  key={preset.id}
                  onPress={() => togglePreset(preset.labelAr)}
                  style={[
                    styles.presetChip,
                    {
                      backgroundColor: selected ? colors.coralTint : colors.surfaceLow,
                      borderColor: selected ? colors.coral : colors.outline,
                    },
                  ]}
                >
                  {selected ? (
                    <Check size={13} color={colors.coral} />
                  ) : (
                    <Plus size={13} color={colors.primary} />
                  )}
                  <Text
                    style={[
                      styles.presetChipText,
                      { color: selected ? colors.coral : colors.onSurface },
                    ]}
                    numberOfLines={1}
                    textBreakStrategy="simple"
                  >
                    {preset.labelAr}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          {/* Smart Commercial Drug Search (auto-extracts active ingredients) */}
          <View style={styles.allergyInputRow}>
            <View
              style={[
                styles.allergySearchBox,
                { backgroundColor: colors.surface, borderColor: colors.outline },
              ]}
            >
              <Search size={16} color={colors.onSurfaceVariant} />
              <TextInput
                value={newAllergy}
                onChangeText={setNewAllergy}
                onSubmitEditing={addAllergy}
                placeholder="ابحث باسم دواء (أوجمنتين، بروفين، كتافلام)..."
                placeholderTextColor={colors.onSurfaceVariant}
                style={[styles.allergySearchInput, { color: colors.onSurface }]}
              />
              {searchingDrugs ? (
                <ActivityIndicator size="small" color={colors.primary} />
              ) : null}
            </View>
            <Pressable
              onPress={addAllergy}
              style={[styles.addSmallBtn, { backgroundColor: colors.primary }]}
              accessibilityLabel="إضافة حساسية"
            >
              <Plus size={18} color={colors.onPrimary} />
            </Pressable>
          </View>

          {/* Autocomplete Drug Suggestions -> Extracts Active Ingredients */}
          {drugHits.length > 0 ? (
            <View
              style={[
                styles.suggestBox,
                { backgroundColor: colors.surface, borderColor: colors.outline },
              ]}
            >
              <Text style={[styles.suggestHeader, { color: colors.onSurfaceVariant }]}>
                اضغط على الدواء لإضافة مادته الفعالة تلقائياً:
              </Text>
              {drugHits.map((hit) => {
                const ings = hit.active_ingredients.slice(0, 2).join(" + ");
                return (
                  <Pressable
                    key={hit.id}
                    onPress={() => selectDrugForAllergy(hit)}
                    style={[styles.suggestRow, { borderTopColor: colors.outline }]}
                  >
                    <View style={{ flex: 1 }}>
                      <Text
                        style={[styles.suggestName, { color: colors.onSurface }]}
                        numberOfLines={1}
                      >
                        {hit.name_ar?.trim() || hit.name_en}
                      </Text>
                      {ings ? (
                        <Text
                          style={[styles.suggestIng, { color: colors.primary }]}
                          numberOfLines={1}
                        >
                          المادة الفعالة: {ings}
                        </Text>
                      ) : null}
                    </View>
                    <View style={[styles.suggestAddPill, { backgroundColor: colors.coralTint }]}>
                      <Plus size={13} color={colors.coral} />
                      <Text style={[styles.suggestAddText, { color: colors.coral }]}>إضافة</Text>
                    </View>
                  </Pressable>
                );
              })}
            </View>
          ) : null}

          {/* Registered Allergies List */}
          {profile.allergies.length > 0 ? (
            <View style={{ gap: 8, marginTop: 4 }}>
              <Text style={[styles.subSectionLabel, { color: colors.onSurfaceVariant }]}>
                حساسياتك المسجّلة ({profile.allergies.length}):
              </Text>
              <View style={styles.chipsWrap}>
                {profile.allergies.map((a) => (
                  <View key={a} style={[styles.allergyChip, { backgroundColor: colors.coralTint }]}>
                    <Text style={[styles.allergyChipText, { color: colors.coral }]}>{a}</Text>
                    <Pressable onPress={() => removeAllergy(a)} hitSlop={8}>
                      <X size={13} color={colors.coral} />
                    </Pressable>
                  </View>
                ))}
              </View>

              {/* Live Cabinet Conflict Feedback */}
              {cabinetConflicts.length > 0 ? (
                <View
                  style={[
                    styles.conflictBox,
                    { backgroundColor: colors.coralTint, borderColor: colors.coral },
                  ]}
                >
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                    <AlertTriangle size={16} color={colors.coral} />
                    <Text style={[styles.conflictTitle, { color: colors.coral }]}>
                      تنبيه فوري في أدويتك الحالية ({cabinetConflicts.length}):
                    </Text>
                  </View>
                  {cabinetConflicts.map((c, idx) => (
                    <Text key={idx} style={[styles.conflictLine, { color: colors.onSurface }]}>
                      • «{c.medName}» يتعارض مع حساسية {c.allergyLabel}
                    </Text>
                  ))}
                </View>
              ) : (
                <View style={[styles.activeGuardPill, { backgroundColor: colors.emeraldTint }]}>
                  <ShieldCheck size={15} color={colors.emerald} />
                  <Text style={[styles.activeGuardText, { color: colors.emerald }]}>
                    الحماية مفعّلة تلقائياً على نتائج البحث، الروشتات، وقائمة أدويتك ✓
                  </Text>
                </View>
              )}
            </View>
          ) : null}
        </View>

        {/* Preferences */}
        <View style={[styles.card, { backgroundColor: colors.card, borderColor: colors.outline }]}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <Moon size={20} color={colors.primary} />
              <Text style={[styles.cardTitle, { color: colors.onSurface }]}>المظهر الداكن</Text>
            </View>
            <Switch
              value={isDark}
              onValueChange={toggleTheme}
              trackColor={{ false: colors.outline, true: colors.emerald }}
              thumbColor="#FFFFFF"
            />
          </View>
        </View>

        {/* Privacy & Security */}
        <Pressable
          onPress={() => router.push("/privacy-security")}
          style={({ pressed }) => [
            styles.card,
            {
              backgroundColor: colors.card,
              borderColor: colors.outline,
              opacity: pressed ? 0.9 : 1,
            },
          ]}
        >
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10, flex: 1 }}>
              <View style={[styles.privacyIconBox, { backgroundColor: colors.emeraldTint }]}>
                <ShieldCheck size={20} color={colors.emerald} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={[styles.cardTitle, { color: colors.onSurface }]}>
                  الخصوصية والأمان
                </Text>
                <Text style={[styles.cardSub, { color: colors.onSurfaceVariant }]}>
                  حماية بياناتك، صفر تخزين لصور الروشتات، وصلاحيات الجهاز
                </Text>
              </View>
            </View>
            <ChevronLeft size={20} color={colors.onSurfaceVariant} />
          </View>
        </Pressable>

        <DisclaimerBanner />

        <Pressable
          onPress={async () => {
            await signOut();
            router.replace("/(auth)/welcome");
          }}
          style={[
            styles.logoutBtn,
            { backgroundColor: colors.coralTint, borderColor: colors.coral },
          ]}
        >
          <LogOut size={18} color={colors.coral} />
          <Text style={[styles.logoutText, { color: colors.coral }]}>
            {user ? "تسجيل الخروج" : "تسجيل الدخول / إنشاء حساب"}
          </Text>
        </Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingTop: SPACING.md,
    paddingBottom: 96,
    gap: SPACING.md,
  },
  title: { fontFamily: FONTS.arExtraBold, fontSize: 22, textAlign: "left" },
  card: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: SPACING.sm,
  },
  userRow: { flexDirection: "row", alignItems: "center", gap: SPACING.md },
  avatar: {
    width: 54,
    height: 54,
    borderRadius: 27,
    alignItems: "center",
    justifyContent: "center",
  },
  userName: { fontFamily: FONTS.arBold, fontSize: 17, textAlign: "left" },
  userEmail: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  syncBadge: {
    alignSelf: "flex-start",
    paddingHorizontal: 10,
    paddingVertical: 3,
    borderRadius: RADII.full,
    marginTop: 4,
  },
  syncBadgeText: { fontFamily: FONTS.arSemiBold, fontSize: 11 },
  rowBetween: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: SPACING.sm,
  },
  cardTitle: { fontFamily: FONTS.arBold, fontSize: 15, textAlign: "left" },
  cardSub: { fontFamily: FONTS.arRegular, fontSize: 12, lineHeight: 19, textAlign: "left" },
  connectBtn: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: RADII.full,
  },
  connectText: { fontFamily: FONTS.arBold, fontSize: 13 },
  subSectionLabel: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
    textAlign: "left",
    marginTop: 2,
  },
  presetsWrap: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 7,
  },
  presetChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: RADII.full,
    borderWidth: 1,
  },
  presetChipText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
    lineHeight: 17,
    includeFontPadding: false,
  },
  allergyInputRow: { flexDirection: "row", gap: SPACING.sm, marginTop: 6 },
  allergySearchBox: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: SPACING.md,
    minHeight: 44,
  },
  allergySearchInput: {
    flex: 1,
    fontFamily: FONTS.arRegular,
    fontSize: 13.5,
    textAlign: "right",
    paddingVertical: 8,
  },
  suggestBox: {
    borderWidth: 1,
    borderRadius: RADII.md,
    overflow: "hidden",
    marginTop: 2,
  },
  suggestHeader: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 11.5,
    paddingHorizontal: SPACING.md,
    paddingVertical: 7,
    textAlign: "left",
  },
  suggestRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    paddingHorizontal: SPACING.md,
    paddingVertical: 9,
    borderTopWidth: 1,
  },
  suggestName: {
    fontFamily: FONTS.arBold,
    fontSize: 13,
    textAlign: "left",
  },
  suggestIng: {
    fontFamily: FONTS.arRegular,
    fontSize: 11.5,
    textAlign: "left",
    marginTop: 2,
  },
  suggestAddPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 3,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.full,
  },
  suggestAddText: {
    fontFamily: FONTS.arBold,
    fontSize: 11.5,
  },
  conflictBox: {
    borderWidth: 1,
    borderRadius: RADII.md,
    padding: SPACING.md,
    gap: 4,
  },
  conflictTitle: {
    fontFamily: FONTS.arBold,
    fontSize: 12.5,
    textAlign: "left",
  },
  conflictLine: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
    lineHeight: 19,
    textAlign: "left",
  },
  activeGuardPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: 7,
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderRadius: RADII.md,
  },
  activeGuardText: {
    flex: 1,
    fontFamily: FONTS.arSemiBold,
    fontSize: 11.5,
    lineHeight: 17,
    textAlign: "left",
  },
  addSmallBtn: {
    width: 44,
    height: 44,
    borderRadius: RADII.input,
    alignItems: "center",
    justifyContent: "center",
  },
  chipsWrap: { flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 4 },
  allergyChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.full,
  },
  allergyChipText: { fontFamily: FONTS.arBold, fontSize: 12 },
  privacyIconBox: {
    width: 38,
    height: 38,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  logoutBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
    minHeight: 50,
    borderRadius: RADII.input,
    borderWidth: 1,
  },
  logoutText: { fontFamily: FONTS.arBold, fontSize: 15 },
});
