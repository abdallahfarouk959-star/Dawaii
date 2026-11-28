import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { Wifi, WifiOff, ChevronLeft, ChevronRight, Camera } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { SearchBar } from "../components/SearchBar.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { EvidenceCard } from "../components/EvidenceCard.tsx";
import { searchDrugs, isDemoMode, ApiTransportError } from "../services/dawaiApi.ts";
import type { Evidence, SearchHit } from "../types/api.ts";

const PAGE_SIZE = 10;

interface SearchPageProps {
  pharmacistMode: boolean;
  onPharmacistModeChange: (enabled: boolean) => void;
}

export default function SearchPage({
  pharmacistMode,
  onPharmacistModeChange,
}: SearchPageProps) {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const reducedMotion = useReducedMotion();

  const queryFromUrl = params.get("q") ?? "";

  const [hits, setHits] = useState<SearchHit[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState("");
  const [demoMode, setDemoMode] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const activeQueryRef = useRef("");

  const doSearch = useCallback(
    async (query: string, newOffset: number) => {
      // Cancel previous
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      activeQueryRef.current = query;
      setLoading(true);
      setError(null);

      try {
        const res = await searchDrugs(query, PAGE_SIZE, newOffset, controller.signal);

        // Guard against stale responses
        if (activeQueryRef.current !== query) return;

        setHits(res.data.hits);
        setEvidence(res.evidence);
        setTotal(res.data.total);
        setOffset(res.data.offset);
        setHasMore(res.data.has_more);
        setDemoMode(isDemoMode());

        if (res.data.hits.length === 0) {
          setStatusMsg("لم يتم العثور على نتائج. جرب كلمة بحث مختلفة.");
        } else {
          setStatusMsg(`${res.data.total} نتيجة`);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        const msg =
          err instanceof ApiTransportError
            ? err.message
            : "حدث خطأ أثناء البحث. حاول مرة أخرى.";
        setError(msg);
        setStatusMsg("");
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  // Run search when URL query changes
  useEffect(() => {
    if (queryFromUrl.trim().length > 0) {
      doSearch(queryFromUrl, 0);
    }
    return () => abortRef.current?.abort();
  }, [queryFromUrl, doSearch]);

  const handleSearch = useCallback(
    (q: string) => {
      setParams({ q }, { replace: true });
    },
    [setParams],
  );

  const handleClear = useCallback(() => {
    abortRef.current?.abort();
    setParams({}, { replace: true });
    setHits([]);
    setEvidence([]);
    setTotal(0);
    setOffset(0);
    setHasMore(false);
    setError(null);
    setStatusMsg("");
  }, [setParams]);

  const handlePage = (direction: "next" | "prev") => {
    const newOffset =
      direction === "next"
        ? offset + PAGE_SIZE
        : Math.max(0, offset - PAGE_SIZE);
    setOffset(newOffset);
    doSearch(queryFromUrl, newOffset);
  };

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar
        pharmacistMode={pharmacistMode}
        onPharmacistModeChange={onPharmacistModeChange}
      />

      <main className="mx-auto max-w-4xl px-6 py-8 sm:py-12">
        {/* Section header */}
        <p
          className="font-english text-xs tracking-[0.16em] text-forest/80"
          dir="ltr"
        >
          DRUG SEARCH
        </p>
        <h1 className="mt-3 text-2xl font-bold text-pine sm:text-3xl">
          ابحث عن دواء
        </h1>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm leading-7 text-forest/85">
            ابحث بالاسم العربي أو الإنجليزي أو المادة الفعالة.
          </p>
          <Link
            to="/scan-rx"
            className="inline-flex items-center gap-1.5 rounded-lg border border-sage/50 px-3 py-1.5 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
          >
            <Camera className="h-3.5 w-3.5" aria-hidden="true" />
            أو امسح الروشتة
          </Link>
        </div>

        {/* Demo mode indicator */}
        {demoMode && (
          <motion.div
            initial={reducedMotion ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            className="mt-4 flex items-center gap-2 rounded-lg border border-sage/50 bg-base px-3 py-2 text-xs text-forest/80"
          >
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>وضع تجريبي – البيانات من الكتالوج المحلي</span>
          </motion.div>
        )}

        {/* Search bar */}
        <div className="mt-6">
          <SearchBar
            initialQuery={queryFromUrl}
            onSearch={handleSearch}
            onClear={handleClear}
            statusMessage={loading ? "جارٍ البحث…" : statusMsg}
            disabled={loading}
          />
        </div>

        {/* Error state */}
        {error !== null && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-6">
            <p className="text-sm text-forest/85">{error}</p>
            <button
              type="button"
              onClick={() => doSearch(queryFromUrl, offset)}
              className="mt-3 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
            >
              إعادة المحاولة
            </button>
          </div>
        )}

        {/* Results */}
        {hits.length > 0 && (
          <div className="mt-8 space-y-4">
            {hits.map((hit) => (
              <DrugCard
                key={hit.product.product_id}
                product={hit.product}
                score={hit.score}
                matchMethod={hit.match_method}
                pharmacistMode={pharmacistMode}
                onClick={() => navigate(`/drugs/${hit.product.product_id}`)}
              />
            ))}
          </div>
        )}

        {/* Pagination */}
        {(offset > 0 || hasMore) && (
          <div className="mt-6 flex items-center justify-center gap-4">
            <button
              type="button"
              disabled={offset === 0 || loading}
              onClick={() => handlePage("prev")}
              className="flex items-center gap-1.5 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest disabled:opacity-40"
            >
              <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              السابق
            </button>
            <span className="font-english text-xs text-forest/80" dir="ltr">
              {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} / {total}
            </span>
            <button
              type="button"
              disabled={!hasMore || loading}
              onClick={() => handlePage("next")}
              className="flex items-center gap-1.5 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest disabled:opacity-40"
            >
              التالي
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}

        {/* Evidence cards */}
        {evidence.length > 0 && hits.length > 0 && (
          <div className="mt-8">
            <h2 className="mb-3 text-sm font-bold text-pine">مصادر البيانات</h2>
            <div className="space-y-3">
              {evidence.map((ev) => (
                <EvidenceCard
                  key={ev.source_id}
                  evidence={ev}
                  expanded={pharmacistMode}
                />
              ))}
            </div>
          </div>
        )}

        {/* Online indicator (non-demo) */}
        {!demoMode && hits.length > 0 && (
          <div className="mt-4 flex items-center gap-2 text-xs text-forest/70">
            <Wifi className="h-3 w-3" aria-hidden="true" />
            <span>متصل بالخادم</span>
          </div>
        )}
      </main>
    </div>
  );
}
