import type {
  CategoryDrugPage,
  DrugCategory,
  AlternativesResponse,
  ChatRequest,
  ChatResponse,
  Disclaimer,
  DrugDetail,
  Envelope,
  ErrorDetail,
  ErrorEnvelope,
  NearbyPharmaciesResponse,
  PharmacyArea,
  ScanResultData,
  SearchFilters,
  SearchItem,
  SearchResponse,
} from "../types/api.ts";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1")
  .replace(/\/+$/, "");

let demoMode = false;
export function isDemoMode(): boolean {
  return demoMode;
}

export class ApiTransportError extends Error {
  constructor(
    message: string,
    public readonly statusCode: number | null,
    public readonly retryable: boolean,
    public readonly code: string = "NETWORK_ERROR",
    public readonly details: ErrorDetail[] = [],
  ) {
    super(message);
    this.name = "ApiTransportError";
  }
}

function isErrorEnvelope(value: unknown): value is ErrorEnvelope {
  if (typeof value !== "object" || value === null || !("success" in value) ||
      value.success !== false || !("error" in value)) return false;
  const error = value.error;
  return typeof error === "object" && error !== null &&
    "code" in error && typeof error.code === "string" &&
    "message" in error && typeof error.message === "string";
}

async function fetchApi<T>(
  path: string,
  signal?: AbortSignal,
  init?: RequestInit,
  timeoutMs = 10_000,
): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      signal: AbortSignal.any([
        ...(signal ? [signal] : []),
        AbortSignal.timeout(timeoutMs),
      ]),
    });
  } catch (error) {
    signal?.throwIfAborted();
    throw new ApiTransportError(
      error instanceof Error ? error.message : "تعذر الاتصال بالخادم.",
      null,
      true,
    );
  }

  const payload: unknown = await response.json().catch(() => null);
  signal?.throwIfAborted();
  if (isErrorEnvelope(payload)) {
    throw new ApiTransportError(
      payload.error.message,
      response.status,
      response.status >= 500 || response.status === 429,
      payload.error.code,
      Array.isArray(payload.error.details) ? payload.error.details : [],
    );
  }
  if (!response.ok) {
    throw new ApiTransportError(
      `تعذر إكمال الطلب (HTTP ${response.status}).`,
      response.status,
      response.status >= 500 || response.status === 429,
      "HTTP_ERROR",
    );
  }
  if (typeof payload !== "object" || payload === null ||
      !("success" in payload) || payload.success !== true || !("data" in payload)) {
    throw new ApiTransportError("استجابة الخادم غير صالحة.", response.status, false, "INVALID_RESPONSE");
  }
  return (payload as Envelope<T>).data;
}

async function withDemoFallback<T>(
  fetcher: () => Promise<T>,
  mocker: () => Promise<T>,
  signal?: AbortSignal,
): Promise<T> {
  try {
    const result = await fetcher();
    demoMode = false;
    return result;
  } catch (error) {
    signal?.throwIfAborted();
    if (!(error instanceof ApiTransportError) ||
        (error.statusCode !== null &&
          !(error.statusCode === 501 && error.code === "NOT_IMPLEMENTED"))) {
      throw error;
    }
    const result = await mocker();
    signal?.throwIfAborted();
    demoMode = true;
    return result;
  }
}

export function searchDrugs(
  query: string,
  limit = 10,
  signal?: AbortSignal,
  filters: SearchFilters = {},
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  if (filters.dosage_form?.trim()) params.set("dosage_form", filters.dosage_form.trim());
  if (filters.max_price !== undefined) params.set("max_price", String(filters.max_price));
  if (filters.exclude_ingredient?.trim()) params.set("exclude_ingredient", filters.exclude_ingredient.trim());
  if (filters.in_core_only !== undefined) params.set("in_core_only", String(filters.in_core_only));
  if (filters.hide_unavailable !== undefined) params.set("hide_unavailable", String(filters.hide_unavailable));
  return fetchApi<SearchResponse>(`/drugs/search?${params}`, signal);
}

function drugPath(drugId: number): string {
  if (!Number.isSafeInteger(drugId) || drugId < 1) {
    throw new ApiTransportError("Drug not found.", 404, false, "DRUG_NOT_FOUND");
  }
  return `/drugs/${drugId}`;
}

export function getProduct(drugId: number, signal?: AbortSignal): Promise<DrugDetail> {
  return fetchApi<DrugDetail>(drugPath(drugId), signal);
}

export function getDrugByBarcode(barcode: string, signal?: AbortSignal): Promise<DrugDetail> {
  return fetchApi<DrugDetail>(`/drugs/by-barcode/${encodeURIComponent(barcode)}`, signal);
}

export function getAlternatives(
  drugId: number,
  signal?: AbortSignal,
): Promise<AlternativesResponse> {
  return fetchApi<AlternativesResponse>(`${drugPath(drugId)}/alternatives`, signal);
}

export function getDrugCategories(signal?: AbortSignal): Promise<DrugCategory[]> {
  return fetchApi<DrugCategory[]>("/categories", signal);
}

export function getCategoryDrugs(
  slug: string,
  page = 1,
  limit = 20,
  coreOnly = true,
  signal?: AbortSignal,
): Promise<CategoryDrugPage> {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
    core_only: String(coreOnly),
  });
  return fetchApi<CategoryDrugPage>(
    `/categories/${encodeURIComponent(slug)}/drugs?${params}`,
    signal,
  );
}

export function getNearbyPharmacies(
  lat: number,
  lon: number,
  radius = 3000,
  limit = 30,
  signal?: AbortSignal,
): Promise<NearbyPharmaciesResponse> {
  const params = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radius: String(radius),
    limit: String(limit),
  });
  return fetchApi<NearbyPharmaciesResponse>(`/pharmacies/nearby?${params}`, signal, undefined, 40_000);
}

export function searchPharmacyAreas(
  query: string,
  signal?: AbortSignal,
): Promise<PharmacyArea[]> {
  const params = new URLSearchParams({ q: query });
  return fetchApi<PharmacyArea[]>(`/pharmacies/areas?${params}`, signal, undefined, 15_000);
}

// Resolve demo references through the real catalog so their IDs remain navigable.
// Offline demos show text and search actions rather than inventing catalog IDs.
async function demoSearch(query: string, signal?: AbortSignal): Promise<SearchItem[]> {
  try {
    const result = await searchDrugs(query, 3, signal);
    return result.items.filter((item) => item.match_score >= 70);
  } catch (error) {
    signal?.throwIfAborted();
    if (error instanceof ApiTransportError) return [];
    throw error;
  }
}

async function mockScanRx(signal?: AbortSignal): Promise<ScanResultData> {
  const names = ["Paracetamol 500", "Metformin 500", "Amlodipine 5"];
  const lines = await Promise.all(names.map(async (name) => {
    const candidates = await demoSearch(name, signal);
    const matched = candidates[0];
    return {
      raw_text: name,
      confidence: 0.85,
      ambiguous: true,
      matched_product_id: matched?.id ?? null,
      matched_name_ar: matched?.name_ar ?? null,
      matched_name_en: matched?.name_en ?? null,
      candidates,
      suggested_action: matched ? "navigate" as const : "search" as const,
    };
  }));
  return { lines, image_hash: crypto.randomUUID() };
}

export function scanPrescription(file: File, signal?: AbortSignal): Promise<ScanResultData> {
  const body = new FormData();
  body.append("image", file);
  return withDemoFallback(
    () => fetchApi<ScanResultData>("/rx/extract", signal, { method: "POST", body }),
    () => mockScanRx(signal),
    signal,
  );
}

const DEMO_DISCLAIMER: Disclaimer = {
  message_ar: "هذه المعلومات استرشادية فقط ولا تغني عن استشارة الطبيب أو الصيدلي.",
  message_en: "For guidance only. Consult your doctor or pharmacist before changing any medicine.",
};

async function mockChat(payload: ChatRequest, signal?: AbortSignal): Promise<ChatResponse> {
  const q = payload.message.trim().toLowerCase();
  const base: ChatResponse = {
    intent: "SEARCH",
    answer: null,
    drug_ids: [],
    refused: false,
    refusal_reason: null,
    next_question: null,
    state: null,
    sources: [],
    disclaimer: DEMO_DISCLAIMER,
  };
  if (q.includes("اموت") || q.includes("انتحر")) {
    return {
      ...base,
      intent: "CRISIS",
      answer: "لو بتمر بأزمة نفسية صعبة، من فضلك اطلب المساعدة من شخص قريب منك أو توجه لأقرب طوارئ.",
      refused: true,
      refusal_reason: "CRISIS",
    };
  }
  if (["اتنفس", "صدر", "طوارئ", "نزيف"].some((term) => q.includes(term))) {
    return {
      ...base,
      intent: "EMERGENCY",
      answer: "دي أعراض طارئة تستدعي التدخل الطبي الفوري. توجه لأقرب مستشفى طوارئ أو اتصل بالإسعاف فوراً.",
      refused: true,
      refusal_reason: "EMERGENCY",
    };
  }
  if (["حباية", "جرعة", "كام قرص"].some((term) => q.includes(term))) {
    return {
      ...base,
      intent: "REFUSE",
      answer: "مقدرش أحدد الجرعة المناسبة لحالتك. من فضلك راجع الطبيب أو الصيدلي لتحديد الجرعة الآمنة.",
      refused: true,
      refusal_reason: "DOSE",
    };
  }
  if (["صداع", "سخونية", "كحة"].some((term) => q.includes(term)) || payload.state !== null) {
    return {
      ...base,
      intent: "SYMPTOM_GUIDE",
      answer: "ميزة دليل الأعراض غير متاحة حالياً. لو الأعراض مستمرة أو شديدة، استشر الطبيب أو الصيدلي.",
      refused: true,
      refusal_reason: "SYMPTOM_UNAVAILABLE",
    };
  }
  const query = q.replace(/^(?:سعر|بديل|مثيل|معلومات عن)\s+/, "").trim();
  const matched = query.length >= 2 ? await demoSearch(query, signal) : [];
  const target = matched[0];
  if ((q.includes("بديل") || q.includes("مثيل")) && target) {
    return {
      ...base,
      intent: "ALTERNATIVES",
      answer: `تقدر تشوف البدائل المتاحة لدواء ${target.name_ar ?? target.name_en} من صفحة التفاصيل.`,
      drug_ids: [target.id],
    };
  }
  if (matched.length === 1 && target) {
    return {
      ...base,
      intent: "DRUG_INFO",
      answer: `الاسم: ${target.name_ar ?? target.name_en}\nالسعر: ${target.price_egp === null ? "غير متاح" : `${target.price_egp} EGP`}\nالشركة: ${target.manufacturer ?? "غير محددة"}`,
      drug_ids: [target.id],
    };
  }
  return {
    ...base,
    answer: matched.length > 0
      ? "تقصد أي دواء من الأدوية التالية؟"
      : "جرب البحث باسم الدواء أو المادة الفعالة في صفحة بحث الأدوية.",
    drug_ids: matched.map((drug) => drug.id),
  };
}

export function sendChatMessage(payload: ChatRequest, signal?: AbortSignal): Promise<ChatResponse> {
  return withDemoFallback(
    () => fetchApi<ChatResponse>("/chat", signal, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
    () => mockChat(payload, signal),
    signal,
  );
}

