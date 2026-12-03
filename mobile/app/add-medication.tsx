import React, { useEffect, useMemo, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { SafeAreaView } from "react-native-safe-area-context";
import { AlertTriangle, CalendarCheck, Search, X } from "lucide-react-native";
import { dawaiApi } from "../src/api/dawaiClient";
import type { MealRelation, SearchItem } from "../src/api/types";
import { useMedications } from "../src/context/MedicationsContext";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../src/theme/tokens";
import { matchDrugAllergies } from "../src/utils/allergyMatcher";
import { formatCairoDate, formatTime12hAr, MEAL_AR } from "../src/utils/drugDisplay";

const FREQUENCY_PRESETS = [
  { count: 1, label: "مرة يومياً", times: ["09:00"] },
  { count: 2, label: "مرتين (كل 12 ساعة)", times: ["09:00", "21:00"] },
  { count: 3, label: "3 مرات (كل 8 ساعات)", times: ["08:00", "16:00", "23:00"] },
];

const DURATION_OPTIONS = [
  { key: "7", label: "7 أيام", days: 7, chronic: false },
  { key: "14", label: "14 يوم", days: 14, chronic: false },
  { key: "30", label: "شهر", days: 30, chronic: false },
  { key: "chronic", label: "علاج مستمر", days: null, chronic: true },
];

export default function AddMedicationScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{
    drugId?: string;
    nameAr?: string;
    nameEn?: string;
    strength?: string;
    form?: string;
    imageUrl?: string;
    ingredients?: string;
  }>();

  const { colors } = useTheme();
  const { addMedication, profile } = useMedications();

  const [selectedDrug, setSelectedDrug] = useState<{
    id: number | null;
    nameAr: string | null;
    nameEn: string;
    strength: string | null;
    form: string | null;
    imageUrl: string | null;
    ingredients: string[];
  } | null>(() =>
    params.nameEn
      ? {
          id: params.drugId ? Number(params.drugId) : null,
          nameAr: params.nameAr || null,
          nameEn: params.nameEn,
          strength: params.strength || null,
          form: params.form || null,
          imageUrl: params.imageUrl || null,
          ingredients: params.ingredients ? JSON.parse(params.ingredients) : [],
        }
      : null
  );

  const [searchQ, setSearchQ] = useState("");
  const [searchHits, setSearchHits] = useState<SearchItem[]>([]);
  const [searching, setSearching] = useState(false);

  const [doseInstruction, setDoseInstruction] = useState("قرص واحد");
  const [freqIdx, setFreqIdx] = useState(1);
  const [meal, setMeal] = useState<MealRelation>("AFTER_MEAL");
  const [durationKey, setDurationKey] = useState("7");
  const [syncCalendar, setSyncCalendar] = useState(true);
  const [saving, setSaving] = useState(false);

  const allergyWarning = useMemo(
    () =>
      selectedDrug
        ? matchDrugAllergies(
            {
              name_en: selectedDrug.nameEn,
              name_ar: selectedDrug.nameAr,
              active_ingredients: selectedDrug.ingredients,
            },
            profile.allergies
          )
        : null,
    [selectedDrug, profile.allergies]
  );

  useEffect(() => {
    if (selectedDrug || searchQ.trim().length < 2) {
      setSearchHits([]);
      return;
    }
    const timer = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await dawaiApi.searchDrugs({ q: searchQ.trim(), limit: 6 });
        setSearchHits(res.items);
      } catch {
        setSearchHits([]);
      } finally {
        setSearching(false);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQ, selectedDrug]);

  const handleSave = async () => {
    if (!selectedDrug) {
      Alert.alert("اختر الدواء أولاً", "ابحث عن الدواء واختره من القائمة لحفظه.");
      return;
    }
    setSaving(true);
    const freq = FREQUENCY_PRESETS[freqIdx];
    const dur = DURATION_OPTIONS.find((d) => d.key === durationKey) ?? DURATION_OPTIONS[0];
    const start = new Date();
    const startDate = formatCairoDate(start);
    let endDate: string | null = null;
    if (!dur.chronic && dur.days) {
      const end = new Date(start);
      end.setDate(start.getDate() + dur.days);
      endDate = formatCairoDate(end);
    }

    const res = await addMedication({
      drug_id: selectedDrug.id,
      drug_name_ar: selectedDrug.nameAr,
      drug_name_en: selectedDrug.nameEn,
      active_ingredients: selectedDrug.ingredients,
      strength_display: selectedDrug.strength,
      dosage_form: selectedDrug.form,
      image_url: selectedDrug.imageUrl,
      dose_instruction: doseInstruction.trim() || "جرعة واحدة",
      times_per_day: freq.count,
      dose_times: freq.times,
      meal_relation: meal,
      start_date: startDate,
      end_date: endDate,
      is_chronic: dur.chronic,
      sync_google_calendar: syncCalendar,
    });
    setSaving(false);

    if (res.calendarWarning) {
      Alert.alert("تم الحفظ", res.calendarWarning, [
        { text: "حسناً", onPress: () => router.back() },
      ]);
    } else {
      router.back();
    }
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]}>
      <View style={styles.header}>
        <Text style={[styles.title, { color: colors.onSurface }]}>إضافة دواء وجدول المنبّه</Text>
        <Pressable
          onPress={() => router.back()}
          style={[styles.closeBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
        >
          <X size={20} color={colors.onSurface} />
        </Pressable>
      </View>

      <ScrollView
        contentContainerStyle={styles.scroll}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        {/* Drug Picker */}
        <Text style={[styles.label, { color: colors.onSurface }]}>1. اختر الدواء</Text>
        {selectedDrug ? (
          <View
            style={[
              styles.selectedCard,
              { backgroundColor: colors.surfaceLow, borderColor: colors.primary },
            ]}
          >
            <View style={{ flex: 1 }}>
              <Text style={[styles.selAr, { color: colors.onSurface }]}>
                {selectedDrug.nameAr || selectedDrug.nameEn}
              </Text>
              <Text style={[styles.selEn, { color: colors.onSurfaceVariant }]}>
                {selectedDrug.nameEn}
              </Text>
            </View>
            <Pressable onPress={() => setSelectedDrug(null)}>
              <Text style={[styles.changeText, { color: colors.primary }]}>تغيير</Text>
            </Pressable>
          </View>
        ) : (
          <View style={{ gap: SPACING.sm }}>
            <View
              style={[
                styles.inputWrap,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <Search size={18} color={colors.onSurfaceVariant} />
              <TextInput
                value={searchQ}
                onChangeText={setSearchQ}
                placeholder="اكتب اسم الدواء (مثال: Concor أو Augmentin)..."
                placeholderTextColor={colors.onSurfaceVariant}
                style={[styles.input, { color: colors.onSurface }]}
              />
            </View>
            {searching ? <ActivityIndicator color={colors.primary} /> : null}
            {searchHits.map((hit) => (
              <Pressable
                key={hit.id}
                onPress={() => {
                  setSelectedDrug({
                    id: hit.id,
                    nameAr: hit.name_ar,
                    nameEn: hit.name_en,
                    strength: hit.strength_display,
                    form: hit.dosage_form,
                    imageUrl: hit.image_url,
                    ingredients: hit.active_ingredients,
                  });
                  setSearchHits([]);
                }}
                style={[
                  styles.hitRow,
                  { backgroundColor: colors.card, borderColor: colors.outline },
                ]}
              >
                <Text style={[styles.hitAr, { color: colors.onSurface }]}>
                  {hit.name_ar || hit.name_en}
                </Text>
                <Text style={[styles.hitEn, { color: colors.onSurfaceVariant }]}>
                  {hit.name_en}
                </Text>
              </Pressable>
            ))}
          </View>
        )}

        {allergyWarning ? (
          <View
            style={[
              styles.allergyWarnCard,
              { backgroundColor: colors.coralTint, borderColor: colors.coral },
            ]}
          >
            <AlertTriangle size={20} color={colors.coral} />
            <View style={{ flex: 1 }}>
              <Text style={[styles.allergyWarnTitle, { color: colors.coral }]}>
                تحذير حساسية مسجلة ({allergyWarning.allergyLabel})
              </Text>
              <Text style={[styles.allergyWarnBody, { color: colors.onSurface }]}>
                هذا الدواء يحتوي على «{allergyWarning.matchedTerm}» ويتعارض مع ملف حساسيتك. راجع الطبيب أو الصيدلي قبل إضافته أو تناوله.
              </Text>
            </View>
          </View>
        ) : null}

        {/* Dose Instruction */}
        <Text style={[styles.label, { color: colors.onSurface }]}>2. مقدار الجرعة</Text>
        <View
          style={[
            styles.inputWrap,
            { backgroundColor: colors.card, borderColor: colors.outline },
          ]}
        >
          <TextInput
            value={doseInstruction}
            onChangeText={setDoseInstruction}
            placeholder="مثال: قرص واحد، 5 مل شراب..."
            placeholderTextColor={colors.onSurfaceVariant}
            style={[styles.input, { color: colors.onSurface }]}
          />
        </View>

        {/* Frequency */}
        <Text style={[styles.label, { color: colors.onSurface }]}>3. عدد المرات يومياً</Text>
        <View style={styles.chipsWrap}>
          {FREQUENCY_PRESETS.map((p, idx) => {
            const active = freqIdx === idx;
            return (
              <Pressable
                key={p.count}
                onPress={() => setFreqIdx(idx)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: active ? colors.primary : colors.card,
                    borderColor: active ? colors.primary : colors.outline,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.chipText,
                    { color: active ? colors.onPrimary : colors.onSurface },
                  ]}
                >
                  {p.label}
                </Text>
              </Pressable>
            );
          })}
        </View>
        <Text style={[styles.timesPreview, { color: colors.onSurfaceVariant }]}>
          المواعيد: {FREQUENCY_PRESETS[freqIdx].times.map(formatTime12hAr).join("  ·  ")}
        </Text>

        {/* Meal Relation */}
        <Text style={[styles.label, { color: colors.onSurface }]}>4. العلاقة بالأكل</Text>
        <View style={styles.chipsWrap}>
          {(Object.keys(MEAL_AR) as MealRelation[]).map((k) => {
            const active = meal === k;
            return (
              <Pressable
                key={k}
                onPress={() => setMeal(k)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: active ? colors.primary : colors.card,
                    borderColor: active ? colors.primary : colors.outline,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.chipText,
                    { color: active ? colors.onPrimary : colors.onSurface },
                  ]}
                >
                  {MEAL_AR[k]}
                </Text>
              </Pressable>
            );
          })}
        </View>

        {/* Duration */}
        <Text style={[styles.label, { color: colors.onSurface }]}>5. مدة العلاج</Text>
        <View style={styles.chipsWrap}>
          {DURATION_OPTIONS.map((d) => {
            const active = durationKey === d.key;
            return (
              <Pressable
                key={d.key}
                onPress={() => setDurationKey(d.key)}
                style={[
                  styles.chip,
                  {
                    backgroundColor: active ? colors.primary : colors.card,
                    borderColor: active ? colors.primary : colors.outline,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.chipText,
                    { color: active ? colors.onPrimary : colors.onSurface },
                  ]}
                >
                  {d.label}
                </Text>
              </Pressable>
            );
          })}
        </View>

        {/* Google Calendar Sync Card */}
        <View
          style={[
            styles.calCard,
            { backgroundColor: colors.surfaceLow, borderColor: colors.outline },
          ]}
        >
          <CalendarCheck size={24} color={colors.emerald} />
          <View style={{ flex: 1 }}>
            <Text style={[styles.calTitle, { color: colors.onSurface }]}>
              إضافة تلقائية لتقويم جوجل (Google Calendar)
            </Text>
            <Text style={[styles.calSub, { color: colors.onSurfaceVariant }]}>
              تنبيه قبل كل جرعة بـ 10 دقائق على موبايلك مع مزامنة سحابية تلقائية.
            </Text>
          </View>
          <Switch
            value={syncCalendar}
            onValueChange={setSyncCalendar}
            trackColor={{ false: colors.outline, true: colors.emerald }}
            thumbColor="#FFFFFF"
          />
        </View>

        <Pressable
          onPress={handleSave}
          disabled={saving}
          style={[
            styles.saveBtn,
            { backgroundColor: colors.primary, opacity: saving ? 0.7 : 1 },
          ]}
        >
          {saving ? (
            <ActivityIndicator color={colors.onPrimary} />
          ) : (
            <Text style={[styles.saveBtnText, { color: colors.onPrimary }]}>
              حفظ الدواء وتفعيل التنبيهات
            </Text>
          )}
        </Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: SPACING.xxl,
    paddingVertical: SPACING.md,
  },
  title: { fontFamily: FONTS.arExtraBold, fontSize: 19 },
  closeBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  scroll: {
    paddingHorizontal: SPACING.xxl,
    paddingBottom: 40,
    gap: SPACING.md,
  },
  label: { fontFamily: FONTS.arBold, fontSize: 14, textAlign: "left", marginTop: 4 },
  selectedCard: {
    flexDirection: "row",
    alignItems: "center",
    borderWidth: 1.5,
    borderRadius: RADII.lg,
    padding: SPACING.md,
    gap: SPACING.sm,
  },
  selAr: { fontFamily: FONTS.arBold, fontSize: 15, textAlign: "left" },
  selEn: { fontFamily: FONTS.enSemiBold, fontSize: 12, writingDirection: "ltr", textAlign: "left" },
  changeText: { fontFamily: FONTS.arBold, fontSize: 13 },
  inputWrap: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.sm,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: SPACING.md,
    minHeight: 50,
  },
  input: { flex: 1, fontFamily: FONTS.arRegular, fontSize: 14, textAlign: "right" },
  hitRow: {
    borderWidth: 1,
    borderRadius: RADII.md,
    padding: SPACING.md,
  },
  hitAr: { fontFamily: FONTS.arBold, fontSize: 14, textAlign: "left" },
  hitEn: { fontFamily: FONTS.enSemiBold, fontSize: 12, writingDirection: "ltr", textAlign: "left" },
  allergyWarnCard: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: SPACING.sm,
    borderWidth: 1.5,
    borderRadius: RADII.lg,
    padding: SPACING.md,
  },
  allergyWarnTitle: { fontFamily: FONTS.arBold, fontSize: 13.5, textAlign: "left" },
  allergyWarnBody: { fontFamily: FONTS.arRegular, fontSize: 12.5, lineHeight: 19, textAlign: "left", marginTop: 2 },
  chipsWrap: { flexDirection: "row", flexWrap: "wrap", gap: SPACING.sm },
  chip: {
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 14,
    paddingVertical: 9,
  },
  chipText: { fontFamily: FONTS.arSemiBold, fontSize: 13 },
  timesPreview: { fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  calCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
    borderWidth: 1,
    borderRadius: RADII.card,
    padding: SPACING.lg,
    marginTop: SPACING.sm,
  },
  calTitle: { fontFamily: FONTS.arBold, fontSize: 14, textAlign: "left" },
  calSub: { fontFamily: FONTS.arRegular, fontSize: 12, lineHeight: 19, textAlign: "left" },
  saveBtn: {
    minHeight: 54,
    borderRadius: RADII.input,
    alignItems: "center",
    justifyContent: "center",
    marginTop: SPACING.sm,
  },
  saveBtnText: { fontFamily: FONTS.arBold, fontSize: 16 },
});
