import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  ApiTransportError,
  getProduct,
  isDemoMode,
  searchDrugs,
  sendChatMessage,
} from "../services/dawaiApi.ts";
import type {
  AccountContext,
  ChatHistoryTurn,
  ChatResponse,
  ChatState,
  DrugDetail,
  DrugSummary,
  HealthProfile,
} from "../types/api.ts";
import {
  browserProfileStorage,
  emptyHealthProfile,
  loadSavedHealthProfile,
  removeSavedHealthProfile,
  saveHealthProfile,
  validatedHealthProfile,
} from "../lib/healthProfile.ts";
import { groupedRedFlagAnswers, type ScreeningGroupMode } from "../lib/triageGroup.ts";
import { chatRequest, chatSessionAfterResponse, emptyChatSession } from "../lib/chatSession.ts";
import { sanitizeAccountContext } from "../lib/chatPayload.ts";
import { usePatient } from "./PatientContext.tsx";

type ChatDrug = DrugSummary & { barcode?: string | null };

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text?: string;
  response?: ChatResponse;
  drugs?: ChatDrug[];
  answeredQuestionId?: string;
}

export const MAX_CHAT_MESSAGE_LENGTH = 500;

interface ChatContextValue {
  messages: ChatMessage[];
  chatState: ChatState | null;
  input: string;
  setInput: (value: string) => void;
  loading: boolean;
  error: string | null;
  demoMode: boolean;
  isOpen: boolean;
  setIsOpen: (open: boolean) => void;
  isExpanded: boolean;
  setIsExpanded: (expanded: boolean) => void;
  healthProfileDraft: HealthProfile;
  confirmedHealthProfile: HealthProfile | null;
  hasSavedHealthProfile: boolean;
  healthProfileNotice: string | null;
  setHealthProfileField: (field: keyof HealthProfile, value: HealthProfile[keyof HealthProfile]) => void;
  confirmHealthProfile: (saveForLater: boolean) => void;
  clearHealthProfile: () => void;
  activeQuestionMessageId: string | null;
  accountContext: AccountContext | null;
  submitMessage: (rawMessage: string, nextState: ChatState | null) => Promise<boolean>;
  handleOptionSelect: (
    msgId: string,
    questionId: string,
    optionValue: string,
    optionLabel: string,
    msgState: ChatState | null,
  ) => void;
  handleScreeningGroup: (msgId: string, selectedYes: string[], mode: ScreeningGroupMode) => void;
  handleNewChat: () => void;
}

const ChatContext = createContext<ChatContextValue | null>(null);

export function ChatProvider({ children }: { children: ReactNode }) {
  // Messages and triage answers stay in memory. Only an explicitly consented,
  // minimal profile may be saved; a saved profile never authorizes its own use.
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatState, setChatState] = useState<ChatState | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const [healthProfileDraft, setHealthProfileDraft] = useState<HealthProfile>(emptyHealthProfile);
  const [confirmedHealthProfile, setConfirmedHealthProfile] = useState<HealthProfile | null>(null);
  const [hasSavedHealthProfile, setHasSavedHealthProfile] = useState(false);
  const [healthProfileNotice, setHealthProfileNotice] = useState<string | null>(null);
  const { user, profile, medications, todayDate, loading: patientLoading, dataError: patientDataError } = usePatient();

  const accountContext = useMemo<AccountContext | null>(() => {
    if (!user || patientLoading || patientDataError) return null;
    const userName = user.user_metadata.full_name;
    const activeMedications = medications.filter((medication) => medication.is_active !== false);
    return sanitizeAccountContext({
      authenticated: true,
      user_name: profile?.full_name || (typeof userName === "string" ? userName : null),
      age: profile?.age ?? null,
      chronic_conditions: profile?.chronic_conditions,
      allergies: profile?.allergies,
      medications,
      reminders: activeMedications
        .filter((medication) => medication.start_date <= todayDate &&
          (!medication.end_date || medication.end_date >= todayDate))
        .slice(0, 50)
        .map((medication) => ({
          drug_name: medication.drug_name,
          schedule_times: medication.schedule_times,
          start_date: medication.start_date,
          end_date: medication.end_date,
        })),
    });
  }, [medications, patientDataError, patientLoading, profile, todayDate, user]);

  const abortRef = useRef<AbortController | null>(null);
  const busyRef = useRef(false);
  const confirmedProfileRef = useRef<HealthProfile | null>(null);
  const sessionRef = useRef(emptyChatSession());
  const historyRef = useRef<ChatHistoryTurn[]>([]);

  const latestAssistant = [...messages].reverse().find((message) =>
    message.role === "assistant" && message.response?.intent !== "OUT_OF_SCOPE",
  );
  const activeQuestionMessageId =
    latestAssistant?.response?.next_question &&
    sessionRef.current.activeQuestionId === latestAssistant.response.next_question.id &&
    latestAssistant.answeredQuestionId !== latestAssistant.response.next_question.id
      ? latestAssistant.id
      : null;

  useEffect(() => {
    const saved = loadSavedHealthProfile(browserProfileStorage());
    setHasSavedHealthProfile(saved !== null);
    setHealthProfileDraft(saved ?? emptyHealthProfile());
    return () => abortRef.current?.abort();
  }, []);

  const setHealthProfileField = useCallback(
    (field: keyof HealthProfile, value: HealthProfile[keyof HealthProfile]) => {
      if (messages.length > 0 || busyRef.current) return;
      setHealthProfileDraft((previous) => ({ ...previous, [field]: value }));
      confirmedProfileRef.current = null;
      setConfirmedHealthProfile(null);
      setHealthProfileNotice(null);
    },
    [messages.length],
  );

  const confirmHealthProfile = useCallback(
    (saveForLater: boolean) => {
      if (messages.length > 0 || busyRef.current) return;
      const profile = validatedHealthProfile(healthProfileDraft);
      if (!profile) return;
      confirmedProfileRef.current = profile;
      setConfirmedHealthProfile(profile);
      if (saveForLater) {
        const saved = saveHealthProfile(browserProfileStorage(), profile, true);
        if (saved) setHasSavedHealthProfile(true);
        setHealthProfileNotice(
          saved
            ? "تم تأكيد الملف لهذه المحادثة وحفظه على هذا المتصفح لمدة ثلاثين يومًا. ستؤكده من جديد في المحادثة التالية."
            : "تم تأكيد الملف لهذه المحادثة فقط؛ تعذر حفظه على هذا المتصفح.",
        );
      } else {
        setHealthProfileNotice("تم تأكيد الملف لهذه المحادثة فقط دون حفظ أي تعديل في المتصفح.");
      }
    },
    [healthProfileDraft, messages.length],
  );

  const clearHealthProfile = useCallback(() => {
    const removed = removeSavedHealthProfile(browserProfileStorage());
    confirmedProfileRef.current = null;
    setConfirmedHealthProfile(null);
    setHealthProfileDraft(emptyHealthProfile());
    setHasSavedHealthProfile(false);
    setHealthProfileNotice(
      removed
        ? "تم مسح الملف المحفوظ وإيقاف إرساله مع الرسائل التالية. إجابات هذه المحادثة وعلامات الخطر تظل كما أجبت عنها."
        : "تم إيقاف استخدام الملف. تعذر الوصول لتخزين المتصفح؛ يمكنك مسحه من إعدادات الموقع.",
    );
    // Do not erase current red-flag answers when removing a saved profile.
  }, []);

  const submitMessage = useCallback(
    async (rawMessage: string, nextState: ChatState | null) => {
      const trimmed = rawMessage.trim();
      if (trimmed.length < 1 || trimmed.length > MAX_CHAT_MESSAGE_LENGTH || busyRef.current) {
        return false;
      }
      busyRef.current = true;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      const userMsg: ChatMessage = {
        id: `u-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        role: "user",
        text: trimmed,
      };

      setMessages((prev) => [...prev, userMsg]);
      setInput("");
      setError(null);
      setLoading(true);

      try {
        const requestProfile = confirmedProfileRef.current;
        const databaseSearch = nextState === null
          ? searchDrugs(trimmed, 3, controller.signal)
            .then((result) => result.items.filter((item) => item.match_score >= 70))
            .catch(() => [])
          : Promise.resolve([]);
        const [res, searchResult] = await Promise.all([
          sendChatMessage(
            chatRequest(
              trimmed,
              nextState,
              sessionRef.current,
              requestProfile,
              accountContext,
              historyRef.current,
            ),
            controller.signal,
          ),
          databaseSearch,
        ]);
        if (controller.signal.aborted || abortRef.current !== controller) return false;

        const idsToFetch =
          res.intent === "SEARCH" ? res.drug_ids.slice(0, 3) : res.drug_ids;

        let drugs: DrugDetail[] = [];
        if (idsToFetch.length > 0) {
          const settled = await Promise.allSettled(
            idsToFetch.map((id) => getProduct(id, controller.signal)),
          );
          drugs = settled
            .filter(
              (r): r is PromiseFulfilledResult<Awaited<ReturnType<typeof getProduct>>> =>
                r.status === "fulfilled",
            )
            .map((r) => r.value);
        }

        if (controller.signal.aborted || abortRef.current !== controller) return false;

        const drugCards = new Map<number, ChatDrug>();
        if (["SEARCH", "DRUG_INFO", "ALTERNATIVES"].includes(res.intent)) {
          searchResult.forEach((drug) => drugCards.set(drug.id, drug));
        }
        drugs.forEach((drug) => drugCards.set(drug.id, drug));

        setDemoMode(isDemoMode());
        const nextSession = chatSessionAfterResponse(res, sessionRef.current);
        sessionRef.current = nextSession.session;
        setChatState(nextSession.state);
        if (res.intent !== "ACCOUNT_INFO" && res.answer) {
          const nextHistory: ChatHistoryTurn[] = [
            ...historyRef.current,
            { role: "user" as const, text: trimmed.slice(0, 500) },
            { role: "assistant" as const, text: res.answer.slice(0, 550) },
          ];
          historyRef.current = nextHistory.slice(-10);
        }
        const assistantMsg: ChatMessage = {
          id: `a-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          role: "assistant",
          response: res,
          drugs: [...drugCards.values()],
        };

        setMessages((prev) => [...prev, assistantMsg]);
        return true;
      } catch (err) {
        if (
          controller.signal.aborted ||
          abortRef.current !== controller ||
          (err instanceof DOMException && err.name === "AbortError")
        ) return false;
        if (err instanceof ApiTransportError && err.statusCode === 422) {
          // A rejected state or identity hint must not be reused by later sends
          // or by stale question buttons still visible in the transcript.
          sessionRef.current = emptyChatSession();
          setChatState(null);
        }
        const msg =
          err instanceof ApiTransportError
            ? err.message
            : "حصل خطأ. حاول تاني.";
        setError(msg);
        setInput(trimmed);
        return false;
      } finally {
        if (abortRef.current === controller) {
          busyRef.current = false;
          setLoading(false);
        }
      }
    },
    [accountContext],
  );

  const handleOptionSelect = useCallback(
    (
      msgId: string,
      questionId: string,
      optionValue: string,
      optionLabel: string,
      msgState: ChatState | null,
    ) => {
      if (msgId !== activeQuestionMessageId || busyRef.current) return;
      const baseState = msgState ?? chatState ?? { symptom_id: null, answers: {} };
      const updatedState: ChatState = {
        symptom_id: baseState.symptom_id,
        answers: {
          ...baseState.answers,
          [questionId]: optionValue,
        },
      };

      void submitMessage(optionLabel, updatedState).then((succeeded) => {
        if (!succeeded) return;
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msgId ? { ...m, answeredQuestionId: questionId } : m,
          ),
        );
      });
    },
    [activeQuestionMessageId, chatState, submitMessage],
  );

  const handleScreeningGroup = useCallback(
    (msgId: string, selectedYes: string[], mode: ScreeningGroupMode) => {
      if (msgId !== activeQuestionMessageId || busyRef.current || latestAssistant?.id !== msgId) return;
      const response = latestAssistant.response;
      const questionId = response?.next_question?.id;
      const ids = (response?.question_group ?? []).map((question) => question.id);
      const patch = groupedRedFlagAnswers(ids, selectedYes, mode);
      if (!patch || !questionId) return;
      const baseState = response?.state ?? chatState ?? { symptom_id: null, answers: {} };
      // A stale group must never overwrite an answer already recorded.
      if (ids.some((id) => baseState.answers[id] !== undefined)) return;
      const updatedState: ChatState = {
        symptom_id: baseState.symptom_id,
        answers: { ...baseState.answers, ...patch },
      };
      const label = mode === "none"
        ? "قرأت القائمة ولا توجد أي من هذه العلامات"
        : mode === "selected"
          ? "أكدت العلامات المحددة وعدم وجود الباقي"
          : "مش متأكد من الإجابة عن باقي العلامات";
      void submitMessage(label, updatedState).then((succeeded) => {
        if (!succeeded) return;
        setMessages((previous) => previous.map((message) =>
          message.id === msgId ? { ...message, answeredQuestionId: questionId } : message,
        ));
      });
    },
    [activeQuestionMessageId, chatState, latestAssistant, submitMessage],
  );

  const handleNewChat = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    busyRef.current = false;
    setLoading(false);
    setMessages([]);
    setChatState(null);
    sessionRef.current = emptyChatSession();
    historyRef.current = [];
    setError(null);
    setInput("");
    setDemoMode(false);
    confirmedProfileRef.current = null;
    setConfirmedHealthProfile(null);
    const saved = loadSavedHealthProfile(browserProfileStorage());
    setHealthProfileDraft(saved ?? emptyHealthProfile());
    setHasSavedHealthProfile(saved !== null);
    setHealthProfileNotice(null);
  }, []);

  return (
    <ChatContext.Provider
      value={{
        messages,
        chatState,
        input,
        setInput,
        loading,
        error,
        demoMode,
        isOpen,
        setIsOpen,
        isExpanded,
        setIsExpanded,
        healthProfileDraft,
        confirmedHealthProfile,
        hasSavedHealthProfile,
        healthProfileNotice,
        setHealthProfileField,
        confirmHealthProfile,
        clearHealthProfile,
        activeQuestionMessageId,
        accountContext,
        submitMessage,
        handleOptionSelect,
        handleScreeningGroup,
        handleNewChat,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChat() {
  const ctx = useContext(ChatContext);
  if (!ctx) {
    throw new Error("useChat must be used within a ChatProvider");
  }
  return ctx;
}
