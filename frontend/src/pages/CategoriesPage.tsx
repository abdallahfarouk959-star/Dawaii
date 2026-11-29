import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Activity, Baby, Bone, Brain, ChevronLeft, ChevronRight, Droplets, Eye,
  Flower2, Heart, Leaf, Pill, RefreshCw, ShieldPlus, Sparkles, Stethoscope,
  Thermometer, Wind,
} from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { ApiTransportError, getCategoryDrugs, getDrugCategories } from "../services/dawaiApi.ts";
import type { CategoryDrugPage, DrugCategory } from "../types/api.ts";

const ICONS = {
  pain: Thermometer,
  respiratory: Wind,
  infection: ShieldPlus,
  digestive: Activity,
  allergy: Flower2,
  supplements: Leaf,
  heart: Heart,
  diabetes: Droplets,
  bones: Bone,
  neurology: Brain,
  skin: Sparkles,
  hair: Flower2,
  senses: Eye,
  children: Baby,
  "womens-health": Flower2,
  specialty: Stethoscope,
};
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
    <div className="min-h-screen bg-[#F7F6F2] text-[#3D5A3E]" dir="rtl">
      <Navbar />
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-6 sm:py-12">
        <p className="font-english text-xs tracking-[0.16em]" dir="ltr">EXPLORE THE CATALOG</p>
        <h1 className="mt-3 text-2xl font-bold sm:text-3xl">تصنيفات الأدوية</h1>
        <p className="mt-3 max-w-2xl text-sm leading-7">
          استكشف الأدوية والمنتجات حسب التصنيف، واعرف المادة الفعالة والسعر المسجل.
        </p>

        {categoriesLoading && <p className="mt-6 text-sm" role="status">جارٍ تحميل التصنيفات…</p>}
        {categoriesError !== null && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-[#FAF9F6] p-5" role="alert">
            <p className="text-sm">{categoriesError}</p>
            <button type="button" onClick={() => setRetryCategories((value) => value + 1)} className="mt-3 rounded-xl border border-sage px-4 py-2 text-sm">
              إعادة المحاولة
            </button>
          </div>
        )}

        <div className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="تصنيفات الأدوية">
          {categories.map((category) => {
            const Icon = ICONS[category.icon_key as keyof typeof ICONS] ?? Pill;
            const active = category.slug === slug;
            return (
              <button
                key={category.slug}
                type="button"
                aria-pressed={active}
                aria-controls="category-medicines"
                onClick={() => updateSelection(category.slug, 1)}
                className={`min-w-0 rounded-2xl border p-5 text-start transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#3D5A3E] ${active
                  ? "border-[#3D5A3E] bg-[#3D5A3E] text-[#FAF9F6]"
                  : "border-sage/50 bg-[#FAF9F6] hover:border-[#3D5A3E]"}`}
              >
                <Icon className="mb-4 h-5 w-5" aria-hidden="true" />
                <h2 className="text-sm font-bold leading-7">{category.name_ar}</h2>
                <p className="mt-1 font-english text-xs leading-5" dir="ltr">{category.name_en}</p>
                <p className="mt-4 text-xs">
                  {formatCount(coreOnly ? category.core_count : category.total_count)} دواء / منتج
                </p>
              </button>
            );
          })}
        </div>

        <section id="category-medicines" aria-labelledby="category-heading" className="mt-10 scroll-mt-24">
          <div className="flex flex-wrap items-start justify-between gap-4 rounded-2xl border border-sage/50 bg-[#FAF9F6] p-5">
            <div>
              <h2 id="category-heading" className="text-xl font-bold">{selected?.name_ar ?? "اختر تصنيفاً لاستعراض الأدوية"}</h2>
              {selected && <p className="mt-2 max-w-2xl text-sm leading-7">{selected.description_ar}</p>}
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={coreOnly}
                onChange={(event) => updateSelection(slug, 1, event.target.checked)}
                className="h-4 w-4 accent-[#3D5A3E]"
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
              <div className="rounded-2xl border border-sage/50 bg-[#FAF9F6] p-5" role="alert">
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
                  <div className="rounded-2xl border border-sage/50 bg-[#FAF9F6] p-6 text-sm leading-7">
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
                      className="inline-flex items-center gap-1 rounded-xl border border-sage/60 bg-[#FAF9F6] px-4 py-2 text-sm disabled:cursor-default disabled:opacity-40"
                    >
                      <ChevronRight className="h-4 w-4" aria-hidden="true" /> السابق
                    </button>
                    <span className="text-sm">صفحة {formatCount(page)} من {formatCount(visibleResult.total_pages)}</span>
                    <button
                      type="button"
                      disabled={page >= visibleResult.total_pages || loading}
                      onClick={() => updateSelection(slug, page + 1)}
                      className="inline-flex items-center gap-1 rounded-xl border border-sage/60 bg-[#FAF9F6] px-4 py-2 text-sm disabled:cursor-default disabled:opacity-40"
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
