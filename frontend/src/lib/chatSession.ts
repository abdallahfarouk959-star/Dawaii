import type {
  AccountContext,
  ChatHistoryTurn,
  ChatRequest,
  ChatResponse,
  ChatState,
  HealthProfile,
} from "../types/api.ts";

export interface ChatSession {
  activeQuestionId: string | null;
  recommendedDrugIds: number[];
  lastMentionedDrugIds: number[];
}

export function emptyChatSession(): ChatSession {
  return { activeQuestionId: null, recommendedDrugIds: [], lastMentionedDrugIds: [] };
}

export function chatRequest(
  message: string,
  state: ChatState | null,
  session: ChatSession,
  healthProfile: HealthProfile | null,
  accountContext: AccountContext | null = null,
  history: ChatHistoryTurn[] = [],
): ChatRequest {
  return {
    message,
    // A stale callback or message card cannot revive a finished screening.
    state: session.activeQuestionId === null ? null : state,
    ...(session.recommendedDrugIds.length > 0
      ? { recommended_drug_ids: [...session.recommendedDrugIds] }
      : {}),
    ...(session.lastMentionedDrugIds.length > 0
      ? { last_mentioned_drug_ids: [...session.lastMentionedDrugIds] }
      : {}),
    ...(history.length > 0 ? { history: history.slice(-6) } : {}),
    ...(healthProfile ? { health_profile: { ...healthProfile } } : {}),
    ...(accountContext ? { account_context: { ...accountContext } } : {}),
  };
}

export function chatSessionAfterResponse(
  response: ChatResponse,
  previous: ChatSession,
): { session: ChatSession; state: ChatState | null } {
  const activeQuestionId = response.next_question?.id ?? null;
  const recommendedDrugIds = response.intent === "SYMPTOM_GUIDE"
    // A fresh screening retires the previous episode's product context.
    ? (activeQuestionId === null ? [...response.drug_ids] : [])
    : [...previous.recommendedDrugIds];
  const lastMentionedDrugIds =
    !response.refused && ["DRUG_INFO", "ALTERNATIVES"].includes(response.intent) && response.drug_ids.length > 0
      ? [...response.drug_ids]
      : [...previous.lastMentionedDrugIds];
  return {
    session: { activeQuestionId, recommendedDrugIds, lastMentionedDrugIds },
    // Terminal answers remain in the transcript, never in the next request.
    state: activeQuestionId === null ? null : (response.state ?? null),
  };
}
