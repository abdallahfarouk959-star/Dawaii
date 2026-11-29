import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { Camera } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { SearchBar } from "../components/SearchBar.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { searchDrugs, ApiTransportError } from "../services/dawaiApi.ts";
import type { SearchItem } from "../types/api.ts";

const SEARCH_LIMIT = 25;

export default function SearchPage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const queryFromUrl = params.get("q") ?? "";

  const [items, setItems] = useState<SearchItem[]>([]);
  const [total, setTotal] = useState(0);
  const [didYouMean, setDidYouMean] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const doSearch = useCallback(async (query: string) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError(null);
    setItems([]);
    setTotal(0);
    setDidYouMean(null);
    try {
      const result = await searchDrugs(query, SEARCH_LIMIT, controller.signal);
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
  }, []);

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
    }
    return () => abortRef.current?.abort();
  }, [queryFromUrl, doSearch]);

  const handleSearch = useCallback((q: string) => {
    setParams({ q }, { replace: true });
  }, [setParams]);
  const handleClear = useCallback(() => {
    setParams({}, { replace: true });
  }, [setParams]);

  const statusMsg = loading ? "جارٍ البحث…"
    : error !== null || queryFromUrl.trim().length === 0 ? ""
    : total === 0 ? "لم يتم العثور على نتائج. جرب كلمة بحث مختلفة."
    : `${total} نتيجة${items.length === SEARCH_LIMIT ? " (أول ٢٥ نتيجة)" : ""}`;

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-4xl px-6 py-8 sm:py-12">
        <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">DRUG SEARCH</p>
        <h1 className="mt-3 text-2xl font-bold text-pine sm:text-3xl">ابحث عن دواء</h1>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm leading-7 text-forest/85">ابحث بالاسم العربي أو الإنجليزي أو المادة الفعالة.</p>
          <Link to="/scan-rx" className="inline-flex items-center gap-1.5 rounded-lg border border-sage/50 px-3 py-1.5 text-xs text-forest/90">
            <Camera className="h-3.5 w-3.5" aria-hidden="true" />
            أو امسح الروشتة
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
