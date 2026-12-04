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
  Check,
  ChevronLeft,
  Pill,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react-native";
import { DawaiApiError, dawaiApi } from "../src/api/dawaiClient";
import type {
  AccountContext,
  ChatHistoryTurn,
  ChatResponse,
  ChatState,
  DrugDetail,
  HealthProfile,
  NextQuestion,
} from "../src/api/types";
import { DawaiMascotAvatar } from "../src/components/AskDawaiFloatingMascot";
import { DisclaimerBanner } from "../src/components/DisclaimerBanner";
import { useAuth } from "../src/context/AuthContext";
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
  "سعر اوجمنتين 1 جم كام؟",
  "عايز بديل ارخص لبنادول اكسترا",
  "هل في تداخل بين ماريفان وبروفين؟",
  "عندي برد ورشح",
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
  const { user, displayName } = useAuth();
  const { profile, medications } = useMedications();
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);
  const historyRef = useRef<ChatHistoryTurn[]>([]);

  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "أهلاً بك في «اسأل دوائي»! اسألني عن أي دواء في مصر، سعره، بدائله الأرخص، التداخلات الدوائية، أو الأعراض البسيطة — وهنبّهك تلقائياً لو فيه تعارض مع حساسياتك أو أدويتك المسجلة.",
    },
  ]);
  const [input, setInput] = useState("");
  const [chatState, setChatState] = useState<ChatState | null>(null);
  const [recommendedIds, setRecommendedIds] = useState<number[]>([]);
  const [lastMentionedIds, setLastMentionedIds] = useState<number[]>([]);
  const [selectedFlags, setSelectedFlags] = useState<Record<string, boolean>>({});
  const [answeredTurnIds, setAnsweredTurnIds] = useState<Record<string, boolean>>({});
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

  const accountContext = useMemo<AccountContext | null>(() => {
    const authenticated = Boolean(user);
    const allergies = profile.allergies.filter(Boolean).slice(0, 20);
    const chronicConditions = profile.chronic_conditions.filter(Boolean).slice(0, 20);
    if (!authenticated && allergies.length === 0 && chronicConditions.length === 0) {
      return null;
    }
    const activeMeds = medications.slice(0, 50).map((m) => ({
      drug_name: (m.drug_name_en || m.drug_name_ar || "دواء").slice(0, 200),
      active_ingredient: m.active_ingredients[0] ? m.active_ingredients[0].slice(0, 200) : null,
      product_id: typeof m.drug_id === "number" && m.drug_id > 0 ? m.drug_id : null,
      is_active: true,
      schedule_times: (m.dose_times || []).slice(0, 16),
    }));
    const reminders = medications.slice(0, 50).map((m) => ({
      drug_name: (m.drug_name_en || m.drug_name_ar || "دواء").slice(0, 200),
      schedule_times: (m.dose_times || []).slice(0, 16),
      start_date: m.start_date ? m.start_date.slice(0, 20) : null,
      end_date: m.end_date ? m.end_date.slice(0, 20) : null,
    }));
    return {
      authenticated,
      user_name: authenticated ? (profile.full_name || displayName || null) : null,
      age: null,
      chronic_conditions: chronicConditions,
      allergies,
      medications: authenticated ? activeMeds : [],
      reminders: authenticated ? reminders : [],
    };
  }, [displayName, medications, profile.allergies, profile.chronic_conditions, profile.full_name, user]);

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
      const effectiveState = overrideState !== undefined ? overrideState : chatState;
      response = await dawaiApi.sendChatMessage({
        message,
        state: effectiveState,
        recommended_drug_ids: recommendedIds.length > 0 ? recommendedIds : undefined,
        last_mentioned_drug_ids: lastMentionedIds.length > 0 ? lastMentionedIds : undefined,
        history: historyRef.current.length > 0 ? historyRef.current.slice(-6) : undefined,
        health_profile: healthProfile,
        account_context: accountContext,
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

    const activeQuestionId = response.next_question?.id ?? null;
    setChatState(activeQuestionId === null ? null : response.state);
    if (response.intent === "SYMPTOM_GUIDE") {
      setRecommendedIds(activeQuestionId === null ? response.drug_ids.slice(0, 6) : []);
    }
    if (
      !response.refused &&
      (response.intent === "DRUG_INFO" || response.intent === "ALTERNATIVES") &&
      response.drug_ids.length > 0
    ) {
      setLastMentionedIds(response.drug_ids.slice(0, 6));
    }
    if (response.intent !== "ACCOUNT_INFO" && response.answer) {
      const nextHistory: ChatHistoryTurn[] = [
        ...historyRef.current,
        { role: "user" as const, text: message.slice(0, 500) },
        { role: "assistant" as const, text: response.answer.slice(0, 550) },
      ];
      historyRef.current = nextHistory.slice(-10);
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

  const handleOptionPress = (
    turnId: string,
    question: NextQuestion,
    optionValue: string,
    optionLabel: string
  ) => {
    setAnsweredTurnIds((prev) => ({ ...prev, [turnId]: true }));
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

  const handleGroupSubmit = (
    turnId: string,
    group: NextQuestion[],
    turnState: ChatState | null,
    nonePresent: boolean
  ) => {
    setAnsweredTurnIds((prev) => ({ ...prev, [turnId]: true }));
    const baseState = turnState ?? chatState;
    const nextAnswers: Record<string, string> = { ...(baseState?.answers ?? {}) };
    group.forEach((q) => {
      nextAnswers[q.id] = nonePresent ? "no" : selectedFlags[q.id] ? "yes" : "no";
    });
    setSelectedFlags({});
    const nextState: ChatState = {
      symptom_id: baseState?.symptom_id ?? null,
      answers: nextAnswers,
    };
    setChatState(nextState);
    handleSend(
      nonePresent
        ? "قرأت القائمة ولا توجد أي من هذه العلامات"
        : "أكدت العلامات المحددة وعدم وجود الباقي",
      nextState
    );
  };

  const handleReset = () => {
    setChatState(null);
    setRecommendedIds([]);
    setLastMentionedIds([]);
    setSelectedFlags({});
    setAnsweredTurnIds({});
    historyRef.current = [];
    setTurns([
      {
        id: `welcome_${Date.now()}`,
        role: "assistant",
        text: "بدأت محادثة جديدة! اسألني عن أي دواء أو بدائله أو تداخل دوائي أو الأعراض.",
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

          {accountContext ? (
            <Pressable
              onPress={() => router.push("/profile")}
              style={[
                styles.safetyStrip,
                { backgroundColor: colors.card, borderColor: colors.outline },
              ]}
            >
              <ShieldCheck size={16} color={colors.primary} />
              <Text style={[styles.safetyStripText, { color: colors.onSurface }]} numberOfLines={1}>
                حماية ملفك مفعّلة
                {accountContext.allergies.length > 0
                  ? ` · ${accountContext.allergies.length} حساسية`
                  : ""}
                {accountContext.medications.length > 0
                  ? ` · ${accountContext.medications.length} دواء`
                  : ""}
              </Text>
              <Text style={[styles.safetyStripAction, { color: colors.primary }]}>تعديل</Text>
            </Pressable>
          ) : null}

          {turns.map((turn) => {
            const isUser = turn.role === "user";
            const groupQuestions = turn.response?.question_group ?? [];
            const singleQuestion =
              groupQuestions.length <= 1 ? turn.response?.next_question ?? null : null;
            const isAnswered = Boolean(answeredTurnIds[turn.id]);
            const hasWarning =
              !isUser &&
              (Boolean(turn.response?.refused) ||
                turn.text.includes("⚠️") ||
                turn.text.includes("توقف:"));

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
                      : hasWarning
                      ? {
                          backgroundColor: "#FEF2F2",
                          borderColor: "#FCA5A5",
                          borderWidth: 1,
                        }
                      : {
                          backgroundColor: colors.card,
                          borderColor: colors.outline,
                          borderWidth: 1,
                        },
                  ]}
                >
                  {!isUser ? (
                    <View style={styles.botBadgeRow}>
                      <Bot size={14} color={hasWarning ? "#DC2626" : colors.primary} />
                      <Text
                        style={[
                          styles.botLabel,
                          { color: hasWarning ? "#DC2626" : colors.primary },
                        ]}
                      >
                        دوائي{turn.isFallback ? " · بحث الكتالوج" : ""}
                      </Text>
                    </View>
                  ) : null}
                  <Text
                    style={[
                      styles.bubbleText,
                      {
                        color: isUser
                          ? colors.onPrimary
                          : hasWarning
                          ? "#7F1D1D"
                          : colors.onSurface,
                      },
                    ]}
                  >
                    {turn.text}
                  </Text>

                  {/* Grouped Red-Flag Checklist */}
                  {groupQuestions.length > 1 && !isAnswered ? (
                    <View style={styles.questionBox}>
                      {groupQuestions.map((q) => {
                        const checked = Boolean(selectedFlags[q.id]);
                        return (
                          <Pressable
                            key={q.id}
                            onPress={() =>
                              setSelectedFlags((prev) => ({ ...prev, [q.id]: !prev[q.id] }))
                            }
                            style={[
                              styles.checkRow,
                              {
                                backgroundColor: colors.surface,
                                borderColor: checked ? colors.primary : colors.outline,
                              },
                            ]}
                          >
                            <View
                              style={[
                                styles.checkbox,
                                {
                                  borderColor: checked ? colors.primary : colors.outline,
                                  backgroundColor: checked ? colors.primary : "transparent",
                                },
                              ]}
                            >
                              {checked ? <Check size={12} color={colors.onPrimary} /> : null}
                            </View>
                            <Text style={[styles.checkLabel, { color: colors.onSurface }]}>
                              {q.text_ar}
                            </Text>
                          </Pressable>
                        );
                      })}
                      <View style={styles.optionsWrap}>
                        <Pressable
                          onPress={() =>
                            handleGroupSubmit(turn.id, groupQuestions, turn.response?.state ?? null, true)
                          }
                          style={[
                            styles.optionChip,
                            { backgroundColor: colors.primary, borderColor: colors.primary },
                          ]}
                        >
                          <Text style={[styles.optionText, { color: colors.onPrimary }]}>
                            لا توجد أي من هذه العلامات ✓
                          </Text>
                        </Pressable>
                        <Pressable
                          onPress={() =>
                            handleGroupSubmit(turn.id, groupQuestions, turn.response?.state ?? null, false)
                          }
                          style={[
                            styles.optionChip,
                            { backgroundColor: colors.surfaceLow, borderColor: colors.outline },
                          ]}
                        >
                          <Text style={[styles.optionText, { color: colors.primary }]}>
                            تأكيد العلامات المحددة
                          </Text>
                        </Pressable>
                      </View>
                    </View>
                  ) : null}

                  {/* Single Follow-up Triage Question */}
                  {singleQuestion && !isAnswered ? (
                    <View style={styles.questionBox}>
                      {singleQuestion.text_ar !== turn.text ? (
                        <Text style={[styles.qTitle, { color: colors.onSurface }]}>
                          {singleQuestion.text_ar}
                        </Text>
                      ) : null}
                      <View style={styles.optionsWrap}>
                        {singleQuestion.options.map((opt) => (
                          <Pressable
                            key={opt.value}
                            onPress={() =>
                              handleOptionPress(turn.id, singleQuestion, opt.value, opt.label_ar)
                            }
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
                  ) : null}

                  {/* Suggested Account Actions (Eligible OTC Only) */}
                  {turn.response?.suggested_actions && turn.response.suggested_actions.length > 0 ? (
                    <View style={styles.optionsWrap}>
                      {turn.response.suggested_actions
                        .filter((a) => a.type === "add_medication")
                        .slice(0, 2)
                        .map((action) => (
                          <Pressable
                            key={`${action.type}_${action.drug_id}`}
                            onPress={() => router.push(`/drugs/${action.drug_id}`)}
                            style={[
                              styles.optionChip,
                              {
                                backgroundColor: colors.surfaceLow,
                                borderColor: colors.primary,
                                flexDirection: "row",
                                alignItems: "center",
                                gap: 5,
                              },
                            ]}
                          >
                            <Pill size={13} color={colors.primary} />
                            <Text style={[styles.optionText, { color: colors.primary }]}>
                              إضافة {action.drug_name} لأدويتي
                            </Text>
                          </Pressable>
                        ))}
                    </View>
                  ) : null}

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
  safetyStrip: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderRadius: RADII.full,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  safetyStripText: { flex: 1, fontFamily: FONTS.arSemiBold, fontSize: 12, textAlign: "left" },
  safetyStripAction: { fontFamily: FONTS.arBold, fontSize: 12 },
  checkRow: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
    borderWidth: 1,
    borderRadius: RADII.input,
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  checkbox: {
    width: 18,
    height: 18,
    borderRadius: 5,
    borderWidth: 1.5,
    alignItems: "center",
    justifyContent: "center",
    marginTop: 2,
  },
  checkLabel: { flex: 1, fontFamily: FONTS.arRegular, fontSize: 12.5, lineHeight: 19, textAlign: "left" },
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
