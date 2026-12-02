import type { ChatRequest, ChatResponse, ChatState, HealthProfile } from "../types/api.ts";

export interface ChatSession {
  activeQuestionId: string | null;
  recommendedDrugIds: number[];
}

export function emptyChatSession(): ChatSession {
  return { activeQuestionId: null, recommendedDrugIds: [] };
}

export function chatRequest(
  message: string,
  state: ChatState | null,
  session: ChatSession,
  healthProfile: HealthProfile | null,
): ChatRequest {
  return {
    message,
    // A stale callback or message card cannot revive a finished screening.
    state: session.activeQuestionId === null ? null : state,
    ...(session.recommendedDrugIds.length > 0
      ? { recommended_drug_ids: [...session.recommendedDrugIds] }
      : {}),
    ...(healthProfile ? { health_profile: { ...healthProfile } } : {}),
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
  return {
    session: { activeQuestionId, recommendedDrugIds },
    // Terminal answers remain in the transcript, never in the next request.
    state: activeQuestionId === null ? null : (response.state ?? null),
  };
}
