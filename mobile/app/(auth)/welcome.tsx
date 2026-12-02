import React, { useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { ArrowLeft, CalendarCheck, Lock, Mail, User } from "lucide-react-native";
import { DawaiLogoMark } from "../../src/components/DawaiLogoMark";
import { useAuth } from "../../src/context/AuthContext";
import { useTheme } from "../../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../../src/theme/tokens";

export default function WelcomeSignInScreen() {
  const router = useRouter();
  const { colors, isDark } = useTheme();
  const { signInWithEmail, signUpWithEmail, signInWithGoogle, continueAsGuest } = useAuth();

  const [isRegister, setIsRegister] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleEmailAuth = async () => {
    if (!email.trim() || password.length < 6) {
      setErrorMsg("أدخل بريداً إلكترونياً صحيحاً وكلمة مرور من 6 أحرف على الأقل.");
      return;
    }
    setBusy(true);
    setErrorMsg(null);
    const res = isRegister
      ? await signUpWithEmail(fullName || "مستخدم دوائي", email, password)
      : await signInWithEmail(email, password);
    setBusy(false);
    if (res.error) {
      setErrorMsg(res.error);
      return;
    }
    router.replace("/(tabs)/home");
  };

  const handleGoogleAuth = async () => {
    setBusy(true);
    setErrorMsg(null);
    const res = await signInWithGoogle();
    setBusy(false);
    if (res.error) {
      setErrorMsg(res.error);
      return;
    }
    router.replace("/(tabs)/home");
  };

  const handleGuest = () => {
    continueAsGuest();
    router.replace("/(tabs)/home");
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]}>
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        style={{ flex: 1 }}
      >
        <ScrollView
          contentContainerStyle={styles.scroll}
          keyboardShouldPersistTaps="handled"
        >
          <View style={styles.header}>
            <DawaiLogoMark size={52} dark={isDark} showWordmark wordmarkSize={28} />
            <Text style={[styles.headline, { color: colors.onSurface }]}>
              {isRegister ? "إنشاء حساب جديد" : "أهلاً بك في دوائي"}
            </Text>
            <Text style={[styles.subtext, { color: colors.onSurfaceVariant }]}>
              سجّل دخولك لحفظ أدويتك وتفعيل تنبيهات تقويم جوجل، أو ابحث فوراً كزائر.
            </Text>
          </View>

          <Pressable
            onPress={handleGoogleAuth}
            disabled={busy}
            style={({ pressed }) => [
              styles.googleBtn,
              {
                backgroundColor: colors.card,
                borderColor: colors.outline,
                opacity: pressed ? 0.9 : 1,
              },
            ]}
          >
            <CalendarCheck size={20} color={colors.emerald} />
            <View style={{ flex: 1 }}>
              <Text style={[styles.googleTitle, { color: colors.onSurface }]}>
                المتابعة بحساب جوجل
              </Text>
              <Text style={[styles.googleSub, { color: colors.onSurfaceVariant }]}>
                مع مزامنة تلقائية لمواعيد الأدوية في تقويم جوجل
              </Text>
            </View>
          </Pressable>

          <View style={styles.dividerRow}>
            <View style={[styles.dividerLine, { backgroundColor: colors.outline }]} />
            <Text style={[styles.dividerText, { color: colors.onSurfaceVariant }]}>
              أو بالبريد الإلكتروني
            </Text>
            <View style={[styles.dividerLine, { backgroundColor: colors.outline }]} />
          </View>

          <View style={styles.form}>
            {isRegister ? (
              <View
                style={[
                  styles.inputWrap,
                  { backgroundColor: colors.card, borderColor: colors.outline },
                ]}
              >
                <User size={18} color={colors.onSurfaceVariant} />
                <TextInput
                  value={fullName}
                  onChangeText={setFullName}
                  placeholder="الاسم الكامل"
                  placeholderTextColor={colors.onSurfaceVariant}
                  style={[styles.input, { color: colors.onSurface }]}
                />
              </View>
            ) : null}

            <View
              style={[
                styles.inputWrap,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <Mail size={18} color={colors.onSurfaceVariant} />
              <TextInput
                value={email}
                onChangeText={setEmail}
                placeholder="البريد الإلكتروني"
                placeholderTextColor={colors.onSurfaceVariant}
                keyboardType="email-address"
                autoCapitalize="none"
                style={[styles.input, { color: colors.onSurface }]}
              />
            </View>

            <View
              style={[
                styles.inputWrap,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <Lock size={18} color={colors.onSurfaceVariant} />
              <TextInput
                value={password}
                onChangeText={setPassword}
                placeholder="كلمة المرور"
                placeholderTextColor={colors.onSurfaceVariant}
                secureTextEntry
                style={[styles.input, { color: colors.onSurface }]}
              />
            </View>

            {errorMsg ? (
              <View style={[styles.errBox, { backgroundColor: colors.amberTint }]}>
                <Text style={[styles.errText, { color: colors.isDark ? colors.onSurface : colors.onAmber }]}>
                  {errorMsg}
                </Text>
              </View>
            ) : null}

            <Pressable
              onPress={handleEmailAuth}
              disabled={busy}
              style={({ pressed }) => [
                styles.primaryBtn,
                { backgroundColor: colors.primary, opacity: pressed || busy ? 0.88 : 1 },
              ]}
            >
              {busy ? (
                <ActivityIndicator color={colors.onPrimary} />
              ) : (
                <Text style={[styles.primaryBtnText, { color: colors.onPrimary }]}>
                  {isRegister ? "إنشاء الحساب" : "تسجيل الدخول"}
                </Text>
              )}
            </Pressable>

            <Pressable
              onPress={() => {
                setIsRegister((v) => !v);
                setErrorMsg(null);
              }}
              style={styles.switchBtn}
            >
              <Text style={[styles.switchText, { color: colors.secondary }]}>
                {isRegister
                  ? "لديك حساب بالفعل؟ تسجيل الدخول"
                  : "ليس لديك حساب؟ إنشاء حساب جديد"}
              </Text>
            </Pressable>
          </View>

          <Pressable
            onPress={handleGuest}
            style={({ pressed }) => [
              styles.guestBtn,
              {
                backgroundColor: colors.surfaceLow,
                borderColor: colors.outline,
                opacity: pressed ? 0.85 : 1,
              },
            ]}
          >
            <Text style={[styles.guestText, { color: colors.primary }]}>
              تصفح كزائر بدون تسجيل
            </Text>
            <ArrowLeft size={18} color={colors.primary} />
          </Pressable>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  scroll: {
    flexGrow: 1,
    paddingHorizontal: SPACING.xxl,
    paddingVertical: SPACING.xl,
    justifyContent: "space-between",
    gap: SPACING.xl,
  },
  header: { gap: SPACING.sm, alignItems: "flex-start" },
  headline: {
    fontFamily: FONTS.arExtraBold,
    fontSize: 28,
    lineHeight: 38,
    marginTop: SPACING.sm,
  },
  subtext: {
    fontFamily: FONTS.arRegular,
    fontSize: 15,
    lineHeight: 24,
    textAlign: "left",
  },
  googleBtn: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
    borderWidth: 1,
    borderRadius: RADII.lg,
    padding: SPACING.lg,
    minHeight: 62,
  },
  googleTitle: { fontFamily: FONTS.arBold, fontSize: 15, textAlign: "left" },
  googleSub: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  dividerRow: { flexDirection: "row", alignItems: "center", gap: SPACING.md },
  dividerLine: { flex: 1, height: 1 },
  dividerText: { fontFamily: FONTS.arSemiBold, fontSize: 13 },
  form: { gap: SPACING.md },
  inputWrap: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: SPACING.lg,
    minHeight: 52,
  },
  input: {
    flex: 1,
    fontFamily: FONTS.arRegular,
    fontSize: 15,
    textAlign: "right",
  },
  errBox: { padding: SPACING.md, borderRadius: RADII.md },
  errText: { fontFamily: FONTS.arSemiBold, fontSize: 13, lineHeight: 20, textAlign: "left" },
  primaryBtn: {
    minHeight: 52,
    borderRadius: RADII.input,
    alignItems: "center",
    justifyContent: "center",
    marginTop: SPACING.xs,
  },
  primaryBtnText: { fontFamily: FONTS.arBold, fontSize: 16 },
  switchBtn: { alignItems: "center", paddingVertical: SPACING.sm },
  switchText: { fontFamily: FONTS.arSemiBold, fontSize: 14 },
  guestBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: SPACING.sm,
    minHeight: 52,
    borderRadius: RADII.input,
    borderWidth: 1,
  },
  guestText: { fontFamily: FONTS.arBold, fontSize: 15 },
});
