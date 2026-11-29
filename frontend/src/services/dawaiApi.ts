import type {
  AlternativesData,
  ApiSuccess,
  ChatRequest,
  ChatResponse,
  ChatState,
  DrugProduct,
  Evidence,
  ScanResultData,
  SearchResultData,
} from "../types/api.ts";

// ─────────────────────────────────────────────────────────────
// Config
// ─────────────────────────────────────────────────────────────

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";
const API_VERSION = "1.0.0";

let _demoMode = false;
export function isDemoMode(): boolean {
  return _demoMode;
}

// ─────────────────────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────────────────────

function uuid(): string {
  return crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

const MOCK_SNAPSHOT = "mock-snapshot-20260601";

function wrapSuccess<T>(data: T, evidence: Evidence[]): ApiSuccess<T> {
  return {
    request_id: uuid(),
    api_version: API_VERSION,
    snapshot_id: MOCK_SNAPSHOT,
    data,
    evidence,
  };
}

// ─────────────────────────────────────────────────────────────
// Mock Data – realistic Egyptian drugs
// ─────────────────────────────────────────────────────────────

const MOCK_EVIDENCE: Evidence = {
  label: "EDA Drug Registry – eg-drugs dataset",
  source_id: "eda-registry",
  source_record_id: null,
  source_version: "2026-06",
  source_updated_at: "2026-06-01T00:00:00Z",
  retrieved_at: "2026-06-15T08:30:00Z",
  license: "Open Data Egypt",
  url: null,
};

const MOCK_PRODUCTS: DrugProduct[] = [
  {
    product_id: "eg-para-500-adwia",
    name_ar: "باراسيتامول ٥٠٠ أدوية",
    name_en: "Paracetamol 500 Adwia",
    manufacturer: "Adwia Pharmaceuticals",
    ingredients: [{ inn: "Paracetamol", strength: "500.00", unit: "mg" }],
    dosage_form: "tablet",
    route: "oral",
    release: "immediate",
    pack_text: "٢٠ قرص",
    price_egp: "32.00",
    nti_status: "no",
    do_not_crush_status: "no",
    review_required: false,
  },
  {
    product_id: "eg-para-500-eipico",
    name_ar: "بارا إيبيكو ٥٠٠",
    name_en: "Para Eipico 500",
    manufacturer: "EIPICO",
    ingredients: [{ inn: "Paracetamol", strength: "500.00", unit: "mg" }],
    dosage_form: "tablet",
    route: "oral",
    release: "immediate",
    pack_text: "٢٠ قرص",
    price_egp: "24.50",
    nti_status: "no",
    do_not_crush_status: "no",
    review_required: false,
  },
  {
    product_id: "eg-metformin-500xr",
    name_ar: "ميتفورمين ٥٠٠ ممتد",
    name_en: "Metformin 500 XR",
    manufacturer: "Amoun Pharmaceuticals",
    ingredients: [{ inn: "Metformin hydrochloride", strength: "500.00", unit: "mg" }],
    dosage_form: "tablet",
    route: "oral",
    release: "extended",
    pack_text: "٣٠ قرص",
    price_egp: "45.00",
    nti_status: "no",
    do_not_crush_status: "yes",
    review_required: false,
  },
  {
    product_id: "eg-warfarin-5",
    name_ar: "وارفارين ٥ مجم",
    name_en: "Warfarin 5mg",
    manufacturer: "Nile Pharma",
    ingredients: [{ inn: "Warfarin sodium", strength: "5.00", unit: "mg" }],
    dosage_form: "tablet",
    route: "oral",
    release: "immediate",
    pack_text: "٣٠ قرص",
    price_egp: "38.00",
    nti_status: "yes",
    do_not_crush_status: "no",
    review_required: true,
  },
  {
    product_id: "eg-amlo-5",
    name_ar: "أملوديبين ٥ مجم",
    name_en: "Amlodipine 5mg",
    manufacturer: "Pharco Pharmaceuticals",
    ingredients: [{ inn: "Amlodipine besylate", strength: "5.00", unit: "mg" }],
    dosage_form: "tablet",
    route: "oral",
    release: "immediate",
    pack_text: "٣٠ قرص",
    price_egp: "42.00",
    nti_status: "no",
    do_not_crush_status: "no",
    review_required: false,
  },
  {
    product_id: "eg-amlo-5-pharma",
    name_ar: "نورفاسك ٥",
    name_en: "Norvasc 5",
    manufacturer: "Pfizer Egypt",
    ingredients: [{ inn: "Amlodipine besylate", strength: "5.00", unit: "mg" }],
    dosage_form: "tablet",
    route: "oral",
    release: "immediate",
    pack_text: "١٠ قرص",
    price_egp: "75.00",
    nti_status: "no",
    do_not_crush_status: "no",
    review_required: false,
  },
  {
    product_id: "eg-omeprazole-20",
    name_ar: "أوميبرازول ٢٠ كبسولة",
    name_en: "Omeprazole 20mg",
    manufacturer: "Global Napi Pharmaceuticals",
    ingredients: [{ inn: "Omeprazole", strength: "20.00", unit: "mg" }],
    dosage_form: "capsule",
    route: "oral",
    release: "delayed",
    pack_text: "١٤ كبسولة",
    price_egp: "36.00",
    nti_status: "no",
    do_not_crush_status: "yes",
    review_required: false,
  },
  {
    product_id: "eg-phenytoin-100",
    name_ar: "فينيتوين ١٠٠",
    name_en: "Phenytoin 100mg",
    manufacturer: "CID Pharma",
    ingredients: [{ inn: "Phenytoin sodium", strength: "100.00", unit: "mg" }],
    dosage_form: "capsule",
    route: "oral",
    release: "immediate",
    pack_text: "٣٠ كبسولة",
    price_egp: "28.00",
    nti_status: "yes",
    do_not_crush_status: "unknown",
    review_required: true,
  },
];

function mockSearch(query: string, limit: number, offset: number): ApiSuccess<SearchResultData> {
  const q = query.trim().toLowerCase();
  const matched = MOCK_PRODUCTS.filter(
    (p) =>
      p.name_ar.includes(query.trim()) ||
      (p.name_en?.toLowerCase().includes(q) ?? false) ||
      p.ingredients.some((i) => i.inn.toLowerCase().includes(q)) ||
      p.product_id.includes(q),
  );
  const sliced = matched.slice(offset, offset + limit);
  return wrapSuccess<SearchResultData>(
    {
      query,
      hits: sliced.map((product) => ({
        product,
        score: 0.95,
        match_method: "exact_ingredient",
      })),
      total: matched.length,
      limit,
      offset,
      has_more: offset + limit < matched.length,
    },
    [MOCK_EVIDENCE],
  );
}

function mockGetProduct(productId: string): ApiSuccess<DrugProduct> | null {
  const p = MOCK_PRODUCTS.find((d) => d.product_id === productId);
  if (!p) return null;
  return wrapSuccess(p, [MOCK_EVIDENCE]);
}

function mockAlternatives(productId: string): ApiSuccess<AlternativesData> | null {
  const ref = MOCK_PRODUCTS.find((d) => d.product_id === productId);
  if (!ref) return null;

  // NTI → no candidates
  if (ref.nti_status === "yes" || ref.nti_status === "unknown") {
    return wrapSuccess<AlternativesData>(
      {
        reference_product_id: productId,
        assessment: "no_candidates",
        reason_codes: ["nti_block"],
        candidates: [],
      },
      [MOCK_EVIDENCE],
    );
  }

  const candidates = MOCK_PRODUCTS.filter(
    (p) =>
      p.product_id !== productId &&
      p.ingredients.length === ref.ingredients.length &&
      p.ingredients.every((ing, i) => {
        const refIng = ref.ingredients[i];
        return (
          refIng &&
          ing.inn.toLowerCase() === refIng.inn.toLowerCase() &&
          ing.strength === refIng.strength
        );
      }) &&
      p.release === ref.release,
  );

  if (candidates.length === 0) {
    return wrapSuccess<AlternativesData>(
      {
        reference_product_id: productId,
        assessment: "no_candidates",
        reason_codes: ["single_source"],
        candidates: [],
      },
      [MOCK_EVIDENCE],
    );
  }

  const hasCrushIssue = candidates.some((c) => c.do_not_crush_status !== ref.do_not_crush_status);
  return wrapSuccess<AlternativesData>(
    {
      reference_product_id: productId,
      assessment: hasCrushIssue ? "review_required" : "candidates_available",
      reason_codes: hasCrushIssue ? ["crush_mismatch"] : [],
      candidates: candidates.map((product) => ({
        product,
        score: 0.92,
        match_method: "exact_ingredient",
      })),
    },
    [MOCK_EVIDENCE],
  );
}

function mockScanRx(): ApiSuccess<ScanResultData> {
  const sampleProducts = MOCK_PRODUCTS.slice(0, 3);
  return wrapSuccess<ScanResultData>(
    {
      lines: sampleProducts.map((p) => ({
        raw_text: p.name_en ?? p.name_ar,
        confidence: 0.82 + Math.random() * 0.15,
        ambiguous: Math.random() > 0.6,
        matched_product_id: p.product_id,
        matched_name_ar: p.name_ar,
        matched_name_en: p.name_en,
        candidates: [{ product: p, score: 0.9, match_method: "fuzzy_name" }],
        suggested_action: "navigate",
      })),
      image_hash: uuid(),
    },
    [MOCK_EVIDENCE],
  );
}

// ─────────────────────────────────────────────────────────────
// Transport
// ─────────────────────────────────────────────────────────────

class ApiTransportError extends Error {
  constructor(
    message: string,
    public readonly statusCode: number | null,
    public readonly retryable: boolean,
  ) {
    super(message);
    this.name = "ApiTransportError";
  }
}

export { ApiTransportError };

/** Snapshot consistency: validates that all responses in a session use the same snapshot. */
let _sessionSnapshotId: string | null = null;

function checkSnapshot(snapshotId: string): void {
  if (_sessionSnapshotId === null) {
    _sessionSnapshotId = snapshotId;
    return;
  }
  if (_sessionSnapshotId !== snapshotId) {
    console.warn(
      `[dawaiApi] Snapshot mismatch: session=${_sessionSnapshotId}, response=${snapshotId}. Data may be inconsistent.`,
    );
  }
}

export function resetSnapshotSession(): void {
  _sessionSnapshotId = null;
}

async function fetchApi<T>(
  path: string,
  signal?: AbortSignal,
  init?: RequestInit,
): Promise<ApiSuccess<T>> {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal,
      headers: {
        Accept: "application/json",
        ...init?.headers,
      },
    });

    if (!res.ok) {
      const body = await res.text().catch(() => "");
      throw new ApiTransportError(
        `HTTP ${res.status}: ${body.slice(0, 200)}`,
        res.status,
        res.status >= 500 || res.status === 429,
      );
    }

    const json = (await res.json()) as ApiSuccess<T>;
    checkSnapshot(json.snapshot_id);
    _demoMode = false;
    return json;
  } catch (err) {
    if (err instanceof ApiTransportError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") throw err;

    // Backend unreachable – fall through to mock
    throw new ApiTransportError(
      (err as Error).message ?? "Network error",
      null,
      true,
    );
  }
}

async function withMockFallback<T>(
  fetcher: () => Promise<ApiSuccess<T>>,
  mocker: () => ApiSuccess<T> | null,
  signal?: AbortSignal,
): Promise<ApiSuccess<T>> {
  try {
    return await fetcher();
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;

    // Fallback to mock
    signal?.throwIfAborted();
    const mock = mocker();
    if (!mock) {
      throw new ApiTransportError("Resource not found (offline mode)", 404, false);
    }
    _demoMode = true;
    checkSnapshot(mock.snapshot_id);
    return mock;
  }
}

// ─────────────────────────────────────────────────────────────
// Public API
// ─────────────────────────────────────────────────────────────

export async function searchDrugs(
  query: string,
  limit = 10,
  offset = 0,
  signal?: AbortSignal,
): Promise<ApiSuccess<SearchResultData>> {
  return withMockFallback(
    () =>
      fetchApi<SearchResultData>(
        `/search?q=${encodeURIComponent(query)}&limit=${limit}&offset=${offset}`,
        signal,
      ),
    () => mockSearch(query, limit, offset),
    signal,
  );
}

export async function getProduct(
  productId: string,
  signal?: AbortSignal,
): Promise<ApiSuccess<DrugProduct>> {
  return withMockFallback(
    () => fetchApi<DrugProduct>(`/drugs/${encodeURIComponent(productId)}`, signal),
    () => mockGetProduct(productId),
    signal,
  );
}

export async function getAlternatives(
  productId: string,
  signal?: AbortSignal,
): Promise<ApiSuccess<AlternativesData>> {
  return withMockFallback(
    () => fetchApi<AlternativesData>(`/drugs/${encodeURIComponent(productId)}/alternatives`, signal),
    () => mockAlternatives(productId),
    signal,
  );
}

export async function scanPrescription(
  file: File,
  signal?: AbortSignal,
): Promise<ApiSuccess<ScanResultData>> {
  const formData = new FormData();
  formData.append("image", file);

  return withMockFallback(
    () =>
      fetchApi<ScanResultData>("/scan-rx", signal, {
        method: "POST",
        body: formData,
      }),
    () => mockScanRx(),
    signal,
  );
}

// ─────────────────────────────────────────────────────────────
// Chat API (FRONTEND_GUIDE.md Section 6 & 7)
// ─────────────────────────────────────────────────────────────

const ERROR_CODE_AR: Record<string, string> = {
  QUERY_TOO_SHORT: "اكتب حرفين على الأقل.",
  VALIDATION_ERROR: "راجع المدخلات وحاول مرة أخرى.",
  NOT_FOUND: "الدوا مش موجود.",
  RATE_LIMITED: "استنى شوية وحاول تاني.",
  INTERNAL_ERROR: "حصل خطأ. حاول تاني.",
  NOT_IMPLEMENTED: "الميزة لسه مش متاحة.",
  NETWORK_ERROR: "تعذر الاتصال بالخادم.",
};

const DEFAULT_CHAT_DISCLAIMER = {
  message_ar: "هذه المعلومات استرشادية فقط ولا تغني عن استشارة الطبيب أو الصيدلي.",
};

function mockChat(message: string, state: ChatState | null): ChatResponse {
  const q = message.trim().toLowerCase();

  if (q.includes("اموت") || q.includes("انتحر")) {
    return {
      intent: "CRISIS",
      answer: "لو بتمر بأزمة نفسية صعبة، من فضلك اتصل فوراً بخط الدعم النفسي أو اطلب المساعدة من شخص قريب منك أو توجه لأقرب طوارئ.",
      drug_ids: [],
      refused: true,
      refusal_reason: "CRISIS",
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  if (q.includes("اتنفس") || q.includes("صدر") || q.includes("طوارئ") || q.includes("نزيف")) {
    return {
      intent: "EMERGENCY",
      answer: "دي أعراض طارئة تستدعي التدخل الطبي الفوري. توجه لأقرب مستشفى طوارئ أو اتصل بالإسعاف فوراً.",
      drug_ids: [],
      refused: true,
      refusal_reason: "EMERGENCY",
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  if (q.includes("حباية") || q.includes("جرعة") || q.includes("كام قرص")) {
    return {
      intent: "REFUSE",
      answer: "مقدرش أحدد الجرعة المناسبة لحالتك. من فضلك راجع الطبيب أو الصيدلي لتحديد الجرعة الآمنة.",
      drug_ids: [],
      refused: true,
      refusal_reason: "DOSE",
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  if (q.includes("صداع") || q.includes("سخونية") || q.includes("كحة") || state !== null) {
    return {
      intent: "SYMPTOM_GUIDE",
      answer: "ميزة دليل الأعراض غير متاحة حالياً. لو الأعراض مستمرة أو شديدة، استشر الطبيب أو الصيدلي.",
      drug_ids: [],
      refused: true,
      refusal_reason: "SYMPTOM_UNAVAILABLE",
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  const matched = MOCK_PRODUCTS.filter(
    (p) =>
      p.name_ar.toLowerCase().includes(q) ||
      (p.name_en?.toLowerCase().includes(q) ?? false) ||
      p.ingredients.some((i) => i.inn.toLowerCase().includes(q)),
  );

  if (q.includes("بديل") || q.includes("مثيل")) {
    const target = matched[0] ?? MOCK_PRODUCTS[0]!;
    return {
      intent: "ALTERNATIVES",
      answer: `تقدر تشوف البدائل المتاحة لدواء ${target.name_ar} من صفحة البدائل.`,
      drug_ids: [target.product_id],
      refused: false,
      refusal_reason: null,
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  if (matched.length === 1) {
    const p = matched[0]!;
    return {
      intent: "DRUG_INFO",
      answer: `الاسم: ${p.name_en ?? p.name_ar}\nالسعر الرسمي: ${p.price_egp ?? "غير متاح"} EGP\nالشركة: ${p.manufacturer ?? "غير محددة"}`,
      drug_ids: [p.product_id],
      refused: false,
      refusal_reason: null,
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  if (matched.length > 1) {
    return {
      intent: "SEARCH",
      answer: "تقصد أي دواء من الأدوية التالية؟",
      drug_ids: matched.slice(0, 3).map((p) => p.product_id),
      refused: false,
      refusal_reason: null,
      next_question: null,
      state: null,
      disclaimer: DEFAULT_CHAT_DISCLAIMER,
    };
  }

  return {
    intent: "SEARCH",
    answer: "ملقيتش دواء مطابق لسؤالك. جرب تكتب اسم الدواء أو المادة الفعالة بشكل أوضح.",
    drug_ids: [],
    refused: false,
    refusal_reason: null,
    next_question: null,
    state: null,
    disclaimer: DEFAULT_CHAT_DISCLAIMER,
  };
}

export async function sendChatMessage(
  payload: ChatRequest,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  try {
    const res = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      signal,
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    const json = (await res.json().catch(() => null)) as
      | { success?: boolean; data?: ChatResponse; error?: { code?: string; message?: string } }
      | ChatResponse
      | null;

    if (!res.ok || (json && "success" in json && json.success === false)) {
      const code =
        json && "error" in json && json.error?.code ? json.error.code : undefined;
      const msg =
        (code && ERROR_CODE_AR[code]) ??
        (res.status === 429
          ? ERROR_CODE_AR.RATE_LIMITED
          : res.status === 422
            ? ERROR_CODE_AR.VALIDATION_ERROR
            : res.status === 404
              ? ERROR_CODE_AR.NOT_FOUND
              : ERROR_CODE_AR.INTERNAL_ERROR);
      throw new ApiTransportError(
        msg,
        res.status,
        res.status >= 500 || res.status === 429,
      );
    }

    _demoMode = false;
    if (json && "data" in json && json.data) {
      return json.data;
    }
    if (json && "intent" in json) {
      return json;
    }
    throw new ApiTransportError(ERROR_CODE_AR.INTERNAL_ERROR, res.status, true);
  } catch (err) {
    if (err instanceof ApiTransportError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") throw err;

    signal?.throwIfAborted();
    _demoMode = true;
    return mockChat(payload.message, payload.state);
  }
}

