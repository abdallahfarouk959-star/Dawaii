import type {
  AlternativesResponse, ChatRequest, ChatResponse, DrugDetail, HealthData, SearchResponse,
} from "../types/api";
import { sanitizeChatRequest } from "./chatPayload.ts";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(public code: string, message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, init);
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError("NETWORK_ERROR", "تعذر الاتصال بالخادم. تأكد من الإنترنت وحاول تاني.", 0);
  }
  const body = await res.json().catch(() => null);
  if (!body || body.success !== true) {
    const err = body?.error;
    throw new ApiError(err?.code ?? "INTERNAL_ERROR", err?.message ?? "حصل خطأ. حاول تاني.", res.status);
  }
  return body.data as T;
}

export const api = {
  health: () => request<HealthData>("/health"),
  search: (q: string, signal?: AbortSignal) =>
    request<SearchResponse>(`/drugs/search?q=${encodeURIComponent(q)}`, { signal }),
  drug: (id: number) => request<DrugDetail>(`/drugs/${id}`),
  alternatives: (id: number) => request<AlternativesResponse>(`/drugs/${id}/alternatives`),
  chat: (req: ChatRequest) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(sanitizeChatRequest(req)),
    }),
};
