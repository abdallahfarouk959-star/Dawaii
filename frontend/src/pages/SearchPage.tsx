import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { RxComingSoonBadge } from "../components/RxComingSoonBadge.tsx";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { Camera, ChevronDown } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { SearchBar } from "../components/SearchBar.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { searchDrugs, ApiTransportError } from "../services/dawaiApi.ts";
import type { SearchFilters, SearchItem } from "../types/api.ts";
import { displayForm } from "../utils/drugDisplay.ts";

const SEARCH_LIMIT = 25;
const SEARCH_SUBTITLE = "ابحث بالاسم العربي أو الإنجليزي أو المادة الفعالة أو الباركود";
const EMPTY_FILTER_DRAFT = {
  dosageForm: "",
  maxPrice: "",
  excludedIngredient: "",
  inCoreOnly: false,
  hideUnavailable: false,
};
const DOSAGE_FORMS = [
  "TABLET", "CAPSULE", "SYRUP", "INJECTION", "CREAM", "DROPS", "SUPPOSITORY", "INHALER", "PATCH", "OTHER",
];

function readSearchFilters(params: URLSearchParams): SearchFilters {
  const dosageForm = params.get("dosage_form")?.trim();
  const maxPriceRaw = params.get("max_price")?.trim();
  const maxPrice = maxPriceRaw ? Number(maxPriceRaw) : undefined;
  const excludeIngredient = params.get("exclude_ingredient")?.trim();
  const inCoreOnly = params.get("in_core_only");
  const hideUnavailable = params.get("hide_unavailable");
  return {
    ...(dosageForm ? { dosage_form: dosageForm } : {}),
    ...(maxPrice !== undefined && Number.isFinite(maxPrice) && maxPrice > 0 && maxPrice <= 1_000_000
      ? { max_price: maxPrice }
      : {}),
    ...(excludeIngredient && excludeIngredient.length >= 2 ? { exclude_ingredient: excludeIngredient } : {}),
    ...(inCoreOnly === "true" ? { in_core_only: true } : {}),
    ...(hideUnavailable === "true" ? { hide_unavailable: true } : {}),
  };
}

function buildSearchParams(query: string, filters: SearchFilters): URLSearchParams {
  const next = new URLSearchParams();
  if (query.trim()) next.set("q", query.trim());
  if (filters.dosage_form) next.set("dosage_form", filters.dosage_form);
  if (filters.max_price !== undefined) next.set("max_price", String(filters.max_price));
  if (filters.exclude_ingredient) next.set("exclude_ingredient", filters.exclude_ingredient);
  if (filters.in_core_only) next.set("in_core_only", "true");
  if (filters.hide_unavailable) next.set("hide_unavailable", "true");
  return next;
}

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const queryFromUrl = params.get("q") ?? "";
  const dosageFormFromUrl = params.get("dosage_form") ?? "";
  const maxPriceFromUrl = params.get("max_price") ?? "";
  const excludeIngredientFromUrl = params.get("exclude_ingredient") ?? "";
  const filters = useMemo(() => readSearchFilters(params), [params]);
  const [filterDraft, setFilterDraft] = useState(EMPTY_FILTER_DRAFT);

  const [items, setItems] = useState<SearchItem[]>([]);
  const [total, setTotal] = useState(0);
  const [didYouMean, setDidYouMean] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const doSearch = useCallback(async (query: string) => {
    abortRef.current?.abort();
    const normalized = query.trim();
    if (normalized.length < 2 || normalized.length > 100) {
      setError("اكتب من حرفين إلى ١٠٠ حرف للبحث عن دواء.");
      setItems([]);
      setTotal(0);
      setDidYouMean(null);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError(null);
    setItems([]);
    setTotal(0);
    setDidYouMean(null);
    try {
      const result = await searchDrugs(normalized, SEARCH_LIMIT, controller.signal, filters);
      if (controller.signal.aborted) return;
      setItems(result.items);
      setTotal(result.total);
      setDidYouMean(result.did_you_mean);
    } catch (error) {
      if (controller.signal.aborted) return;
      setError(error instanceof ApiTransportError ? error.message : "حدث خطأ أثناء البحث. حاول مرة أخرى.");
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    if (queryFromUrl.trim().length > 0) {
      doSearch(queryFromUrl);
    } else {
      abortRef.current?.abort();
      setItems([]);
      setTotal(0);
      setDidYouMean(null);
      setLoading(false);
      setError(null);
      setFilterDraft(EMPTY_FILTER_DRAFT);
    }
    return () => abortRef.current?.abort();
  }, [queryFromUrl, doSearch]);

  useEffect(() => {
    setFilterDraft({
      dosageForm: filters.dosage_form ?? "",
      maxPrice: maxPriceFromUrl,
      excludedIngredient: excludeIngredientFromUrl,
      inCoreOnly: filters.in_core_only ?? false,
      hideUnavailable: filters.hide_unavailable ?? false,
    });
  }, [dosageFormFromUrl, excludeIngredientFromUrl, filters.hide_unavailable, filters.in_core_only, maxPriceFromUrl]);

  const handleSearch = useCallback((q: string) => {
    setParams(buildSearchParams(q, filters), { replace: true });
  }, [filters, setParams]);
  const handleClear = useCallback(() => {
    setParams({}, { replace: true });
    setFilterDraft(EMPTY_FILTER_DRAFT);
  }, [setParams]);
  const handleApplyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const dosageForm = String(formData.get("dosage_form") ?? "").trim();
    const maxPriceValue = String(formData.get("max_price") ?? "").trim();
    const excludedIngredient = String(formData.get("exclude_ingredient") ?? "").trim();
    const nextFilters: SearchFilters = {
      ...(dosageForm ? { dosage_form: dosageForm } : {}),
      ...(maxPriceValue ? { max_price: Number(maxPriceValue) } : {}),
      ...(excludedIngredient ? { exclude_ingredient: excludedIngredient } : {}),
      ...(formData.get("in_core_only") === "on" ? { in_core_only: true } : {}),
      ...(formData.get("hide_unavailable") === "on" ? { hide_unavailable: true } : {}),
    };
    setParams(buildSearchParams(queryFromUrl, nextFilters), { replace: true });
  };
  const handleResetFilters = () => {
    setFilterDraft(EMPTY_FILTER_DRAFT);
    setParams(buildSearchParams(queryFromUrl, {}), { replace: true });
  };
  const activeFilterCount = Object.values(filters).filter(Boolean).length;

  const statusMsg = loading ? "جارٍ البحث…"
    : error !== null || queryFromUrl.trim().length === 0 ? ""
    : total === 0 ? "لم يتم العثور على نتائج. جرب كلمة بحث مختلفة."
    : `${total} نتيجة${items.length === SEARCH_LIMIT ? " (أول ٢٥ نتيجة)" : ""}`;

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-4xl px-6 py-8 sm:py-12" aria-busy={loading}>
        <h1 className="mt-0 text-2xl font-bold text-pine sm:text-3xl">ابحث عن دواء</h1>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm leading-7 text-forest/85">{SEARCH_SUBTITLE}</p>
          <Link to="/scan-rx" className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-sage/50 px-3 py-1.5 text-xs text-forest/90">
            <Camera className="h-3.5 w-3.5" aria-hidden="true" />
            قراءة الروشتة
            <RxComingSoonBadge />
          </Link>
        </div>

        <div className="mt-6">
          <SearchBar
            initialQuery={queryFromUrl}
            onSearch={handleSearch}
            onClear={handleClear}
            statusMessage={statusMsg}
          />
        </div>

        <details className="mt-3 rounded-xl border border-sage/50 bg-card/70">
          <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm font-bold text-pine">
            <span>فلاتر البحث</span>
            {activeFilterCount > 0 && (
              <span className="rounded-full border border-sage/60 bg-base px-2 py-0.5 text-xs font-normal text-forest">
                {activeFilterCount.toLocaleString("ar-EG")} محددة
              </span>
            )}
          </summary>
          <form onSubmit={handleApplyFilters} className="grid gap-4 border-t border-sage/40 px-4 py-4 sm:grid-cols-3">
            <label className="grid content-start gap-1.5 text-xs text-forest">
              الشكل الصيدلي
              <div className="relative">
                <select
                  name="dosage_form"
                  value={filterDraft.dosageForm}
                  onChange={(event) => setFilterDraft((current) => ({ ...current, dosageForm: event.target.value }))}
                  className="min-h-10 w-full cursor-pointer rounded-lg border border-forest/55 bg-base py-2 pe-9 ps-3 text-sm font-medium text-pine transition-colors hover:border-forest hover:bg-card/50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest"
                >
                  <option value="">كل الأشكال الصيدلية</option>
                  {DOSAGE_FORMS.map((form) => <option key={form} value={form}>{displayForm(form)}</option>)}
                </select>
                <ChevronDown
                  className="pointer-events-none absolute end-3 top-1/2 h-4 w-4 -translate-y-1/2 text-forest"
                  aria-hidden="true"
                />
              </div>
            </label>
            <label className="grid content-start gap-1.5 text-xs text-forest">
              الحد الأقصى للسعر بالجنيه
              <input
                type="number"
                name="max_price"
                min="0.01"
                max="1000000"
                step="any"
                value={filterDraft.maxPrice}
                onChange={(event) => setFilterDraft((current) => ({ ...current, maxPrice: event.target.value }))}
                className="min-h-10 rounded-lg border border-sage/60 bg-base px-3 py-2 text-sm text-pine"
              />
            </label>
            <label className="grid content-start gap-1.5 text-xs text-forest">
              استبعاد مادة فعالة
              <input
                type="search"
                name="exclude_ingredient"
                minLength={2}
                maxLength={100}
                value={filterDraft.excludedIngredient}
                onChange={(event) => setFilterDraft((current) => ({ ...current, excludedIngredient: event.target.value }))}
                className="min-h-10 rounded-lg border border-sage/60 bg-base px-3 py-2 text-sm text-pine"
              />
            </label>
            <div className="flex flex-wrap gap-x-5 gap-y-3 text-xs text-forest sm:col-span-3">
              <label className="inline-flex min-h-10 items-center gap-2">
                <input type="checkbox" name="in_core_only" checked={filterDraft.inCoreOnly} onChange={(event) => setFilterDraft((current) => ({ ...current, inCoreOnly: event.target.checked }))} className="h-4 w-4 accent-pine" />
                الاقتصار على الأدوية المسجلة
              </label>
              <label className="inline-flex min-h-10 items-center gap-2">
                <input type="checkbox" name="hide_unavailable" checked={filterDraft.hideUnavailable} onChange={(event) => setFilterDraft((current) => ({ ...current, hideUnavailable: event.target.checked }))} className="h-4 w-4 accent-pine" />
                إخفاء الأدوية غير المتاحة
              </label>
            </div>
            <div className="flex flex-wrap gap-2 sm:col-span-3">
              <button type="submit" className="rounded-lg bg-pine px-4 py-2 text-xs font-bold text-base transition-opacity hover:opacity-90">
                تطبيق الفلاتر
              </button>
              <button type="button" onClick={handleResetFilters} disabled={activeFilterCount === 0 && !filterDraft.maxPrice && !filterDraft.excludedIngredient && !filterDraft.dosageForm && !filterDraft.inCoreOnly && !filterDraft.hideUnavailable} className="rounded-lg border border-sage/60 px-4 py-2 text-xs text-forest transition-opacity disabled:opacity-50">
                مسح الفلاتر
              </button>
            </div>
          </form>
        </details>

        {error !== null && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-6" role="alert">
            <p className="text-sm text-forest/85">{error}</p>
            <button type="button" onClick={() => doSearch(queryFromUrl)} className="mt-3 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90">
              إعادة المحاولة
            </button>
          </div>
        )}

        {didYouMean !== null && (
          <button type="button" onClick={() => handleSearch(didYouMean)} className="mt-4 text-sm text-forest underline">
            هل تقصد: {didYouMean}؟
          </button>
        )}

        {!loading && error === null && items.length === 1 && items[0].matched_on === "barcode" && (
          <p className="mt-6 rounded-xl border border-sage/50 bg-card px-4 py-3 text-sm text-pine" role="status">
            تم العثور على المنتج المطابق للباركود.
          </p>
        )}

        {items.length > 0 && (
          <div className="mt-8 space-y-4">
            {items.map((drug) => (
              <DrugCard key={drug.id} product={drug} onClick={() => navigate(`/drugs/${drug.id}`)} />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
