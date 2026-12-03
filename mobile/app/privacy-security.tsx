import React from "react";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { useRouter } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  Database,
  FileCheck2,
  Lock,
  ShieldCheck,
  Smartphone,
  UserCheck,
} from "lucide-react-native";
import { DisclaimerBanner } from "../src/components/DisclaimerBanner";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../src/theme/tokens";

interface PrivacySection {
  id: string;
  title: string;
  subtitle: string;
  icon: React.ComponentType<{ size?: number; color?: string }>;
  accent: string;
  lightBg: string;
  darkBg: string;
  darkAccent: string;
  points: string[];
}

const SECTIONS: PrivacySection[] = [
  {
    id: "rx-zero-storage",
    title: "صور الروشتات لا تُخزّن أبداً",
    subtitle: "معالجة لحظية في الذاكرة فقط",
    icon: Camera,
    accent: "#1F7A4C",
    lightBg: "#E5F5EC",
    darkBg: "#1B3829",
    darkAccent: "#7BD8A6",
    points: [
      "تُقرأ صورة الروشتة لحظياً لاستخراج أسماء الأدوية فقط ثم تُحذف فوراً من الذاكرة (RAM).",
      "لا نحتفظ بأي نسخ من صورك على خوادم دوائي أو في أي قاعدة بيانات خارجية.",
      "يتم فحص نوع وحجم الصورة أمنياً (حتى 8 ميجابايت) قبل المعالجة لحماية الخدمة.",
    ],
  },
  {
    id: "account-encryption",
    title: "حماية حسابك وأدويتك",
    subtitle: "عزل كامل وتشفير من الطرف للطرف",
    icon: Lock,
    accent: "#1B6CA8",
    lightBg: "#E6F3FC",
    darkBg: "#1A3042",
    darkAccent: "#7CC4F8",
    points: [
      "قائمة أدويتك وجرعاتك وحساسياتك محمية بسياسات عزل الصفوف (Row-Level Security) فلا يراها غيرك.",
      "جميع الاتصالات مشفّرة بالكامل عبر HTTPS/TLS، وتُحفظ جلستك داخل المخزن المشفّر للجهاز.",
      "يمكنك استخدام التطبيق بالكامل كزائر بدون تسجيل حساب مع حفظ بياناتك محلياً على جهازك فقط.",
    ],
  },
  {
    id: "device-permissions",
    title: "صلاحيات الجهاز وتقويم جوجل",
    subtitle: "أذونات محدودة عند الحاجة فقط",
    icon: Smartphone,
    accent: "#7C3AED",
    lightBg: "#F2ECFE",
    darkBg: "#2E1F47",
    darkAccent: "#C4A7FB",
    points: [
      "الكاميرا والمعرض: تُستخدم فقط عندما تختار مسح باركود دواء أو تصوير روشتة.",
      "الموقع الجغرافي: يُستخدم لحظياً لعرض أقرب الصيدليات إليك ولا يتم تتبع حركتك أو تخزين موقعك.",
      "تقويم جوجل (اختياري): يُستخدم فقط لإضافة تذكيرات مواعيد الأدوية بموافقتك الصريحة.",
    ],
  },
  {
    id: "data-integrity",
    title: "مصادر البيانات والاستقلالية",
    subtitle: "بيانات دوائية موثوقة بدون إعلانات",
    icon: Database,
    accent: "#C46A14",
    lightBg: "#FFF1E3",
    darkBg: "#3D2915",
    darkAccent: "#F5B46E",
    points: [
      "بيانات الأدوية والبدائل والأسعار مبنية على السوق الدوائي المصري المحدث بكل حيادية.",
      "لا نبيع بياناتك الصحية ولا نشاركها مع أي جهات إعلانية أو شركات أدوية.",
      "تحذيرات التداخلات الدوائية والبدائل تهدف لمساعدتك وتنبيهك للمراجعة مع الصيدلي أو الطبيب.",
    ],
  },
  {
    id: "user-control",
    title: "تحكّمك الكامل في بياناتك",
    subtitle: "حق التعديل والحذف في أي وقت",
    icon: UserCheck,
    accent: "#0F766E",
    lightBg: "#E6F7F5",
    darkBg: "#163835",
    darkAccent: "#5EEAD4",
    points: [
      "يمكنك إضافة أو تعديل أو حذف أي دواء أو حساسية من حسابك بضغطة واحدة في أي وقت.",
      "عند تسجيل الخروج يتم مسح مفاتيح الجلسة المحلية من جهازك فوراً.",
      "مزَامنة حسابك موحدة وآمنة بين تطبيق الموبايل والموقع الإلكتروني بنفس معايير الحماية.",
    ],
  },
];

export default function PrivacySecurityScreen() {
  const router = useRouter();
  const { colors, isDark } = useTheme();

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top"]}>
      {/* Header */}
      <View style={styles.header}>
        <Pressable
          onPress={() => router.back()}
          style={[styles.backBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
        >
          <ArrowRight size={20} color={colors.onSurface} />
        </Pressable>
        <View style={{ flex: 1 }}>
          <Text style={[styles.title, { color: colors.onSurface }]}>الخصوصية والأمان</Text>
          <Text style={[styles.headerSub, { color: colors.onSurfaceVariant }]}>
            كيف يحمي «دوائي» بياناتك الصحية
          </Text>
        </View>
      </View>

      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* Hero Trust Card */}
        <View
          style={[
            styles.heroCard,
            { backgroundColor: isDark ? "#234031" : "#1E4635" },
          ]}
        >
          <View style={styles.heroBadge}>
            <ShieldCheck size={16} color="#FFFFFF" />
            <Text style={styles.heroBadgeText}>حماية طبية متعددة الطبقات</Text>
          </View>
          <Text style={styles.heroTitle}>خصوصيتك أولوية لا تقبل المساومة</Text>
          <Text style={styles.heroBody}>
            صُمّم «دوائي» ليكون دليلك الآمن للدواء في مصر: صور روشتاتك لا تُخزّن أبداً،
            ومواعيد أدويتك محمية ومشفّرة وتبقى تحت تحكّمك الكامل.
          </Text>

          <View style={styles.quickPillars}>
            {[
              { label: "صفر تخزين للصور", icon: FileCheck2 },
              { label: "تشفير HTTPS + RLS", icon: Lock },
              { label: "بدون إعلانات", icon: CheckCircle2 },
            ].map(({ label, icon: PillarIcon }) => (
              <View key={label} style={styles.pillarChip}>
                <PillarIcon size={13} color="#D5E7DB" />
                <Text style={styles.pillarText} numberOfLines={1} textBreakStrategy="simple">
                  {label}
                </Text>
              </View>
            ))}
          </View>
        </View>

        {/* Structured Privacy Sections */}
        {SECTIONS.map((sec) => {
          const Icon = sec.icon;
          const iconColor = isDark ? sec.darkAccent : sec.accent;
          const iconBg = isDark ? sec.darkBg : sec.lightBg;

          return (
            <View
              key={sec.id}
              style={[
                styles.sectionCard,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <View style={styles.sectionHeader}>
                <View style={[styles.iconWrap, { backgroundColor: iconBg }]}>
                  <Icon size={20} color={iconColor} />
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={[styles.sectionTitle, { color: colors.onSurface }]}>
                    {sec.title}
                  </Text>
                  <Text style={[styles.sectionSub, { color: colors.onSurfaceVariant }]}>
                    {sec.subtitle}
                  </Text>
                </View>
              </View>

              <View style={styles.pointsList}>
                {sec.points.map((pt, idx) => (
                  <View key={idx} style={styles.pointRow}>
                    <View style={[styles.bullet, { backgroundColor: iconColor }]} />
                    <Text style={[styles.pointText, { color: colors.onSurface }]}>
                      {pt}
                    </Text>
                  </View>
                ))}
              </View>
            </View>
          );
        })}

        <DisclaimerBanner />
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
  title: { fontFamily: FONTS.arExtraBold, fontSize: 20, textAlign: "left" },
  headerSub: { fontFamily: FONTS.arRegular, fontSize: 12, textAlign: "left" },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingBottom: 36,
    gap: SPACING.md,
  },
  heroCard: {
    borderRadius: RADII.card,
    padding: SPACING.xl,
    gap: SPACING.sm,
  },
  heroBadge: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    alignSelf: "flex-start",
    backgroundColor: "rgba(255,255,255,0.14)",
    paddingHorizontal: 12,
    paddingVertical: 5,
    borderRadius: RADII.full,
  },
  heroBadgeText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 12,
    color: "#FFFFFF",
  },
  heroTitle: {
    fontFamily: FONTS.arExtraBold,
    fontSize: 19,
    lineHeight: 28,
    color: "#FFFFFF",
    textAlign: "left",
    marginTop: 2,
  },
  heroBody: {
    fontFamily: FONTS.arRegular,
    fontSize: 13.5,
    lineHeight: 22,
    color: "#E2EDE6",
    textAlign: "left",
  },
  quickPillars: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
    marginTop: 6,
  },
  pillarChip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    backgroundColor: "rgba(255,255,255,0.12)",
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADII.full,
  },
  pillarText: {
    fontFamily: FONTS.arSemiBold,
    fontSize: 11.5,
    color: "#F1F7F3",
  },
  sectionCard: {
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    gap: SPACING.md,
  },
  sectionHeader: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
  },
  iconWrap: {
    width: 42,
    height: 42,
    borderRadius: 14,
    alignItems: "center",
    justifyContent: "center",
  },
  sectionTitle: {
    fontFamily: FONTS.arBold,
    fontSize: 15.5,
    textAlign: "left",
  },
  sectionSub: {
    fontFamily: FONTS.arRegular,
    fontSize: 12,
    textAlign: "left",
    marginTop: 1,
  },
  pointsList: {
    gap: 8,
  },
  pointRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 10,
  },
  bullet: {
    width: 6,
    height: 6,
    borderRadius: 3,
    marginTop: 8,
  },
  pointText: {
    flex: 1,
    fontFamily: FONTS.arRegular,
    fontSize: 13,
    lineHeight: 21,
    textAlign: "left",
  },
});
