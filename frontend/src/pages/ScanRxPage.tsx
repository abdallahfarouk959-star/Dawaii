import { useCallback, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { ShieldAlert, WifiOff, CheckCircle2, Search } from "lucide-react";
import { Navbar } from "../components/Navbar.tsx";
import { RxUploader } from "../components/RxUploader.tsx";
import { DrugCard } from "../components/DrugCard.tsx";
import { EvidenceCard } from "../components/EvidenceCard.tsx";
import { scanPrescription, isDemoMode, ApiTransportError } from "../services/dawaiApi.ts";
import type { Evidence, ExtractedLine } from "../types/api.ts";

interface ScanRxPageProps {
  pharmacistMode: boolean;
  onPharmacistModeChange: (enabled: boolean) => void;
}

export default function ScanRxPage({
  pharmacistMode,
  onPharmacistModeChange,
}: ScanRxPageProps) {
  const navigate = useNavigate();
  const reducedMotion = useReducedMotion();

  const [lines, setLines] = useState<ExtractedLine[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [pendingFile, setPendingFile] = useState<File | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const doUpload = useCallback(async (file: File) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setError(null);
    setLines([]);
    setEvidence([]);

    try {
      const res = await scanPrescription(file, controller.signal);
      setLines(res.data.lines);
      setEvidence(res.evidence);
      setDemoMode(isDemoMode());
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setError(
        err instanceof ApiTransportError
          ? err.message
          : "حدث خطأ أثناء تحليل الروشتة.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const handleFileSelected = (file: File) => {
    setPendingFile(file);
    doUpload(file);
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    setLoading(false);
  };

  const handleReset = () => {
    abortRef.current?.abort();
    setLoading(false);
    setLines([]);
    setEvidence([]);
    setError(null);
    setPendingFile(null);
  };

  const handleNavigate = (productId: string) => {
    navigate(`/drugs/${productId}`);
  };

  return (
    <div className="min-h-screen bg-base text-pine" dir="rtl">
      <Navbar
        pharmacistMode={pharmacistMode}
        onPharmacistModeChange={onPharmacistModeChange}
      />

      <main className="mx-auto max-w-4xl px-6 py-8 sm:py-12">
        {/* Section header */}
        <p className="font-english text-xs tracking-[0.16em] text-forest/80" dir="ltr">
          PRESCRIPTION SCAN
        </p>
        <h1 className="mt-3 text-2xl font-bold text-pine sm:text-3xl">
          اقرأ روشتتك
        </h1>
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

        {/* Demo indicator */}
        {demoMode && (
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-sage/50 bg-base px-3 py-2 text-xs text-forest/80">
            <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />
            <span>وضع تجريبي – البيانات من الكتالوج المحلي</span>
          </div>
        )}

        {/* Uploader */}
        <div className="mt-6">
          <RxUploader
            onFileSelected={handleFileSelected}
            onCancel={handleCancel}
            onReset={handleReset}
            uploading={loading}
            disabled={loading}
          />
        </div>

        {/* Loading state */}
        {loading && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-6">
            <div className="flex items-center gap-3 text-forest/80">
              <motion.div
                animate={reducedMotion ? {} : { rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                className="h-5 w-5 rounded-full border-2 border-sage/50 border-t-forest"
              />
              <p className="text-sm">جارٍ تحليل الروشتة…</p>
            </div>
          </div>
        )}

        {/* Error */}
        {error !== null && (
          <div className="mt-6 rounded-2xl border border-sage/50 bg-card p-6">
            <p className="text-sm text-forest/85">{error}</p>
            {pendingFile && (
              <button
                type="button"
                onClick={() => doUpload(pendingFile)}
                className="mt-3 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
              >
                إعادة المحاولة
              </button>
            )}
          </div>
        )}

        {/* Extracted lines */}
        {lines.length > 0 && (
          <motion.div
            initial={reducedMotion ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reducedMotion ? 0 : 0.35 }}
            className="mt-8 space-y-6"
          >
            <h2 className="text-lg font-bold text-pine">الأدوية المستخرجة</h2>

            {lines.map((line, idx) => (
              <div
                key={`${line.raw_text}-${idx}`}
                className="rounded-2xl border border-sage/50 bg-card p-5"
              >
                {/* Extracted text */}
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="text-xs text-forest/75">النص المستخرج</p>
                    <p className="mt-1 font-english text-sm text-pine" dir="ltr">
                      {line.raw_text}
                    </p>
                  </div>
                  <span
                    className="shrink-0 rounded-full border border-sage/50 px-2.5 py-1 font-english text-[0.65rem] text-forest/85"
                    dir="ltr"
                  >
                    {(line.confidence * 100).toFixed(0)}%
                  </span>
                </div>

                {/* Ambiguity warning */}
                {line.ambiguous && (
                  <div
                    className="mt-3 flex items-start gap-2 rounded-xl border border-sage/50 bg-base p-3"
                    role="alert"
                  >
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forest/90" aria-hidden="true" />
                    <p className="text-xs text-forest/85">
                      النص غير واضح – تأكد من صحة الاسم قبل المتابعة.
                    </p>
                  </div>
                )}

                {/* Low confidence warning */}
                {line.confidence < 0.7 && !line.ambiguous && (
                  <div
                    className="mt-3 flex items-start gap-2 rounded-xl border border-sage/50 bg-base p-3"
                    role="alert"
                  >
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-forest/80" aria-hidden="true" />
                    <p className="text-xs text-forest/80">
                      مستوى الثقة منخفض – يُنصح بالتحقق يدويًا.
                    </p>
                  </div>
                )}

                {/* Matched product + candidates */}
                {line.candidates.length > 0 && (
                  <div className="mt-4 space-y-3">
                    <p className="text-xs text-forest/75">الأدوية المقترحة</p>
                    {line.candidates.slice(0, 5).map((hit) => (
                      <DrugCard
                        key={hit.product.product_id}
                        product={hit.product}
                        score={hit.score}
                        matchMethod={hit.match_method}
                        pharmacistMode={pharmacistMode}
                      />
                    ))}

                    {/* Explicit confirmation before navigation */}
                    {line.matched_product_id !== null && (
                      <button
                        type="button"
                        onClick={() => handleNavigate(line.matched_product_id!)}
                        className="flex items-center gap-2 rounded-lg bg-pine px-4 py-2.5 text-sm font-bold text-base transition-opacity hover:opacity-90"
                      >
                        <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                        تأكيد وعرض التفاصيل
                        {line.matched_name_ar !== null && (
                          <span className="text-xs font-normal">
                            – {line.matched_name_ar}
                          </span>
                        )}
                      </button>
                    )}
                  </div>
                )}

                {line.candidates.length === 0 && (
                  <p className="mt-3 text-xs text-forest/75">
                    لم يتم العثور على تطابق لهذا السطر.
                  </p>
                )}
              </div>
            ))}
          </motion.div>
        )}

        {/* Evidence */}
        {evidence.length > 0 && lines.length > 0 && (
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
