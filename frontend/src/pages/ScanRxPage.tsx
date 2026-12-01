import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { ChevronLeft, FlaskConical, Search, ShieldAlert } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { RxUploader } from "../components/RxUploader.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { ApiTransportError, extractPrescription } from "../services/dawaiApi.ts";
import type { RxExtractItem, RxExtractResponse, RxMatchStatus } from "../types/api.ts";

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
  const searchPath = `/search?q=${encodeURIComponent(item.extracted.name)}`;
  const hasMatches = item.status === "MATCHED" || item.status === "AMBIGUOUS";

  return (
    <article className="rounded-2xl border border-sage/50 bg-card p-5">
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
            {item.extracted.instructions ?? "لم تُذكر تعليمات"}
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

      {hasMatches && (
        <div className="mt-4 space-y-3">
          <h4 className="text-sm font-bold text-forest">
            {item.status === "MATCHED" ? "الأدوية المطابقة" : "الأدوية المحتملة"}
          </h4>
          {item.candidates.map((candidate) => (
            <div key={candidate.id} className="space-y-2">
              <DrugCard product={candidate} />
              <Link
                to={`/drugs/${candidate.id}`}
                aria-label={`عرض تفاصيل ${candidate.name_ar ?? candidate.name_en} والبدائل`}
                className="inline-flex items-center gap-2 rounded-lg bg-pine px-4 py-2.5 text-sm font-bold text-base transition-opacity hover:opacity-90"
              >
                عرض التفاصيل والبدائل
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          ))}
          <Link
            to={searchPath}
            className="inline-flex items-center gap-2 rounded-lg border border-sage/50 px-4 py-2.5 text-sm text-forest/90 transition-colors hover:border-forest hover:text-forest"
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
            className="mt-3 inline-flex items-center gap-2 rounded-lg border border-sage/50 px-4 py-2.5 text-sm text-forest/90 transition-colors hover:border-forest hover:text-forest"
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
          ? RX_ERROR_MESSAGES[err.code] ?? "تعذر تحليل الروشتة. تأكد من اتصالك بالإنترنت وحاول مرة أخرى."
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
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar />

      <main className="mx-auto max-w-4xl px-6 py-8 sm:py-12" aria-busy={loading}>
        <h1 className="mt-0 text-2xl font-bold text-pine sm:text-3xl">اقرأ روشتتك</h1>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm leading-7 text-forest/85">
            صوّر الروشتة وسنستخرج أسماء الأدوية تلقائيًا لمقارنتها وإيجاد البدائل.
          </p>
          <Link
            to="/search"
            className="inline-flex items-center gap-1.5 rounded-lg border border-sage/50 px-3 py-1.5 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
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
                className="mt-3 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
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
            className="mt-8 space-y-6"
          >
            {result.items.length > 0 ? (
              <section className="space-y-4" aria-labelledby="rx-items-heading">
                <h2 id="rx-items-heading" className="text-lg font-bold text-pine">الأدوية المستخرجة</h2>
                {result.items.map((item, index) => (
                  <RxItemCard key={`${item.raw_text}-${index}`} item={item} />
                ))}
              </section>
            ) : (
              <div className="rounded-2xl border border-sage/50 bg-card p-5">
                <p className="text-sm leading-7 text-forest/85">لم تُستخرج أسماء أدوية من هذه الصورة. يمكنك اختيار صورة أوضح أو البحث يدويًا.</p>
                <Link to="/search" className="mt-3 inline-block text-sm text-forest underline">البحث عن دواء</Link>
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
                    <li key={`${test}-${index}`} className="whitespace-pre-line break-words"><bdi dir="auto">{test}</bdi></li>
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
                    <li key={`${warning}-${index}`} className="whitespace-pre-line break-words"><bdi dir="auto">{warning}</bdi></li>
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
