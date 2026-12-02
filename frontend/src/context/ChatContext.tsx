import {
  createContext,
  useCallback,
  useContext,
  useEffect,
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
  ChatResponse,
  ChatState,
  DrugDetail,
  DrugSummary,
} from "../types/api.ts";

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
  submitMessage: (rawMessage: string, nextState: ChatState | null) => Promise<void>;
  handleOptionSelect: (
    msgId: string,
    questionId: string,
    optionValue: string,
    optionLabel: string,
    msgState: ChatState | null,
  ) => void;
  handleNewChat: () => void;
}

const ChatContext = createContext<ChatContextValue | null>(null);

export function ChatProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatState, setChatState] = useState<ChatState | null>(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const submittingRef = useRef(false);

  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  const submitMessage = useCallback(
    async (rawMessage: string, nextState: ChatState | null) => {
      const trimmed = rawMessage.trim();
      if (trimmed.length < 1 || trimmed.length > MAX_CHAT_MESSAGE_LENGTH || submittingRef.current) {
        return;
      }
      submittingRef.current = true;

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
        const databaseSearch = nextState === null
          ? searchDrugs(trimmed, 3, controller.signal)
            .then((result) => result.items.filter((item) => item.match_score >= 70))
            .catch(() => [])
          : Promise.resolve([]);
        const [res, searchResult] = await Promise.all([
          sendChatMessage({ message: trimmed, state: nextState }, controller.signal),
          databaseSearch,
        ]);
        if (controller.signal.aborted) return;

        setDemoMode(isDemoMode());
        setChatState(res.state ?? null);

        const idsToFetch =
          res.intent === "SEARCH" ? res.drug_ids.slice(0, 3) : res.drug_ids;

        let detailedDrugs: DrugDetail[] = [];
        if (idsToFetch.length > 0) {
          const settled = await Promise.allSettled(
            idsToFetch.map((id) => getProduct(id, controller.signal)),
          );
          detailedDrugs = settled
            .filter(
              (r): r is PromiseFulfilledResult<Awaited<ReturnType<typeof getProduct>>> =>
                r.status === "fulfilled",
            )
            .map((r) => r.value);
        }

        if (controller.signal.aborted) return;

        const canUseSearchMatches = ["SEARCH", "DRUG_INFO", "ALTERNATIVES"].includes(res.intent);
        const drugCards = new Map<number, ChatDrug>();
        if (canUseSearchMatches) {
          searchResult.forEach((drug) => drugCards.set(drug.id, drug));
        }
        detailedDrugs.forEach((drug) => drugCards.set(drug.id, drug));

        const assistantMsg: ChatMessage = {
          id: `a-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          role: "assistant",
          response: res,
          drugs: [...drugCards.values()],
        };

        setMessages((prev) => [...prev, assistantMsg]);
      } catch (err) {
        if (controller.signal.aborted) return;
        const msg =
          err instanceof ApiTransportError
            ? err.message
            : "حصل خطأ. حاول تاني.";
        setError(msg);
        setInput(trimmed);
      } finally {
        if (abortRef.current === controller) {
          submittingRef.current = false;
          if (!controller.signal.aborted) setLoading(false);
        }
      }
    },
    [],
  );

  const handleOptionSelect = useCallback(
    (
      msgId: string,
      questionId: string,
      optionValue: string,
      optionLabel: string,
      msgState: ChatState | null,
    ) => {
      const baseState = msgState ?? chatState ?? { symptom_id: null, answers: {} };
      const updatedState: ChatState = {
        symptom_id: baseState.symptom_id,
        answers: {
          ...baseState.answers,
          [questionId]: optionValue,
        },
      };

      setMessages((prev) =>
        prev.map((m) =>
          m.id === msgId ? { ...m, answeredQuestionId: questionId } : m,
        ),
      );

      submitMessage(optionLabel, updatedState);
    },
    [chatState, submitMessage],
  );

  const handleNewChat = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    submittingRef.current = false;
    setLoading(false);
    setMessages([]);
    setChatState(null);
    setError(null);
    setInput("");
    setDemoMode(false);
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
        submitMessage,
        handleOptionSelect,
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
