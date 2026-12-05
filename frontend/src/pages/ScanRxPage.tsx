import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { ChevronLeft, FlaskConical, MessageCircle, ScanLine, Search, ShieldAlert } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { RxUploader } from "../components/RxUploader.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { ApiTransportError, extractPrescription, getAlternatives, getProduct } from "../services/dawaiApi.ts";
import { usePatient } from "../context/PatientContext.tsx";
import { getPatientSafetyWarnings, type SafetyDrug } from "../utils/patientSafety.ts";
import { TranslatedMedicalText } from "../components/TranslatedMedicalText.tsx";
import type { RxExtractItem, RxExtractResponse, RxMatchStatus } from "../types/api.ts";
import { isRxScannerEnabled } from "../utils/rxScanner.ts";

const RX_ERROR_MESSAGES: Record<string, string> = {
  FILE_TOO_LARGE: "حجم الصورة أو دقتها يتجاوز الحد المسموح. اختر صورة أصغر من ٨ ميجابايت وبدقة أقل من ٢٠ مليون بكسل.",
  UNSUPPORTED_MEDIA_TYPE: "صيغة الصورة غير مدعومة أو الملف تالف. اختر صورة ثابتة بصيغة JPEG أو PNG أو WebP.",
  LOW_IMAGE_QUALITY: "الصورة غير واضحة بما يكفي لقراءة الروشتة. أعد التصوير بإضاءة جيدة وتأكد من وضوح الكتابة.",
  VISION_UNAVAILABLE: "خدمة قراءة الروشتات غير متاحة حاليًا. حاول مرة أخرى لاحقًا أو ابحث عن الدواء يدويًا.",
};

const RX_STATUS_LABELS: Record<RxMatchStatus, string> = {
  MATCHED: "تم العثور على تطابق",
  AMBIGUOUS: "تطابق غير مؤكد",
  NOT_FOUND: "لم يُعثر على تطابق",
};

function RxItemCard({ item }: { item: RxExtractItem }) {
  const { user, profile, medications } = usePatient();
  const [candidateDetails, setCandidateDetails] = useState<Record<number, SafetyDrug>>({});
  const searchPath = `/search?q=${encodeURIComponent(item.extracted.name)}`;
  const hasMatches = item.status === "MATCHED" || item.status === "AMBIGUOUS";
  const preserveTerms = item.candidates.flatMap((candidate) => [candidate.name_en, ...candidate.active_ingredients]);
  const unmatchedWarnings = user && item.candidates.length === 0
    ? getPatientSafetyWarnings({ name_en: item.extracted.name }, profile, medications)
    : [];

  useEffect(() => {
    if (!user || item.candidates.length === 0) return;
    const controller = new AbortController();
    void Promise.all(item.candidates.map(async (candidate) => {
      try {
        const [detail, alternatives] = await Promise.all([
          getProduct(candidate.id, controller.signal),
          getAlternatives(candidate.id, controller.signal),
        ]);
        return [candidate.id, { ...detail, safety_flags: alternatives.safety_flags }] as const;
      } catch {
        return [candidate.id, candidate] as const;
      }
    })).then((results) => {
      if (!controller.signal.aborted) setCandidateDetails((current) => ({ ...current, ...Object.fromEntries(results) }));
    });
    return () => controller.abort();
  }, [item.candidates, user]);

  return (
    <article className="min-w-0 rounded-2xl border border-sage/50 bg-card p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="break-words text-base font-bold text-pine" dir="auto">
            {item.extracted.name}
          </h3>
          <p className="mt-1 text-xs text-forest/85">{RX_STATUS_LABELS[item.status]}</p>
        </div>
        <span className="shrink-0 rounded-full border border-sage/50 px-2.5 py-1 text-xs text-forest/85">
          الثقة: <bdi dir="ltr">{Math.round(item.confidence * 100)}%</bdi>
        </span>
      </div>

      <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
        <div className="min-w-0">
          <dt className="text-xs text-forest/75">التركيز</dt>
          <dd className="mt-1 break-words text-pine" dir="auto">
            {item.extracted.strength ?? "غير مذكور"}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-xs text-forest/75">الشكل الدوائي</dt>
          <dd className="mt-1 break-words text-pine" dir="auto">
            {item.extracted.form ?? "غير مذكور"}
          </dd>
        </div>
        <div className="min-w-0 sm:col-span-2">
          <dt className="text-xs text-forest/75">التعليمات المكتوبة</dt>
          <dd className="mt-1 whitespace-pre-line break-words leading-6 text-pine" dir="auto">
            {item.extracted.instructions
              ? <TranslatedMedicalText text={item.extracted.instructions} preserveTerms={preserveTerms} />
              : "لم تُذكر تعليمات"}
          </dd>
        </div>
        <div className="min-w-0 sm:col-span-2">
          <dt className="text-xs text-forest/75">النص الأصلي في الروشتة</dt>
          <dd className="mt-1 whitespace-pre-line break-words leading-6 text-forest/85" dir="auto">
            {item.raw_text}
          </dd>
        </div>
      </dl>

      {item.status === "AMBIGUOUS" && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-sage/50 bg-base p-3" role="alert">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forest/90" aria-hidden="true" />
          <p className="text-xs leading-6 text-forest/85">
            التطابق غير مؤكد. راجع الاسم والتركيز والشكل الدوائي قبل اختيار الدواء، أو ابحث يدويًا.
          </p>
        </div>
      )}

      {item.confidence < 0.7 && item.status !== "AMBIGUOUS" && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-sage/50 bg-base p-3" role="alert">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forest/80" aria-hidden="true" />
          <p className="text-xs text-forest/80">مستوى الثقة منخفض – يُنصح بالتحقق يدويًا.</p>
        </div>
      )}

      {unmatchedWarnings.length > 0 && (
        <div className="mt-3 rounded-xl border border-forest/70 bg-base p-3 text-pine" role="alert">
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forest" aria-hidden="true" />
            <div>
              <p className="text-xs font-bold">تنبيه متعلق بملفك الصحي</p>
              <ul className="mt-1 list-inside list-disc space-y-1 text-xs leading-6 text-forest/90">
                {unmatchedWarnings.map((warning) => <li key={warning}>{warning}</li>)}
              </ul>
            </div>
          </div>
        </div>
      )}

      {hasMatches && (
        <div className="mt-4 space-y-3">
          <h4 className="text-sm font-bold text-forest">
            {item.status === "MATCHED" ? "الأدوية المطابقة" : "الأدوية المحتملة"}
          </h4>
          {item.candidates.map((candidate) => (
            <div key={candidate.id} className="space-y-2">
              <DrugCard product={candidate} />
              {user && (() => {
                const warnings = getPatientSafetyWarnings(candidateDetails[candidate.id] ?? candidate, profile, medications);
                return warnings.length > 0 ? (
                  <div className="rounded-xl border border-forest/70 bg-base p-3 text-pine" role="alert">
                    <div className="flex items-start gap-2">
                      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forest" aria-hidden="true" />
                      <div>
                        <p className="text-xs font-bold">تنبيه متعلق بملفك الصحي</p>
                        <ul className="mt-1 list-inside list-disc space-y-1 text-xs leading-6 text-forest/90">
                          {warnings.map((warning) => <li key={warning}>{warning}</li>)}
                        </ul>
                      </div>
                    </div>
                  </div>
                ) : null;
              })()}
              <Link
                to={`/drugs/${candidate.id}`}
                aria-label={`عرض تفاصيل ${candidate.name_ar?.trim() || candidate.name_en} والبدائل`}
                className="inline-flex min-h-11 max-w-full flex-wrap items-center gap-2 rounded-xl bg-pine px-4 py-2.5 text-start text-sm font-bold text-base transition-opacity hover:opacity-90"
              >
                عرض التفاصيل والبدائل
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          ))}
          <Link
            to={searchPath}
            className="inline-flex min-h-11 max-w-full flex-wrap items-center gap-2 rounded-xl border border-sage/50 px-4 py-2.5 text-sm text-forest/90 transition-colors hover:border-forest hover:text-forest"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
            البحث يدويًا باسم الدواء
          </Link>
        </div>
      )}

      {item.status === "NOT_FOUND" && (
        <div className="mt-4 rounded-xl border border-sage/50 bg-base p-4">
          <p className="text-sm leading-6 text-forest/85">
            لم نعثر على دواء مطابق للاسم المستخرج. يمكنك البحث يدويًا ومراجعة كتابة الاسم.
          </p>
          <Link
            to={searchPath}
            className="mt-3 inline-flex min-h-11 max-w-full flex-wrap items-center gap-2 rounded-xl border border-sage/50 px-4 py-2.5 text-sm text-forest/90 transition-colors hover:border-forest hover:text-forest"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
            البحث باسم الدواء
          </Link>
        </div>
      )}
    </article>
  );
}

export default function ScanRxPage() {
  if (isRxScannerEnabled) return <EnabledScanRxPage />;

  return (
    <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl" lang="ar">
      <Navbar />
      <main className="mx-auto flex min-h-[calc(100svh-4rem)] w-full max-w-4xl items-center justify-center px-4 py-10 sm:px-6 sm:py-16">
        <section aria-labelledby="rx-coming-soon-heading" className="w-full rounded-3xl border border-sage/60 bg-card p-6 text-center shadow-sm sm:p-12">
          <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center rounded-2xl border border-sage/50 bg-base text-forest" aria-hidden="true">
            <ScanLine className="h-8 w-8" />
          </div>
          <span className="inline-flex items-center gap-2 rounded-full border border-sage/60 bg-base px-4 py-1.5 text-xs font-semibold text-forest">
            <span>قريباً</span><span aria-hidden="true">•</span><bdi dir="ltr" lang="en">Coming Soon</bdi>
          </span>
          <h1 id="rx-coming-soon-heading" className="mt-6 text-2xl font-bold leading-relaxed text-pine sm:text-3xl">
            قارئ الروشتات الذكي قادم قريباً
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-sm leading-8 text-forest/90 sm:text-[1rem] sm:leading-8">
            نضع اللمسات الأخيرة على خدمة قراءة الروشتات بالذكاء الاصطناعي، مع تحسين دقة القراءة واستقرار الخدمة السحابية قبل إتاحتها للجميع.
          </p>
          <p className="mx-auto mt-3 max-w-xl text-sm leading-7 text-forest/90">
            جميع خدمات دوائي الأخرى متاحة الآن. ابحث عن دوائك وقارن الأسعار، أو اسأل مساعد دوائي الذكي.
          </p>
          <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row sm:flex-wrap">
            <Link to="/search" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-pine px-5 py-3 text-sm font-bold text-base transition-opacity hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-forest">
              <Search className="h-4 w-4 shrink-0" aria-hidden="true" />
              البحث عن دواء ومقارنة الأسعار
            </Link>
            <Link to="/chat" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-sage/60 bg-base px-5 py-3 text-sm font-bold text-forest transition-colors hover:border-forest focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-forest">
              <MessageCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              اسأل دوائي (المساعد الذكي)
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}

function EnabledScanRxPage() {
  const reducedMotion = useReducedMotion();
  const [result, setResult] = useState<RxExtractResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const doUpload = useCallback(async (file: File) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await extractPrescription(file, controller.signal);
      if (controller.signal.aborted) return;
      setResult(response);
    } catch (err) {
      if (controller.signal.aborted) return;
      setError(
        err instanceof ApiTransportError
          ? RX_ERROR_MESSAGES[err.code] ?? err.message
          : "حدث خطأ أثناء تحليل الروشتة. يُرجى المحاولة مرة أخرى.",
      );
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, []);

  const handleFileSelected = (file: File) => {
    setPendingFile(file);
    void doUpload(file);
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    setLoading(false);
  };

  const handleReset = () => {
    abortRef.current?.abort();
    setLoading(false);
    setResult(null);
    setError(null);
    setPendingFile(null);
  };

  return (
    <div className="min-h-screen overflow-x-hidden bg-base text-pine" dir="rtl">
      <Navbar />

      <main className="mx-auto min-w-0 max-w-4xl px-4 py-7 sm:px-6 sm:py-12" aria-busy={loading}>
        <h1 className="mt-0 text-2xl font-bold text-pine sm:text-3xl">اقرأ روشتتك</h1>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm leading-7 text-forest/85">
            صوّر الروشتة وسنستخرج أسماء الأدوية تلقائيًا لمقارنتها وإيجاد البدائل.
          </p>
          <Link
            to="/search"
            className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-sage/50 px-3 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
          >
            <Search className="h-3.5 w-3.5" aria-hidden="true" />
            أو ابحث باسم الدواء
          </Link>
        </div>

        <div className="mt-6">
          <RxUploader
            onFileSelected={handleFileSelected}
            onCancel={handleCancel}
            onReset={handleReset}
            uploading={loading}
            disabled={loading}
          />
        </div>

        {loading && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-6" role="status">
            <div className="flex items-center gap-3 text-forest/80">
              <motion.div
                animate={reducedMotion ? {} : { rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="h-5 w-5 rounded-full border-2 border-sage/50 border-t-forest"
                aria-hidden="true"
              />
              <p className="text-sm">جارٍ تحليل الروشتة…</p>
            </div>
          </div>
        )}

        {error !== null && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-6" role="alert">
            <p className="text-sm leading-7 text-forest/85">{error}</p>
            {pendingFile && (
              <button
                type="button"
                onClick={() => void doUpload(pendingFile)}
                className="mt-3 min-h-11 rounded-xl border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
              >
                إعادة المحاولة
              </button>
            )}
          </div>
        )}

        {result !== null && (
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reducedMotion ? 0 : 0.35 }}
            className="mt-8 min-w-0 space-y-6"
          >
            {result.items.length > 0 ? (
              <section className="space-y-4" aria-labelledby="rx-items-heading">
                <h2 id="rx-items-heading" className="text-lg font-bold text-pine">الأدوية المستخرجة</h2>
                {result.items.map((item, index) => (
                  <RxItemCard key={`${item.raw_text}-${index}`} item={item} />
                ))}
              </section>
            ) : (
              <div className="min-w-0 rounded-2xl border border-sage/50 bg-card p-4 sm:p-5">
                <p className="text-sm leading-7 text-forest/85">لم تُستخرج أسماء أدوية من هذه الصورة. يمكنك اختيار صورة أوضح أو البحث يدويًا.</p>
                <Link to="/search" className="mt-3 inline-flex min-h-11 items-center text-sm text-forest underline">البحث عن دواء</Link>
              </div>
            )}

            {result.lab_tests.length > 0 && (
              <section className="rounded-2xl border border-sage/50 bg-card p-5" aria-labelledby="rx-labs-heading">
                <h2 id="rx-labs-heading" className="flex items-center gap-2 text-lg font-bold text-pine">
                  <FlaskConical className="h-5 w-5 text-forest" aria-hidden="true" />
                  التحاليل والفحوصات المطلوبة
                </h2>
                <ul className="mt-3 list-inside list-disc space-y-2 text-sm leading-7 text-forest/85">
                  {result.lab_tests.map((test, index) => (
                    <li key={`${test}-${index}`} className="whitespace-pre-line break-words"><TranslatedMedicalText text={test} /></li>
                  ))}
                </ul>
              </section>
            )}

            {result.warnings.length > 0 && (
              <section className="rounded-2xl border border-sage/50 bg-card p-5" aria-labelledby="rx-warnings-heading">
                <h2 id="rx-warnings-heading" className="flex items-center gap-2 text-lg font-bold text-pine">
                  <ShieldAlert className="h-5 w-5 text-forest" aria-hidden="true" />
                  تنبيهات قراءة الروشتة
                </h2>
                <ul className="mt-3 list-inside list-disc space-y-2 text-sm leading-7 text-forest/85">
                  {result.warnings.map((warning, index) => (
                    <li key={`${warning}-${index}`} className="whitespace-pre-line break-words"><TranslatedMedicalText text={warning} /></li>
                  ))}
                </ul>
              </section>
            )}
          </motion.div>
        )}
      </main>
    </div>
  );
}
