import React, { useState } from "react";
import {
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
  CalendarCheck,
  ChevronLeft,
  LogOut,
  Moon,
  Plus,
  ShieldAlert,
  ShieldCheck,
  User,
  X,
} from "lucide-react-native";
import { DisclaimerBanner } from "../../src/components/DisclaimerBanner";
import { useAuth } from "../../src/context/AuthContext";
import { useMedications } from "../../src/context/MedicationsContext";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";

export default function ProfileScreen() {
  const router = useRouter();
  const { colors, isDark, toggleTheme } = useTheme();
  const { user, displayName, googleProviderToken, signInWithGoogle, signOut } = useAuth();
  const { medications, profile, updateProfile } = useMedications();

  const [newAllergy, setNewAllergy] = useState("");

  const addAllergy = () => {
    const cleaned = newAllergy.trim();
    if (!cleaned || profile.allergies.includes(cleaned)) return;
    updateProfile({ allergies: [...profile.allergies, cleaned] });
    setNewAllergy("");
  };

  const removeAllergy = (item: string) => {
    updateProfile({ allergies: profile.allergies.filter((a) => a !== item) });
  };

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
            <ShieldAlert size={18} color={colors.amber} />
            <Text style={[styles.cardTitle, { color: colors.onSurface }]}>
              حساسيات الأدوية (تنبيه تلقائي)
            </Text>
          </View>
          <Text style={[styles.cardSub, { color: colors.onSurfaceVariant }]}>
            أضف أي مادة لديك حساسية منها (مثل: Penicillin أو Aspirin) وسننبهك فوراً على صفحة الدواء.
          </Text>

          <View style={styles.allergyInputRow}>
            <TextInput
              value={newAllergy}
              onChangeText={setNewAllergy}
              onSubmitEditing={addAllergy}
              placeholder="مثال: Penicillin"
              placeholderTextColor={colors.onSurfaceVariant}
              style={[
                styles.allergyInput,
                {
                  backgroundColor: colors.surface,
                  borderColor: colors.outline,
                  color: colors.onSurface,
                },
              ]}
            />
            <Pressable
              onPress={addAllergy}
              style={[styles.addSmallBtn, { backgroundColor: colors.primary }]}
            >
              <Plus size={18} color={colors.onPrimary} />
            </Pressable>
          </View>

          {profile.allergies.length > 0 ? (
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
    paddingBottom: 36,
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
  allergyInputRow: { flexDirection: "row", gap: SPACING.sm, marginTop: 4 },
  allergyInput: {
    flex: 1,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: SPACING.md,
    minHeight: 44,
    fontFamily: FONTS.arRegular,
    fontSize: 14,
    textAlign: "right",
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
