import React, { useMemo, useRef, useState } from "react";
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
import {
  ArrowRight,
  Bot,
  ChevronLeft,
  RotateCcw,
  Send,
  Sparkles,
} from "lucide-react-native";
import { DawaiApiError, dawaiApi } from "../src/api/dawaiClient";
import type {
  ChatResponse,
  ChatState,
  DrugDetail,
  HealthProfile,
  NextQuestion,
} from "../src/api/types";
import { DawaiMascotAvatar } from "../src/components/AskDawaiFloatingMascot";
import { DisclaimerBanner } from "../src/components/DisclaimerBanner";
import { useMedications } from "../src/context/MedicationsContext";
import { useTheme } from "../src/theme/ThemeContext";
import { FONTS, RADII, SPACING } from "../src/theme/tokens";
import { formatPriceEgp } from "../src/utils/drugDisplay";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: ChatResponse;
  drugs?: DrugDetail[];
  isFallback?: boolean;
}

const SUGGESTIONS = [
  "سعر اوجمنتين 1 جم",
  "بديل بانادول اكسترا",
  "معلومات عن كونكور 5",
  "عندي صداع",
];

async function catalogFallbackChat(message: string): Promise<ChatResponse> {
  const q = message.trim().toLowerCase();
  const base: ChatResponse = {
    intent: "SEARCH",
    answer: null,
    drug_ids: [],
    refused: false,
    refusal_reason: null,
    next_question: null,
    state: null,
    sources: [],
    disclaimer: {
      message_ar:
        "هذه المعلومات استرشادية فقط ولا تغني عن استشارة الطبيب أو الصيدلي.",
      message_en:
        "For guidance only. Consult your doctor or pharmacist before changing any medicine.",
    },
  };

  if (q.includes("اموت") || q.includes("انتحر")) {
    return {
      ...base,
      intent: "CRISIS",
      answer:
        "لو بتمر بأزمة نفسية صعبة، من فضلك اطلب المساعدة من شخص قريب منك أو توجه لأقرب طوارئ فوراً.",
      refused: true,
      refusal_reason: "CRISIS",
    };
  }
  if (["اتنفس", "صدر", "طوارئ", "نزيف"].some((t) => q.includes(t))) {
    return {
      ...base,
      intent: "EMERGENCY",
      answer:
        "دي أعراض طارئة تستدعي التدخل الطبي الفوري. توجه لأقرب مستشفى طوارئ أو اتصل بالإسعاف فوراً.",
      refused: true,
      refusal_reason: "EMERGENCY",
    };
  }
  if (["حباية", "جرعة", "كام قرص"].some((t) => q.includes(t))) {
    return {
      ...base,
      intent: "REFUSE",
      answer:
        "مقدرش أحدد الجرعة المناسبة لحالتك. من فضلك راجع الطبيب أو الصيدلي لتحديد الجرعة الآمنة.",
      refused: true,
      refusal_reason: "DOSE",
    };
  }

  const cleaned = q
    .replace(/^(?:سعر|بديل|مثيل|معلومات عن|ايه هو|ما هو)\s+/, "")
    .trim();

  if (cleaned.length >= 2) {
    try {
      const res = await dawaiApi.searchDrugs({
        q: cleaned,
        limit: 4,
        hide_unavailable: true,
      });
      if (res.items.length > 0) {
        const top = res.items[0];
        if (q.includes("بديل") || q.includes("مثيل")) {
          return {
            ...base,
            intent: "ALTERNATIVES",
            answer: `لقيت دواء «${top.name_ar ?? top.name_en}». اضغط على الكارت بالأسفل لعرض البدائل والمثائل المطابقة (Grade A) مرتبة من الأرخص.`,
            drug_ids: res.items.slice(0, 3).map((d) => d.id),
          };
        }
        return {
          ...base,
          intent: "DRUG_INFO",
          answer: `لقيت ${res.items.length} نتيجة مطابقة لـ «${cleaned}». اضغط على أي دواء لعرض السعر والنشرة العربية الكاملة والبدائل:`,
          drug_ids: res.items.slice(0, 3).map((d) => d.id),
        };
      }
    } catch {
      // ignore search fallback error
    }
  }

  return {
    ...base,
    intent: "SYMPTOM_GUIDE",
    answer:
      "المساعد الصيدلي الذكي (RAG) جاهز ومربوط تلقائياً بالسيرفر على /api/v1/chat، وبمجرد تفعيله على السيرفر هيرد على أسئلة الأعراض مباشرة. دلوقتي تقدر تسألني عن اسم أي دواء أو سعره أو بديله في السوق المصري!",
  };
}

export default function ChatScreen() {
  const router = useRouter();
  const { colors } = useTheme();
  const { profile, medications } = useMedications();
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);

  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "أهلاً بك في مساعد دوائي الذكي! اسألني عن أي دواء في السوق المصري، سعره، بدائله، أو استفسر عن الأعراض البسيطة.",
    },
  ]);
  const [input, setInput] = useState("");
  const [chatState, setChatState] = useState<ChatState | null>(null);
  const [recommendedIds, setRecommendedIds] = useState<number[]>([]);
  const [sending, setSending] = useState(false);

  const healthProfile = useMemo<HealthProfile>(
    () => ({
      adult_confirmed: "unknown",
      allergies: profile.allergies.length > 0 ? "yes" : "unknown",
      chronic_conditions: profile.chronic_conditions.length > 0 ? "yes" : "unknown",
      regular_medicines: medications.length > 0 ? "yes" : "unknown",
    }),
    [medications.length, profile.allergies.length, profile.chronic_conditions.length]
  );

  const scrollToEnd = () => {
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);
  };

  const handleSend = async (rawText: string, overrideState?: ChatState | null) => {
    const message = rawText.trim();
    if (!message || sending) return;

    const userTurn: ChatTurn = {
      id: `u_${Date.now()}`,
      role: "user",
      text: message,
    };
    setTurns((prev) => [...prev, userTurn]);
    setInput("");
    setSending(true);
    scrollToEnd();

    let response: ChatResponse;
    let isFallback = false;

    try {
      response = await dawaiApi.sendChatMessage({
        message,
        state: overrideState !== undefined ? overrideState : chatState,
        recommended_drug_ids: recommendedIds.length > 0 ? recommendedIds : undefined,
        health_profile: healthProfile,
      });
    } catch (err) {
      if (
        err instanceof DawaiApiError &&
        (err.status === 501 || err.status === 503 || err.status === 0)
      ) {
        response = await catalogFallbackChat(message);
        isFallback = true;
      } else {
        setTurns((prev) => [
          ...prev,
          {
            id: `e_${Date.now()}`,
            role: "assistant",
            text:
              err instanceof Error
                ? err.message
                : "تعذر الاتصال بمساعد دوائي حالياً. حاول مرة أخرى.",
          },
        ]);
        setSending(false);
        scrollToEnd();
        return;
      }
    }

    setChatState(response.state);
    if (response.drug_ids.length > 0) {
      setRecommendedIds(response.drug_ids.slice(0, 6));
    }

    let drugs: DrugDetail[] = [];
    if (response.drug_ids.length > 0) {
      const settled = await Promise.allSettled(
        response.drug_ids.slice(0, 4).map((id) => dawaiApi.getDrugDetail(id))
      );
      drugs = settled
        .filter((r): r is PromiseFulfilledResult<DrugDetail> => r.status === "fulfilled")
        .map((r) => r.value);
    }

    const replyText =
      response.answer ||
      response.next_question?.text_ar ||
      response.question_group?.[0]?.text_ar ||
      "تم استلام رسالتك.";

    setTurns((prev) => [
      ...prev,
      {
        id: `a_${Date.now()}`,
        role: "assistant",
        text: replyText,
        response,
        drugs,
        isFallback,
      },
    ]);
    setSending(false);
    scrollToEnd();
  };

  const handleOptionPress = (question: NextQuestion, optionValue: string, optionLabel: string) => {
    const nextState: ChatState = {
      symptom_id: chatState?.symptom_id ?? null,
      answers: {
        ...(chatState?.answers ?? {}),
        [question.id]: optionValue,
      },
    };
    setChatState(nextState);
    handleSend(optionLabel, nextState);
  };

  const handleReset = () => {
    setChatState(null);
    setRecommendedIds([]);
    setTurns([
      {
        id: `welcome_${Date.now()}`,
        role: "assistant",
        text: "بدأت محادثة جديدة! اسألني عن أي دواء أو بدائله أو الأعراض.",
      },
    ]);
  };

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: colors.surface }]} edges={["top", "bottom"]}>
      {/* Top Bar */}
      <View style={[styles.topBar, { borderBottomColor: colors.outline }]}>
        <Pressable
          onPress={() => router.back()}
          style={[styles.iconBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
        >
          <ArrowRight size={20} color={colors.primary} />
        </Pressable>
        <DawaiMascotAvatar size={40} />
        <View style={{ flex: 1 }}>
          <Text style={[styles.title, { color: colors.onSurface }]}>اسأل دوائي</Text>
          <Text style={[styles.subtitle, { color: colors.onSurfaceVariant }]}>
            المساعد الصيدلي الذكي · جاهز للإجابة
          </Text>
        </View>
        <Pressable
          onPress={handleReset}
          accessibilityLabel="محادثة جديدة"
          style={[styles.iconBtn, { backgroundColor: colors.card, borderColor: colors.outline }]}
        >
          <RotateCcw size={18} color={colors.primary} />
        </Pressable>
      </View>

      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === "ios" ? "padding" : "height"}
      >
        <ScrollView
          ref={scrollRef}
          contentContainerStyle={styles.chatScroll}
          keyboardShouldPersistTaps="handled"
        >
          <DisclaimerBanner />

          {turns.map((turn) => {
            const isUser = turn.role === "user";
            const questions: NextQuestion[] = [];
            if (turn.response?.question_group?.length) {
              questions.push(...turn.response.question_group);
            } else if (turn.response?.next_question) {
              questions.push(turn.response.next_question);
            }

            return (
              <View
                key={turn.id}
                style={[styles.msgGroup, isUser ? styles.msgUserAlign : styles.msgBotAlign]}
              >
                <View
                  style={[
                    styles.bubble,
                    isUser
                      ? { backgroundColor: colors.primary }
                      : {
                          backgroundColor: colors.card,
                          borderColor: colors.outline,
                          borderWidth: 1,
                        },
                  ]}
                >
                  {!isUser ? (
                    <View style={styles.botBadgeRow}>
                      <Bot size={14} color={colors.primary} />
                      <Text style={[styles.botLabel, { color: colors.primary }]}>
                        دوائي{turn.isFallback ? " · بحث الكتالوج" : ""}
                      </Text>
                    </View>
                  ) : null}
                  <Text
                    style={[
                      styles.bubbleText,
                      { color: isUser ? colors.onPrimary : colors.onSurface },
                    ]}
                  >
                    {turn.text}
                  </Text>

                  {/* Interactive Triage Questions from RAG */}
                  {questions.map((q) => (
                    <View key={q.id} style={styles.questionBox}>
                      {q.text_ar !== turn.text ? (
                        <Text style={[styles.qTitle, { color: colors.onSurface }]}>
                          {q.text_ar}
                        </Text>
                      ) : null}
                      <View style={styles.optionsWrap}>
                        {q.options.map((opt) => (
                          <Pressable
                            key={opt.value}
                            onPress={() => handleOptionPress(q, opt.value, opt.label_ar)}
                            style={[
                              styles.optionChip,
                              {
                                backgroundColor: colors.surfaceLow,
                                borderColor: colors.outline,
                              },
                            ]}
                          >
                            <Text style={[styles.optionText, { color: colors.primary }]}>
                              {opt.label_ar}
                            </Text>
                          </Pressable>
                        ))}
                      </View>
                    </View>
                  ))}

                  {/* Matched Drug Cards */}
                  {turn.drugs && turn.drugs.length > 0 ? (
                    <View style={styles.drugsList}>
                      {turn.drugs.map((drug) => (
                        <Pressable
                          key={drug.id}
                          onPress={() => router.push(`/drugs/${drug.id}`)}
                          style={[
                            styles.miniDrugCard,
                            {
                              backgroundColor: colors.surface,
                              borderColor: colors.outline,
                            },
                          ]}
                        >
                          <View style={{ flex: 1 }}>
                            <Text
                              style={[styles.miniDrugName, { color: colors.onSurface }]}
                              numberOfLines={1}
                            >
                              {drug.name_ar || drug.name_en}
                            </Text>
                            <Text style={[styles.miniDrugPrice, { color: colors.primary }]}>
                              {formatPriceEgp(drug.price_egp)}
                            </Text>
                          </View>
                          <ChevronLeft size={16} color={colors.primary} />
                        </Pressable>
                      ))}
                    </View>
                  ) : null}

                  {/* Reviewed Sources */}
                  {turn.response?.sources && turn.response.sources.length > 0 ? (
                    <View style={styles.sourcesRow}>
                      {turn.response.sources.map((s, idx) => (
                        <Text
                          key={`${s.name}_${idx}`}
                          style={[styles.sourceText, { color: colors.onSurfaceVariant }]}
                        >
                          المصدر: {s.name}
                        </Text>
                      ))}
                    </View>
                  ) : null}
                </View>
              </View>
            );
          })}

          {sending ? (
            <View style={[styles.msgGroup, styles.msgBotAlign]}>
              <View
                style={[
                  styles.bubble,
                  {
                    backgroundColor: colors.card,
                    borderColor: colors.outline,
                    borderWidth: 1,
                    flexDirection: "row",
                    alignItems: "center",
                    gap: 8,
                  },
                ]}
              >
                <ActivityIndicator size="small" color={colors.primary} />
                <Text style={[styles.botLabel, { color: colors.onSurfaceVariant }]}>
                  دوائي يكتب الرد...
                </Text>
              </View>
            </View>
          ) : null}

          {turns.length <= 1 ? (
            <View style={styles.suggestionsWrap}>
              <View style={styles.botBadgeRow}>
                <Sparkles size={14} color={colors.primary} />
                <Text style={[styles.botLabel, { color: colors.onSurfaceVariant }]}>
                  جرّب تسألني:
                </Text>
              </View>
              <View style={styles.optionsWrap}>
                {SUGGESTIONS.map((s) => (
                  <Pressable
                    key={s}
                    onPress={() => handleSend(s)}
                    style={[
                      styles.optionChip,
                      { backgroundColor: colors.card, borderColor: colors.outline },
                    ]}
                  >
                    <Text style={[styles.optionText, { color: colors.primary }]}>{s}</Text>
                  </Pressable>
                ))}
              </View>
            </View>
          ) : null}
        </ScrollView>

        {/* Bottom Composer */}
        <View
          style={[
            styles.composerBar,
            { backgroundColor: colors.card, borderTopColor: colors.outline },
          ]}
        >
          <TextInput
            value={input}
            onChangeText={setInput}
            placeholder="اكتب سؤالك عن أي دواء أو عرض..."
            placeholderTextColor={colors.onSurfaceVariant}
            style={[
              styles.input,
              {
                backgroundColor: colors.surface,
                borderColor: colors.outline,
                color: colors.onSurface,
              },
            ]}
            multiline
            maxLength={500}
            returnKeyType="send"
            onSubmitEditing={() => handleSend(input)}
          />
          <Pressable
            onPress={() => handleSend(input)}
            disabled={sending || input.trim().length === 0}
            style={[
              styles.sendBtn,
              {
                backgroundColor:
                  sending || input.trim().length === 0 ? colors.outline : colors.primary,
              },
            ]}
          >
            <Send size={18} color={colors.onPrimary} />
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  topBar: {
    flexDirection: "row",
    alignItems: "center",
    gap: SPACING.md,
    paddingHorizontal: SPACING.xxl,
    paddingVertical: SPACING.md,
    borderBottomWidth: 1,
  },
  iconBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  title: { fontFamily: FONTS.arExtraBold, fontSize: 18, textAlign: "left" },
  subtitle: { fontFamily: FONTS.arRegular, fontSize: 11, textAlign: "left" },
  chatScroll: {
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    gap: SPACING.md,
  },
  msgGroup: { maxWidth: "88%" },
  msgUserAlign: { alignSelf: "flex-start" },
  msgBotAlign: { alignSelf: "flex-end" },
  bubble: {
    borderRadius: RADII.card,
    padding: SPACING.md,
    gap: 8,
  },
  botBadgeRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  botLabel: { fontFamily: FONTS.arBold, fontSize: 12 },
  bubbleText: {
    fontFamily: FONTS.arRegular,
    fontSize: 14,
    lineHeight: 22,
    textAlign: "left",
  },
  questionBox: { gap: 8, marginTop: 4 },
  qTitle: { fontFamily: FONTS.arBold, fontSize: 13, textAlign: "left" },
  optionsWrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  optionChip: {
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 13,
    paddingVertical: 7,
  },
  optionText: { fontFamily: FONTS.arSemiBold, fontSize: 13 },
  drugsList: { gap: 8, marginTop: 4 },
  miniDrugCard: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: 12,
    paddingVertical: 9,
  },
  miniDrugName: { fontFamily: FONTS.arBold, fontSize: 13, textAlign: "left" },
  miniDrugPrice: { fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  sourcesRow: { marginTop: 2, gap: 2 },
  sourceText: { fontFamily: FONTS.arRegular, fontSize: 11, textAlign: "left" },
  suggestionsWrap: { gap: 8, marginTop: 8 },
  composerBar: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: SPACING.sm,
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.sm,
    borderTopWidth: 1,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 110,
    borderWidth: 1,
    borderRadius: 22,
    paddingHorizontal: 16,
    paddingVertical: 10,
    fontFamily: FONTS.arRegular,
    fontSize: 14,
    textAlign: "right",
  },
  sendBtn: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: "center",
    justifyContent: "center",
  },
});
