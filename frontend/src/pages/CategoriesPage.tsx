import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import Lenis from "lenis";
import { Navbar } from "../components/Navbar.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { CategoryIllustration } from "../components/CategoryIllustration.tsx";
import { ApiTransportError, getCategoryDrugs, getDrugCategories } from "../services/dawaiApi.ts";
import type { CategoryDrugPage, DrugCategory } from "../types/api.ts";

const PAGE_SIZE = 20;
const formatCount = (count: number) => count.toLocaleString("ar-EG");

export default function CategoriesPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const slug = params.get("category") ?? "";
  const coreOnly = params.get("core_only") !== "false";
  const requestedPage = Number(params.get("page") ?? 1);
  const page = Number.isSafeInteger(requestedPage) && requestedPage >= 1 && requestedPage <= 10000
    ? requestedPage : 1;
  const [categories, setCategories] = useState<DrugCategory[]>([]);
  const [categoriesLoading, setCategoriesLoading] = useState(true);
  const [categoriesError, setCategoriesError] = useState<string | null>(null);
  const [result, setResult] = useState<CategoryDrugPage | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryCategories, setRetryCategories] = useState(0);
  const [retryDrugs, setRetryDrugs] = useState(0);
  const resultsSectionRef = useRef<HTMLElement>(null);
  const lastScrolledSlugRef = useRef<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setCategoriesLoading(true);
    setCategoriesError(null);
    void getDrugCategories(controller.signal).then((data) => {
      if (!controller.signal.aborted) setCategories(data);
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) {
        setCategoriesError(error instanceof ApiTransportError ? error.message : "تعذر تحميل التصنيفات.");
      }
    }).finally(() => {
      if (!controller.signal.aborted) setCategoriesLoading(false);
    });
    return () => controller.abort();
  }, [retryCategories]);

  useEffect(() => {
    if (!slug) {
      lastScrolledSlugRef.current = null;
      return;
    }
    if (categoriesLoading || lastScrolledSlugRef.current === slug) return;

    let lenis: Lenis | undefined;
    const scrollData = { categoryResults: slug };
    const frame = window.requestAnimationFrame(() => {
      const section = resultsSectionRef.current;
      if (!section) return;

      const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      lenis = Lenis.get(document.documentElement);
      if (lenis) {
        lenis.resize();
        lenis.scrollTo(section, { immediate: reducedMotion, lock: false, userData: scrollData });
      } else {
        section.scrollIntoView({ behavior: reducedMotion ? "instant" : "smooth", block: "start" });
      }
      lastScrolledSlugRef.current = slug;
    });

    return () => {
      window.cancelAnimationFrame(frame);
      if (lenis && Lenis.get(document.documentElement) === lenis
          && lenis.isScrolling === "smooth" && lenis.userData === scrollData) {
        lenis.scrollTo(lenis.actualScroll, { immediate: true });
      }
    };
  }, [slug, categoriesLoading]);

  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    setError(null);
    setLoading(slug.length > 0);
    if (!slug) return () => controller.abort();
    void getCategoryDrugs(slug, page, PAGE_SIZE, coreOnly, controller.signal).then((data) => {
      if (!controller.signal.aborted) setResult(data);
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) {
        setError(error instanceof ApiTransportError && error.code === "CATEGORY_NOT_FOUND"
          ? "هذا التصنيف غير موجود. اختر تصنيفاً من القائمة."
          : error instanceof ApiTransportError ? error.message : "تعذر تحميل الأدوية.");
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [slug, page, coreOnly, retryDrugs]);

  const updateSelection = (category: string, nextPage: number, nextCoreOnly = coreOnly) => {
    setParams({ category, page: String(nextPage), core_only: String(nextCoreOnly) });
  };
  const selected = categories.find((category) => category.slug === slug);
  const visibleResult = result?.slug === slug && result.page === page && result.core_only === coreOnly
    ? result : null;

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-6 sm:py-12">
        <h1 className="mt-0 text-2xl font-bold sm:text-3xl">تصنيفات الأدوية</h1>
        <p className="mt-3 max-w-2xl text-sm leading-7 text-forest">
          استكشف الأدوية والمنتجات حسب التصنيف، واعرف المادة الفعالة والسعر المسجل.
        </p>

        {categoriesLoading && <p className="mt-6 text-sm text-forest" role="status">جارٍ تحميل التصنيفات…</p>}
        {categoriesError !== null && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-5" role="alert">
            <p className="text-sm">{categoriesError}</p>
            <button type="button" onClick={() => setRetryCategories((value) => value + 1)} className="mt-3 rounded-xl border border-sage px-4 py-2 text-sm">
              إعادة المحاولة
            </button>
          </div>
        )}
        {!categoriesLoading && categoriesError === null && categories.length === 0 && (
          <p className="mt-6 rounded-2xl border border-sage/50 bg-card p-5 text-sm leading-7" role="status">لا توجد تصنيفات متاحة حاليًا. يمكنك استخدام بحث الأدوية أو إعادة المحاولة لاحقًا.</p>
        )}

        <div className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="تصنيفات الأدوية">
          {categories.map((category) => {
            const active = category.slug === slug;
            return (
              <button
                key={category.slug}
                type="button"
                aria-pressed={active}
                aria-controls="category-medicines"
                onClick={() => updateSelection(category.slug, 1)}
                className={`group flex min-w-0 flex-col items-start rounded-2xl border p-5 text-start transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pine ${active
                  ? "border-pine bg-pine text-base"
                  : "border-sage/50 bg-card hover:border-pine"}`}
              >
                <div
                  className="mb-4 flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl border border-sage/50 bg-gradient-to-br from-sage/30 via-forest/10 to-base shadow-sm transition-all duration-300 group-hover:-translate-y-0.5 group-hover:scale-105 motion-reduce:transform-none motion-reduce:transition-none"
                >
                  <CategoryIllustration slug={category.slug} iconKey={category.icon_key} />
                </div>
                <h2 className="text-sm font-bold leading-7">{category.name_ar}</h2>
                <p className="mt-4 text-xs">
                  {formatCount(coreOnly ? category.core_count : category.total_count)} دواء / منتج
                </p>
              </button>
            );
          })}
        </div>

        <section
          ref={resultsSectionRef}
          id="category-medicines"
          aria-labelledby="category-heading"
          className={`mt-10 scroll-mt-24 ${slug ? "min-h-[calc(100svh-6rem)]" : ""}`}
        >
          <div className="flex flex-wrap items-start justify-between gap-4 rounded-2xl border border-sage/50 bg-card p-5">
            <div>
              <h2 id="category-heading" className="text-xl font-bold">{selected?.name_ar ?? "اختر تصنيفاً لاستعراض الأدوية"}</h2>
              {selected && <p className="mt-2 max-w-2xl text-sm leading-7 text-forest">{selected.description_ar}</p>}
            </div>
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={coreOnly}
                onChange={(event) => updateSelection(slug, 1, event.target.checked)}
                className="h-4 w-4 accent-pine"
              />
              الأدوية المسجلة فقط
            </label>
          </div>

          <div aria-live="polite" aria-busy={loading} className="mt-5">
            {loading && (
              <p className="flex items-center gap-2 py-8 text-sm" role="status">
                <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" /> جارٍ تحميل الأدوية…
              </p>
            )}
            {error !== null && (
              <div className="rounded-2xl border border-sage/50 bg-card p-5" role="alert">
                <p className="text-sm">{error}</p>
                <button type="button" onClick={() => setRetryDrugs((value) => value + 1)} className="mt-3 rounded-xl border border-sage px-4 py-2 text-sm">
                  إعادة المحاولة
                </button>
              </div>
            )}
            {visibleResult !== null && (
              <>
                <p className="mb-4 text-sm">{formatCount(visibleResult.total)} دواء / منتج</p>
                {visibleResult.items.length === 0 ? (
                  <div className="rounded-2xl border border-sage/50 bg-card p-6 text-sm leading-7">
                    {visibleResult.total === 0
                      ? coreOnly ? "لا توجد أدوية مسجلة في هذا التصنيف. يمكنك إلغاء الفلتر لعرض كل المنتجات." : "لا توجد منتجات في هذا التصنيف حالياً."
                      : "لا توجد نتائج في هذه الصفحة."}
                    {page > 1 && (
                      <button type="button" onClick={() => updateSelection(slug, 1)} className="ms-2 underline">
                        العودة للصفحة الأولى
                      </button>
                    )}
                  </div>
                ) : (
                  <div className="grid min-w-0 items-start gap-4 md:grid-cols-2">
                    {visibleResult.items.map((drug) => (
                      <DrugCard key={drug.id} product={drug} onClick={() => navigate(`/drugs/${drug.id}`)} />
                    ))}
                  </div>
                )}

                {visibleResult.total_pages > 0 && (
                  <nav aria-label="صفحات الأدوية" className="mt-6 flex flex-wrap items-center justify-center gap-4">
                    <button
                      type="button"
                      disabled={page <= 1 || loading}
                      onClick={() => updateSelection(slug, page - 1)}
                      className="inline-flex items-center gap-1 rounded-xl border border-sage/60 bg-base px-4 py-2 text-sm disabled:cursor-default disabled:opacity-40"
                    >
                      <ChevronRight className="h-4 w-4" aria-hidden="true" /> السابق
                    </button>
                    <span className="text-sm">صفحة {formatCount(page)} من {formatCount(visibleResult.total_pages)}</span>
                    <button
                      type="button"
                      disabled={page >= visibleResult.total_pages || loading}
                      onClick={() => updateSelection(slug, page + 1)}
                      className="inline-flex items-center gap-1 rounded-xl border border-sage/60 bg-base px-4 py-2 text-sm disabled:cursor-default disabled:opacity-40"
                    >
                      التالي <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </nav>
                )}
              </>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
