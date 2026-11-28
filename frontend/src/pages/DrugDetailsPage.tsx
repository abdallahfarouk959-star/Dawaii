import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, ShieldAlert, ShieldCheck, WifiOff, RefreshCw, Search, Camera } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { EvidenceCard } from "../components/EvidenceCard.tsx";
import { AlternativesList } from "../components/AlternativesList.tsx";
import { DrugImageSlot } from "../components/DrugImageSlot.tsx";
import {
  getProduct,
  getAlternatives,
  isDemoMode,
  ApiTransportError,
} from "../services/dawaiApi.ts";
import type {
  DrugProduct,
  AlternativesData,
  Evidence,
} from "../types/api.ts";

// ─── Arabic display helpers ──────────────────────────────────

const FORM_AR: Record<string, string> = {
  tablet: "قرص", capsule: "كبسولة", syrup: "شراب", injection: "حقن",
  cream: "كريم", drops: "قطرة", suppository: "تحاميل", inhaler: "بخاخ",
  patch: "لاصقة", other: "أخرى",
};
const ROUTE_AR: Record<string, string> = {
  oral: "فموي", iv: "وريدي", im: "عضلي", sc: "تحت الجلد",
  topical: "موضعي", inhalation: "استنشاق", rectal: "شرجي",
  ophthalmic: "عيني", otic: "أذني", nasal: "أنفي", other: "أخرى",
};
const RELEASE_AR: Record<string, string> = {
  immediate: "فوري الإطلاق", extended: "ممتد المفعول",
  delayed: "مؤجل الإطلاق", other: "أخرى",
};

// ─── Component ──────────────────────────────────────────────

interface DrugDetailsPageProps {
  pharmacistMode: boolean;
  onPharmacistModeChange: (enabled: boolean) => void;
}

export default function DrugDetailsPage({
  pharmacistMode,
  onPharmacistModeChange,
}: DrugDetailsPageProps) {
  const { product_id } = useParams<{ product_id: string }>();
  const navigate = useNavigate();
  const reducedMotion = useReducedMotion();

  const [product, setProduct] = useState<DrugProduct | null>(null);
  const [alternatives, setAlternatives] = useState<AlternativesData | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [loading, setLoading] = useState(true);
  const [altLoading, setAltLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [altError, setAltError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [demoMode, setDemoMode] = useState(false);

  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(async () => {
    if (!product_id) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setAltLoading(true);
    setError(null);
    setAltError(null);
    setNotFound(false);

    // Fetch product + alternatives in parallel
    const productPromise = getProduct(product_id, controller.signal);
    const altPromise = getAlternatives(product_id, controller.signal);

    // Product
    try {
      const res = await productPromise;
      setProduct(res.data);
      setEvidence(res.evidence);
      setDemoMode(isDemoMode());
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      if (err instanceof ApiTransportError && err.statusCode === 404) {
        setNotFound(true);
      } else {
        setError(
          err instanceof ApiTransportError
            ? err.message
            : "حدث خطأ أثناء تحميل بيانات الدواء.",
        );
      }
    } finally {
      setLoading(false);
    }

    // Alternatives
    try {
      const res = await altPromise;
      setAlternatives(res.data);
      // Merge evidence (dedupe by source_id)
      setEvidence((prev) => {
        const ids = new Set(prev.map((e) => e.source_id));
        return [...prev, ...res.evidence.filter((e) => !ids.has(e.source_id))];
      });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setAltError(
        err instanceof ApiTransportError
          ? err.message
          : "حدث خطأ أثناء تحميل البدائل.",
      );
    } finally {
      setAltLoading(false);
    }
  }, [product_id]);

  useEffect(() => {
    fetchData();
    return () => abortRef.current?.abort();
  }, [fetchData]);

  // ── 404 ────────────────────────────────────────────────
  if (notFound) {
    return (
      <div className="min-h-screen bg-base text-pine" dir="rtl">
        <Navbar pharmacistMode={pharmacistMode} onPharmacistModeChange={onPharmacistModeChange} />
        <main className="mx-auto max-w-4xl px-6 py-16 text-center">
          <h1 className="text-2xl font-bold text-pine">الدواء غير موجود</h1>
          <p className="mt-3 text-sm text-forest/85">
            لم يتم العثور على دواء بالمعرّف "{product_id}".
          </p>
          <button
            type="button"
            onClick={() => navigate("/search")}
            className="mt-6 rounded-lg bg-pine px-5 py-2.5 text-sm font-bold text-base transition-opacity hover:opacity-90"
          >
            العودة للبحث
          </button>
        </main>
      </div>
    );
  }

  // ── Loading ────────────────────────────────────────────
  if (loading) {
    return (
      <div className="min-h-screen bg-base text-pine" dir="rtl">
        <Navbar pharmacistMode={pharmacistMode} onPharmacistModeChange={onPharmacistModeChange} />
        <main className="mx-auto flex max-w-4xl items-center justify-center px-6 py-24">
          <div className="flex items-center gap-3 text-forest/80">
            <RefreshCw className="h-5 w-5 animate-spin" aria-hidden="true" />
            <p className="text-sm">جارٍ تحميل بيانات الدواء…</p>
          </div>
        </main>
      </div>
    );
  }

  // ── Error ──────────────────────────────────────────────
  if (error !== null || product === null) {
    return (
      <div className="min-h-screen bg-base text-pine" dir="rtl">
        <Navbar pharmacistMode={pharmacistMode} onPharmacistModeChange={onPharmacistModeChange} />
        <main className="mx-auto max-w-4xl px-6 py-16 text-center">
          <p className="text-sm text-forest/85">{error ?? "حدث خطأ غير متوقع."}</p>
          <button
            type="button"
            onClick={fetchData}
            className="mt-4 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
          >
            إعادة المحاولة
          </button>
        </main>
      </div>
    );
  }

  // ── Main content ───────────────────────────────────────
  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar pharmacistMode={pharmacistMode} onPharmacistModeChange={onPharmacistModeChange} />

      <main className="mx-auto max-w-4xl px-6 py-8 sm:py-12">
        {/* Top navigation bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="flex items-center gap-1.5 text-sm text-forest/85 transition-colors hover:text-forest"
          >
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
            رجوع
          </button>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/search"
              className="inline-flex items-center gap-1.5 rounded-lg border border-sage/50 px-3 py-1.5 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
            >
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              بحث الأدوية
            </Link>
            <Link
              to="/scan-rx"
              className="inline-flex items-center gap-1.5 rounded-lg border border-sage/50 px-3 py-1.5 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
            >
              <Camera className="h-3.5 w-3.5" aria-hidden="true" />
              مسح الروشتة
            </Link>
          </div>
        </div>

        {/* Demo indicator */}
        {demoMode && (
          <div className="mb-6 flex items-center gap-2 rounded-lg border border-sage/50 bg-base px-3 py-2 text-xs text-forest/80">
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>وضع تجريبي – البيانات من الكتالوج المحلي</span>
          </div>
        )}

        {/* Section header */}
        <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">
          DRUG DETAILS
        </p>

        {/* Product identity */}
        <motion.div
          initial={reducedMotion ? false : { opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reducedMotion ? 0 : 0.35 }}
          className="mt-4 rounded-2xl border border-sage/50 bg-card"
        >
          {/* Name & price */}
          <div className="flex flex-wrap items-start justify-between gap-4 p-5 sm:p-6">
            <div className="flex min-w-0 flex-1 items-start gap-4 sm:gap-5">
              <DrugImageSlot
                imageUrl={product.image_url}
                alt={product.name_ar}
                size="showcase"
              />
              <div className="min-w-0 flex-1">
                <h1 className="text-xl font-bold text-pine sm:text-2xl">{product.name_ar}</h1>
                {product.name_en !== null && (
                  <p className="mt-1 font-english text-sm text-forest/85" dir="ltr">
                    {product.name_en}
                  </p>
                )}
                <p className="mt-2 text-xs text-forest/80">
                  {product.manufacturer ?? "الشركة المصنعة غير محددة"}
                </p>
              </div>
            </div>
            {product.price_egp !== null && (
              <div className="shrink-0 text-end" dir="ltr">
                <p className="text-[0.65rem] text-forest/80">السعر الرسمي</p>
                <p className="mt-1 font-english text-2xl font-bold text-pine">
                  {product.price_egp}{" "}
                  <span className="text-xs font-medium text-forest/85">EGP</span>
                </p>
              </div>
            )}
          </div>

          {/* Clinical details */}
          <div className="border-t border-sage/50 p-5 sm:p-6">
            {/* Ingredients */}
            <h2 className="mb-3 text-sm font-bold text-pine">المواد الفعالة</h2>
            <div className="flex flex-wrap gap-2">
              {product.ingredients.map((ing) => (
                <span
                  key={`${ing.inn}-${ing.strength}`}
                  className="rounded-full border border-sage/50 px-3 py-1.5 font-english text-xs text-forest/90"
                  dir="ltr"
                >
                  {ing.inn} {ing.strength} {ing.unit}
                </span>
              ))}
            </div>

            {/* Form / Route / Release */}
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl bg-base p-3">
                <p className="text-[0.65rem] text-forest/75">الشكل الصيدلي</p>
                <p className="mt-1 text-sm font-bold text-forest/95">
                  {product.dosage_form !== null
                    ? FORM_AR[product.dosage_form] ?? product.dosage_form
                    : "غير محدد"}
                </p>
              </div>
              <div className="rounded-xl bg-base p-3">
                <p className="text-[0.65rem] text-forest/75">طريقة الاستخدام</p>
                <p className="mt-1 text-sm font-bold text-forest/95">
                  {product.route !== null
                    ? ROUTE_AR[product.route] ?? product.route
                    : "غير محدد"}
                </p>
              </div>
              <div className="rounded-xl bg-base p-3">
                <p className="text-[0.65rem] text-forest/75">نوع الإطلاق</p>
                <p className="mt-1 text-sm font-bold text-forest/95">
                  {product.release !== null
                    ? RELEASE_AR[product.release] ?? product.release
                    : "غير محدد"}
                </p>
              </div>
              <div className="rounded-xl bg-base p-3">
                <p className="text-[0.65rem] text-forest/75">العبوة</p>
                <p className="mt-1 text-sm font-bold text-forest/95">
                  {product.pack_text ?? "غير محدد"}
                </p>
              </div>
            </div>
          </div>

          {/* Safety warnings */}
          <div className="border-t border-sage/50 p-5 sm:p-6">
            <h2 className="mb-3 text-sm font-bold text-pine">تحذيرات الأمان</h2>

            <div className="space-y-3">
              {/* NTI */}
              {product.nti_status === "yes" && (
                <div className="rounded-xl border border-forest/70 bg-base p-4 text-pine" role="alert">
                  <div className="flex items-start gap-3">
                    <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                    <div>
                      <p className="text-sm font-bold">دواء حساس (NTI)</p>
                      <p className="mt-1 text-xs leading-5 text-forest/85">
                        لا تغير الاسم التجاري دون استشارة الصيدلي أو الطبيب.
                      </p>
                    </div>
                  </div>
                </div>
              )}
              {product.nti_status === "unknown" && (
                <div className="rounded-xl border border-sage/50 bg-base p-4 text-pine" role="alert">
                  <div className="flex items-start gap-3">
                    <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                    <div>
                      <p className="text-sm font-bold">حالة NTI غير مؤكدة</p>
                      <p className="mt-1 text-xs leading-5 text-forest/85">
                        يُنصح باستشارة الصيدلي قبل أي تبديل.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {/* Do Not Crush */}
              {product.do_not_crush_status === "yes" && (
                <div className="rounded-xl border border-forest/70 bg-base p-4 text-pine" role="alert">
                  <div className="flex items-start gap-3">
                    <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                    <div>
                      <p className="text-sm font-bold">لا يُسحق ولا يُمضغ</p>
                      <p className="mt-1 text-xs leading-5 text-forest/85">
                        يجب بلع هذا القرص كاملاً.
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {/* Review required */}
              {product.review_required && (
                <div className="rounded-xl border border-sage/50 bg-base p-4 text-pine" role="alert">
                  <div className="flex items-start gap-3">
                    <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                    <p className="text-sm font-bold">يتطلب مراجعة الصيدلي</p>
                  </div>
                </div>
              )}

              {/* Safe */}
              {product.nti_status === "no" &&
                product.do_not_crush_status === "no" &&
                !product.review_required && (
                  <div className="rounded-xl border border-sage/50 bg-base p-4">
                    <div className="flex items-center gap-3 text-forest/85">
                      <ShieldCheck className="h-5 w-5 shrink-0" aria-hidden="true" />
                      <p className="text-sm">لا توجد تحذيرات أمان خاصة.</p>
                    </div>
                  </div>
                )}
            </div>
          </div>
        </motion.div>

        {/* Alternatives */}
        <div className="mt-8">
          <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">
            ALTERNATIVES
          </p>
          <h2 className="mt-3 mb-4 text-xl font-bold text-pine">البدائل المطابقة</h2>

          <AlternativesList
            data={alternatives}
            referenceNtiStatus={product.nti_status}
            pharmacistMode={pharmacistMode}
            loading={altLoading}
            error={altError}
            onRetry={fetchData}
            onCandidateClick={(id) => navigate(`/drugs/${id}`)}
          />
        </div>

        {/* Evidence */}
        {evidence.length > 0 && (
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
      </main>
    </div>
  );
}
