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
  NearbyPharmacyFilters,
  PharmacyArea,
  RxExtractResponse,
  SearchFilters,
  SearchItem,
  SearchResponse,
} from "../types/api.ts";
import { sanitizeChatRequest } from "../lib/chatPayload.ts";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, "") ||
  import.meta.env.VITE_API_BASEURL?.trim().replace(/\/+$/, "") ||
  "/api/v1";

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

function errorMessage(status: number, code: string, message?: string): string {
  const messages: Record<string, string> = {
    FILE_TOO_LARGE: "حجم الصورة أكبر من الحد المسموح. اختر صورة أصغر من ٨ ميجابايت.",
    UNSUPPORTED_MEDIA_TYPE: "صيغة الصورة غير مدعومة. اختر صورة JPEG أو PNG أو WebP.",
    LOW_IMAGE_QUALITY: "الصورة غير واضحة بما يكفي. اختر صورة أوضح وحاول مرة أخرى.",
    VISION_UNAVAILABLE: "خدمة قراءة الروشتات غير متاحة حاليًا. حاول لاحقًا أو ابحث يدويًا.",
  };
  if (messages[code]) return messages[code];
  if (message && /[\u0600-\u06ff]/.test(message)) return message;
  if (status === 404) return "لم يتم العثور على البيانات المطلوبة. راجع البحث أو ارجع لصفحة الأدوية.";
  if (status === 501) return "هذه الخدمة غير متاحة حاليًا. يمكنك المحاولة لاحقًا.";
  if (status === 503) return "الخدمة غير متاحة مؤقتًا. يُرجى المحاولة مرة أخرى بعد قليل.";
  if (status === 429) return "طلبات كثيرة خلال وقت قصير. انتظر قليلًا ثم حاول مرة أخرى.";
  if (status === 400 || status === 422) return "راجع البيانات المدخلة وحاول مرة أخرى.";
  return "تعذر إكمال الطلب. يُرجى المحاولة مرة أخرى.";
}

async function fetchApi<T>(
  path: string,
  signal?: AbortSignal,
  init?: RequestInit,
  timeoutMs = 10_000,
): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (signal?.aborted) throw new DOMException("تم إلغاء الطلب.", "AbortError");
  signal?.addEventListener("abort", cancel, { once: true });
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      signal: controller.signal,
    });
    const payload: unknown = await response.json().catch((error: unknown) => {
      if (controller.signal.aborted) throw error;
      return null;
    });
    if (signal?.aborted) throw new DOMException("تم إلغاء الطلب.", "AbortError");
    if (isErrorEnvelope(payload)) {
      throw new ApiTransportError(
        errorMessage(response.status, payload.error.code, payload.error.message),
        response.status,
        response.status >= 500 || response.status === 429,
        payload.error.code,
        Array.isArray(payload.error.details) ? payload.error.details : [],
      );
    }
    if (!response.ok) {
      throw new ApiTransportError(
        errorMessage(response.status, "HTTP_ERROR"),
        response.status,
        response.status >= 500 || response.status === 429,
        "HTTP_ERROR",
      );
    }
    if (typeof payload !== "object" || payload === null ||
        !("success" in payload) || payload.success !== true || !("data" in payload) || payload.data === null) {
      throw new ApiTransportError("استجابة الخادم غير صالحة. حاول مرة أخرى.", response.status, false, "INVALID_RESPONSE");
    }
    return (payload as Envelope<T>).data;
  } catch (error) {
    if (signal?.aborted) throw new DOMException("تم إلغاء الطلب.", "AbortError");
    if (error instanceof ApiTransportError) throw error;
    throw new ApiTransportError(
      timedOut ? "استغرق الاتصال وقتًا أطول من المعتاد. تحقق من اتصالك وحاول مرة أخرى." : "تعذر الاتصال بالخادم. تحقق من اتصالك بالإنترنت وحاول مرة أخرى.",
      null,
      true,
      timedOut ? "TIMEOUT" : "NETWORK_ERROR",
    );
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", cancel);
  }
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
        (error.statusCode !== null && error.statusCode !== 501 && error.statusCode !== 503)) {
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
    throw new ApiTransportError("لم يتم العثور على هذا الدواء.", 404, false, "DRUG_NOT_FOUND");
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
  filters: NearbyPharmacyFilters = {},
): Promise<NearbyPharmaciesResponse> {
  const params = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radius: String(radius),
    limit: String(limit),
  });
  if (filters.only_24_hours !== undefined) params.set("only_24_hours", String(filters.only_24_hours));
  if (filters.only_delivery !== undefined) params.set("only_delivery", String(filters.only_delivery));
  return fetchApi<NearbyPharmaciesResponse>(`/pharmacies/nearby?${params}`, signal, undefined, 40_000);
}

export function searchPharmacyAreas(
  query: string,
  signal?: AbortSignal,
): Promise<PharmacyArea[]> {
  const params = new URLSearchParams({ q: query });
  return fetchApi<PharmacyArea[]>(`/pharmacies/areas?${params}`, signal, undefined, 15_000);
}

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

export function extractPrescription(imageFile: File, signal?: AbortSignal): Promise<RxExtractResponse> {
  const body = new FormData();
  body.append("image", imageFile);
  return fetchApi<RxExtractResponse>("/rx/extract", signal, { method: "POST", body }, 120_000);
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
      body: JSON.stringify(sanitizeChatRequest(payload)),
    }),
    () => mockChat(payload, signal),
    signal,
  );
}

