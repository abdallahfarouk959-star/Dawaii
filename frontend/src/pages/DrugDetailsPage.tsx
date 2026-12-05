import { useCallback, useEffect, useRef, useState } from "react";
import { RxComingSoonBadge } from "../components/RxComingSoonBadge.tsx";
import { Link, useParams, useNavigate } from "react-router-dom";
import { ArrowRight, ShieldAlert, RefreshCw, Search, Camera, MapPin } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { AlternativesList } from "../components/AlternativesList.tsx";
import { DrugImageSlot } from "../components/DrugImageSlot.tsx";
import { getProduct, getAlternatives, ApiTransportError } from "../services/dawaiApi.ts";
import { displayForm, displayPrice, RELEASE_AR } from "../utils/drugDisplay.ts";
import { usageBullets } from "../utils/drugDescription.ts";
import { getPatientSafetyWarnings } from "../utils/patientSafety.ts";
import { trustedSourceLabel } from "../utils/trustedSources.ts";
import { TranslatedMedicalText } from "../components/TranslatedMedicalText.tsx";
import { usePatient } from "../context/PatientContext.tsx";
import type { DrugDetail, AlternativesResponse } from "../types/api.ts";

export default function DrugDetailsPage() {
  const { profile, medications, user } = usePatient();
  const { drug_id } = useParams<{ drug_id: string }>();
  const navigate = useNavigate();
  const [product, setProduct] = useState<DrugDetail | null>(null);
  const [alternatives, setAlternatives] = useState<AlternativesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [altLoading, setAltLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [altError, setAltError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const fetchData = useCallback(() => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setProduct(null);
    setAlternatives(null);
    setError(null);
    setAltError(null);
    setNotFound(false);

    const drugId = Number(drug_id);
    if (!drug_id || !/^\d+$/.test(drug_id) || !Number.isSafeInteger(drugId) || drugId < 1) {
      setNotFound(true);
      setLoading(false);
      setAltLoading(false);
      return;
    }
    setLoading(true);
    setAltLoading(true);

    void getProduct(drugId, controller.signal).then((result) => {
      if (!controller.signal.aborted) setProduct(result);
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      if (error instanceof ApiTransportError && error.statusCode === 404) setNotFound(true);
      else setError(error instanceof ApiTransportError ? error.message : "حدث خطأ أثناء تحميل بيانات الدواء.");
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });

    void getAlternatives(drugId, controller.signal).then((result) => {
      if (!controller.signal.aborted) setAlternatives(result);
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) {
        setAltError(error instanceof ApiTransportError ? error.message : "حدث خطأ أثناء تحميل البدائل.");
      }
    }).finally(() => {
      if (!controller.signal.aborted) setAltLoading(false);
    });
  }, [drug_id]);

  useEffect(() => {
    fetchData();
    return () => abortRef.current?.abort();
  }, [fetchData]);

  if (notFound) {
    return (
      <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
        <Navbar />
        <main className="mx-auto min-w-0 max-w-4xl px-4 py-12 text-center sm:px-6 sm:py-16">
          <h1 className="text-2xl font-bold text-pine">الدواء غير موجود</h1>
          <p className="mt-3 text-sm text-forest/85">لم يتم العثور على دواء بالمعرّف "{drug_id}".</p>
          <Link to="/search" className="mt-6 inline-flex min-h-11 items-center justify-center rounded-xl bg-pine px-5 py-2.5 text-sm font-bold text-base">
            العودة للبحث
          </Link>
        </main>
      </div>
    );
  }
  if (loading) {
    return (
      <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
        <Navbar />
        <main className="mx-auto flex min-w-0 max-w-4xl items-center justify-center gap-3 px-4 py-24 text-forest/80 sm:px-6" aria-busy="true" role="status">
          <RefreshCw className="h-5 w-5 animate-spin" aria-hidden="true" />
          <p className="text-sm">جارٍ تحميل بيانات الدواء…</p>
        </main>
      </div>
    );
  }
  if (error !== null || product === null) {
    return (
      <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
        <Navbar />
        <main className="mx-auto min-w-0 max-w-4xl px-4 py-12 text-center sm:px-6 sm:py-16">
          <p className="text-sm text-forest/85" role="alert">{error ?? "حدث خطأ غير متوقع."}</p>
          <button type="button" onClick={fetchData} className="mt-4 min-h-11 rounded-xl border border-sage/50 px-4 py-2 text-xs text-forest/90">
            إعادة المحاولة
          </button>
        </main>
      </div>
    );
  }

  const facts = [
    ["التركيز", product.strength_display ?? "غير محدد"],
    ["الشكل الصيدلي", displayForm(product.dosage_form)],
    ["نوع الإطلاق", RELEASE_AR[product.release_type]],
    ["الفئة", product.category_name_ar ?? "غير محددة"],
  ];
  const usage = usageBullets(product.usage_ar);
  const pharmacology = product.pharmacology_en?.trim();
  const nameAr = product.name_ar?.trim();
  const preserveTerms = [product.name_en, ...product.active_ingredients];
  const clinicalSections = [
    ["نظرة عامة", product.overview_ar],
    ["المكونات المسجلة", product.ingredients_ar],
    ["الجرعة وطريقة الاستخدام", product.dosage_ar],
    ["الآثار الجانبية", product.side_effects_ar],
    ["موانع الاستعمال", product.contraindications_ar],
    ["التحذيرات والاحتياطات", product.warnings_ar],
  ].filter((section): section is [string, string] => Boolean(section[1]?.trim()));
  const patientWarnings = user ? getPatientSafetyWarnings({
    ...product,
    safety_flags: alternatives?.safety_flags ?? [],
  }, profile, medications) : [];

  return (
    <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
      <Navbar />
      <main className="mx-auto min-w-0 max-w-4xl px-4 py-7 sm:px-6 sm:py-12">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <button type="button" onClick={() => window.history.state?.idx > 0 ? navigate(-1) : navigate("/search")} className="flex min-h-11 items-center gap-1.5 rounded-lg px-2 text-sm text-forest/85">
            <ArrowRight className="h-4 w-4" aria-hidden="true" /> رجوع
          </button>
          <div className="flex flex-wrap gap-2">
            <Link
              to={`/pharmacies?drug=${encodeURIComponent(product.name_en)}`}
              className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-pine px-3 py-2 text-xs font-bold text-base transition-opacity hover:opacity-90"
            >
              <MapPin className="h-3.5 w-3.5" aria-hidden="true" /> ابحث في أقرب صيدلية
            </Link>
            <Link to="/search" className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-sage/50 px-3 py-2 text-xs text-forest/90">
              <Search className="h-3.5 w-3.5" aria-hidden="true" /> بحث الأدوية
            </Link>
            <Link to="/scan-rx" className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-sage/50 px-3 py-2 text-xs text-forest/90">
              <Camera className="h-3.5 w-3.5" aria-hidden="true" /> قراءة الروشتة
              <RxComingSoonBadge />
            </Link>
          </div>
        </div>
        {patientWarnings.length > 0 && (
          <div className="mb-5 rounded-2xl border border-forest/70 bg-card p-4 text-pine" role="alert">
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <div>
                <p className="text-sm font-bold">تنبيه متعلق بملفك الصحي</p>
                <ul className="mt-1 list-inside list-disc space-y-1 text-sm leading-6">
                  {patientWarnings.map((warning) => <li key={warning}>{warning}</li>)}
                </ul>
              </div>
            </div>
          </div>
        )}
        <div className="min-w-0 rounded-2xl border border-sage/50 bg-card">
          <div className="flex flex-wrap items-start justify-between gap-4 p-5 sm:p-6">
            <div className="flex min-w-0 basis-full items-start gap-4 sm:flex-1 sm:basis-0">
              <DrugImageSlot
                imageUrl={product.image_url}
                alt={nameAr || product.name_en}
                priceEgp={product.price_egp}
                barcode={product.barcode}
                size="showcase"
              />
              <div className="min-w-0 flex-1">
                <h1 className="break-words text-xl font-bold text-pine [overflow-wrap:anywhere] sm:text-2xl" dir="auto">{nameAr || product.name_en}</h1>
                {nameAr && (
                  <p className="mt-1 break-words font-english text-sm text-forest/85 [overflow-wrap:anywhere]" dir="ltr">{product.name_en}</p>
                )}
                <p className="mt-2 break-words text-xs text-forest/80 [overflow-wrap:anywhere]">{product.manufacturer ?? "الشركة المصنعة غير محددة"}</p>
                {product.unavailable && <p className="mt-2 text-sm font-bold">الدواء غير متاح حالياً</p>}
              </div>
            </div>
            <div className="shrink-0 text-end">
              <p className="text-xs text-forest/80">السعر الفعلي للدواء</p>
              <p className="mt-1 font-english text-xl font-bold text-pine" dir="auto">{displayPrice(product.price_egp)}</p>
              {product.price_updated_at !== null && <p className="mt-1 text-xs text-forest/80">آخر تحديث: {product.price_updated_at}</p>}
              {product.price_stale && <p className="mt-1 text-xs text-forest/80">قد يكون السعر قديماً، تأكد من الصيدلية.</p>}
            </div>
          </div>

          <div className="min-w-0 border-t border-sage/50 p-5 sm:p-6">
            <h2 className="mb-3 text-sm font-bold text-pine">المواد الفعالة</h2>
            <div className="min-w-0 flex flex-wrap gap-1.5">
              {product.active_ingredients.map((ingredient, index) => (
                <span key={`${ingredient}-${index}`} className="max-w-full rounded-xl border border-sage/50 px-2.5 py-1 font-english text-xs leading-snug whitespace-normal break-words [overflow-wrap:anywhere] text-left text-forest/90" dir="ltr">
                  {ingredient}
                </span>
              ))}
              {product.active_ingredients.length === 0 && <p className="text-sm text-forest/80">المادة الفعالة غير محددة</p>}
            </div>
            {product.barcode?.trim() && (
              <div className="mt-3">
                <span className="inline-flex flex-wrap items-center gap-1.5 rounded-full border border-sage/50 bg-base px-2.5 py-1 text-xs text-forest/90">
                  <span>الباركود</span>
                  <bdi className="font-english" dir="ltr">{product.barcode}</bdi>
                </span>
              </div>
            )}
            <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {facts.map(([label, value]) => (
                <div key={label} className="min-w-0 break-words rounded-xl bg-base p-3 [overflow-wrap:anywhere]">
                  <dt className="text-xs text-forest/75">{label}</dt>
                  <dd className="mt-1 text-sm font-bold text-forest/95"><bdi dir="auto">{value}</bdi></dd>
                </div>
              ))}
            </dl>
            {product.therapeutic_uses?.length ? (
              <div className="mt-4">
                <h3 className="text-xs font-bold text-pine">الاستخدامات العلاجية</h3>
                <div className="mt-2 flex min-w-0 flex-wrap gap-1.5">
                  {product.therapeutic_uses.map((use, index) => (
                    <span key={`${use}-${index}`} className="max-w-full break-words rounded-xl border border-sage/50 bg-base px-2.5 py-1 text-xs leading-snug text-forest/90 [overflow-wrap:anywhere]">
                      <TranslatedMedicalText text={use} preserveTerms={preserveTerms} />
                    </span>
                  ))}
                </div>
              </div>
            ) : null}
          </div>

          {(usage.length > 0 || pharmacology) && (
            <section aria-labelledby="drug-description" className="min-w-0 border-t border-sage/50 p-5 sm:p-6">
              <h2 id="drug-description" className="mb-3 text-sm font-bold text-pine">عن الدواء</h2>
              <div className="min-w-0 space-y-4">
                {usage.length > 0 && (
                  <ul dir="rtl" className="list-disc space-y-2 ps-5 text-sm leading-7 text-forest/85">
                    {usage.map((text, index) => (
                      <li key={index} className="break-words [overflow-wrap:anywhere]">
                        <TranslatedMedicalText text={text} preserveTerms={preserveTerms} />
                      </li>
                    ))}
                  </ul>
                )}
                {pharmacology && (
                  <div className="min-w-0">
                    <p className="text-xs text-forest/75">المعلومات الدوائية المسجلة</p>
                    <p className="mt-1 whitespace-pre-line break-words [overflow-wrap:anywhere] text-sm text-forest/95">
                      <TranslatedMedicalText text={pharmacology} preserveTerms={preserveTerms} />
                    </p>
                  </div>
                )}
                {clinicalSections.map(([heading, text]) => (
                  <div key={heading} className="min-w-0">
                    <p className="text-xs font-bold text-forest/80">{heading}</p>
                    <p className="mt-1 whitespace-pre-line break-words text-sm leading-7 text-forest/95 [overflow-wrap:anywhere]">
                      <TranslatedMedicalText text={text} preserveTerms={preserveTerms} />
                    </p>
                  </div>
                ))}
              </div>
            </section>
          )}

          <div className="border-t border-sage/50 p-5 sm:p-6">
            <h2 className="mb-3 text-sm font-bold text-pine">تحذيرات الأمان</h2>
            {altLoading ? <p className="text-sm text-forest/80">جارٍ تحميل تحذيرات الأمان…</p>
              : alternatives === null ? <p className="text-sm text-forest/80">تعذر تحميل تحذيرات الأمان.</p>
              : alternatives.safety_flags.length === 0 ? <p className="text-sm text-forest/80">لا توجد تحذيرات مسجلة لهذا الدواء.</p>
              : <div className="space-y-3">
                {alternatives.safety_flags.map((flag, index) => (
                  <div key={`${flag.type}-${index}`} className="flex items-start gap-3 rounded-xl border border-forest/70 bg-base p-4 text-pine">
                    <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                    <div className="min-w-0">
                      <p className="text-sm font-bold leading-7">
                        <TranslatedMedicalText text={flag.message_ar || flag.message_en} preserveTerms={preserveTerms} />
                      </p>
                      <p className="mt-1 text-xs text-forest/85">
                        {trustedSourceLabel(flag.source)} · {flag.verification_status === "PHARMACIST_REVIEWED" ? "تمت المراجعة بواسطة صيدلي" : "بيانات أولية"}
                      </p>
                    </div>
                  </div>
                ))}
              </div>}
          </div>
        </div>

        <div className="mt-8">
          <h2 className="mt-0 mb-4 text-xl font-bold text-pine">البدائل والخيارات المرتبطة</h2>
          <AlternativesList
            data={alternatives}
            loading={altLoading}
            error={altError}
            onRetry={fetchData}
            onCandidateClick={(id) => navigate(`/drugs/${id}`)}
          />
        </div>
      </main>
    </div>
  );
}
