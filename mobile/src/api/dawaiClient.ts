import type {
  AlternativesResponse,
  CategoryDrugPage,
  ChatRequest,
  ChatResponse,
  DrugCategory,
  DrugDetail,
  Envelope,
  ErrorEnvelope,
  HealthData,
  InteractionCheckResponse,
  NearbyPharmaciesResponse,
  PharmacyArea,
  RxExtractResponse,
  SearchResponse,
} from "./types";

const DEFAULT_API_BASE = "https://dawai-api.azurewebsites.net/api/v1";

export const API_BASE_URL = (
  process.env.EXPO_PUBLIC_DAWAI_API_URL?.trim() || DEFAULT_API_BASE
).replace(/\/+$/, "");

export class DawaiApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function requestJson<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 15000
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: init?.signal ?? controller.signal,
      headers: {
        Accept: "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    const isAbort = err instanceof Error && err.name === "AbortError";
    throw new DawaiApiError(
      0,
      isAbort ? "TIMEOUT" : "NETWORK_ERROR",
      isAbort
        ? "استغرق الاتصال بالسيرفر وقتاً طويلاً. تأكد من الإنترنت وحاول مجدداً."
        : "تعذر الاتصال بالسيرفر. تحقق من اتصالك بالإنترنت وحاول مرة أخرى."
    );
  } finally {
    clearTimeout(timer);
  }

  let payload: Envelope<T> | ErrorEnvelope | null = null;
  try {
    payload = (await response.json()) as Envelope<T> | ErrorEnvelope;
  } catch {
    throw new DawaiApiError(
      response.status,
      "INVALID_RESPONSE",
      "تعذر قراءة استجابة السيرفر. حاول مرة أخرى."
    );
  }

  if (!response.ok || !payload || !payload.success) {
    const err = payload && !payload.success ? payload.error : null;
    throw new DawaiApiError(
      response.status,
      err?.code ?? "API_ERROR",
      err?.message ?? "حدث خطأ أثناء الاتصال بالخادم."
    );
  }

  return payload.data;
}

export const dawaiApi = {
  health(): Promise<HealthData> {
    return requestJson<HealthData>("/health");
  },

  searchDrugs(params: {
    q: string;
    limit?: number;
    page?: number;
    dosage_form?: string;
    max_price?: number;
    in_core_only?: boolean;
    hide_unavailable?: boolean;
  }): Promise<SearchResponse> {
    const qs = new URLSearchParams();
    qs.set("q", params.q.trim());
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.page) qs.set("page", String(params.page));
    if (params.dosage_form) qs.set("dosage_form", params.dosage_form);
    if (params.max_price) qs.set("max_price", String(params.max_price));
    if (params.in_core_only) qs.set("in_core_only", "true");
    if (params.hide_unavailable) qs.set("hide_unavailable", "true");
    return requestJson<SearchResponse>(`/drugs/search?${qs.toString()}`);
  },

  getDrugByBarcode(barcode: string): Promise<DrugDetail> {
    return requestJson<DrugDetail>(`/drugs/by-barcode/${encodeURIComponent(barcode.trim())}`);
  },

  getDrugDetail(id: number): Promise<DrugDetail> {
    return requestJson<DrugDetail>(`/drugs/${id}`);
  },

  getAlternatives(id: number): Promise<AlternativesResponse> {
    return requestJson<AlternativesResponse>(`/drugs/${id}/alternatives`);
  },

  checkInteractions(drugIds: number[]): Promise<InteractionCheckResponse> {
    const unique = Array.from(new Set(drugIds)).slice(0, 10);
    return requestJson<InteractionCheckResponse>(
      `/interactions/check?drug_ids=${unique.join(",")}`
    );
  },

  getCategories(): Promise<DrugCategory[]> {
    return requestJson<DrugCategory[]>("/categories");
  },

  getCategoryDrugs(slug: string, page = 1, limit = 20, coreOnly = true): Promise<CategoryDrugPage> {
    const qs = new URLSearchParams({
      page: String(page),
      limit: String(limit),
      core_only: coreOnly ? "true" : "false",
    });
    return requestJson<CategoryDrugPage>(`/categories/${encodeURIComponent(slug)}/drugs?${qs.toString()}`);
  },

  getNearbyPharmacies(params: {
    lat: number;
    lon: number;
    radius?: number;
    limit?: number;
    only_24_hours?: boolean;
    only_delivery?: boolean;
  }): Promise<NearbyPharmaciesResponse> {
    const qs = new URLSearchParams({
      lat: String(params.lat),
      lon: String(params.lon),
      radius: String(params.radius ?? 3000),
      limit: String(params.limit ?? 30),
    });
    if (params.only_24_hours) qs.set("only_24_hours", "true");
    if (params.only_delivery) qs.set("only_delivery", "true");
    return requestJson<NearbyPharmaciesResponse>(`/pharmacies/nearby?${qs.toString()}`);
  },

  searchPharmacyAreas(query: string): Promise<PharmacyArea[]> {
    const qs = new URLSearchParams({ q: query.trim() });
    return requestJson<PharmacyArea[]>(`/pharmacies/areas?${qs.toString()}`);
  },

  async extractPrescription(imageUri: string, mimeType = "image/jpeg"): Promise<RxExtractResponse> {
    const cleanMime = mimeType?.trim() || "image/jpeg";
    const ext = cleanMime.includes("png")
      ? "png"
      : cleanMime.includes("webp")
        ? "webp"
        : "jpg";

    const form = new FormData();
    form.append("image", {
      uri: imageUri,
      name: `prescription.${ext}`,
      type: cleanMime,
    } as unknown as Blob);

    // Use native XMLHttpRequest instead of Expo Winter's fetch polyfill,
    // because expo/winter/fetch throws "Unsupported FormDataPart implementation"
    // on React Native { uri, name, type } multipart file parts on Android.
    return new Promise<RxExtractResponse>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE_URL}/rx/extract`);
      xhr.timeout = 120000;
      xhr.setRequestHeader("Accept", "application/json");

      xhr.ontimeout = () => {
        reject(
          new DawaiApiError(
            0,
            "TIMEOUT",
            "استغرق تحليل الروشتة وقتاً طويلاً. تأكد من الإنترنت وحاول مجدداً."
          )
        );
      };

      xhr.onerror = () => {
        reject(
          new DawaiApiError(
            0,
            "NETWORK_ERROR",
            "تعذر الاتصال بالسيرفر. تحقق من اتصالك بالإنترنت وحاول مرة أخرى."
          )
        );
      };

      xhr.onload = () => {
        let payload: Envelope<RxExtractResponse> | ErrorEnvelope | null = null;
        try {
          payload = JSON.parse(xhr.responseText) as Envelope<RxExtractResponse> | ErrorEnvelope;
        } catch {
          reject(
            new DawaiApiError(
              xhr.status,
              "INVALID_RESPONSE",
              "تعذر قراءة استجابة السيرفر. حاول مرة أخرى."
            )
          );
          return;
        }

        if (xhr.status < 200 || xhr.status >= 300 || !payload || !payload.success) {
          const err = payload && !payload.success ? payload.error : null;
          reject(
            new DawaiApiError(
              xhr.status,
              err?.code ?? "API_ERROR",
              err?.message ?? "حدث خطأ أثناء قراءة الروشتة."
            )
          );
          return;
        }

        resolve(payload.data);
      };

      xhr.send(form);
    });
  },

  sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
    return requestJson<ChatResponse>(
      "/chat",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
      30000
    );
  },
};
