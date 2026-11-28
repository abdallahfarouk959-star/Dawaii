import { ShieldAlert, ShieldCheck, RefreshCw } from "lucide-react";
import { motion, useReducedMotion } from "framer-motion";
import type { AlternativesData, NtiStatus } from "../types/api.ts";
import { DrugCard } from "./DrugCard.tsx";

// ─── Arabic helpers ─────────────────────────────────────────

const REASON_AR: Record<string, string> = {
  nti_block: "دواء NTI حساس – لا يُبدّل",
  crush_mismatch: "اختلاف في قابلية السحق",
  release_mismatch: "اختلاف في نوع الإطلاق",
  form_mismatch: "اختلاف في الشكل الصيدلي",
  strength_mismatch: "اختلاف في التركيز",
  no_data: "لا تتوفر بيانات كافية",
  single_source: "مصدر وحيد في السوق",
};

// ─── Component ──────────────────────────────────────────────

interface AlternativesListProps {
  data: AlternativesData | null;
  referenceNtiStatus: NtiStatus;
  pharmacistMode?: boolean;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onCandidateClick?: (productId: string) => void;
}

export function AlternativesList({
  data,
  referenceNtiStatus,
  pharmacistMode = false,
  loading = false,
  error = null,
  onRetry,
  onCandidateClick,
}: AlternativesListProps) {
  const reducedMotion = useReducedMotion();

  // ── Loading ────────────────────────────────────────────
  if (loading) {
    return (
      <div className="rounded-2xl border border-sage/50 bg-card p-6">
        <div className="flex items-center gap-3 text-forest/80">
          <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
          <p className="text-sm">جارٍ تحميل البدائل…</p>
        </div>
      </div>
    );
  }

  // ── Error ──────────────────────────────────────────────
  if (error !== null) {
    return (
      <div className="rounded-2xl border border-sage/50 bg-card p-6">
        <p className="text-sm text-forest/85">{error}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90 transition-colors hover:border-forest hover:text-forest"
          >
            إعادة المحاولة
          </button>
        )}
      </div>
    );
  }

  // ── No data yet ────────────────────────────────────────
  if (data === null) return null;

  // ── Safety: NTI block – never show candidate switches ──
  const ntiBlocked = referenceNtiStatus === "yes" || referenceNtiStatus === "unknown";

  return (
    <motion.div
      initial={reducedMotion ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.35 }}
    >
      {/* Assessment header */}
      <div className="rounded-2xl border border-sage/50 bg-card p-5">
        {/* Assessment badge */}
        <div className="flex flex-wrap items-center gap-3">
          {data.assessment === "candidates_available" && !ntiBlocked && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-forest px-3 py-1 text-xs font-bold text-base">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              بدائل متاحة
            </span>
          )}
          {data.assessment === "review_required" && !ntiBlocked && (
            <span
              className="inline-flex items-center gap-1.5 rounded-full border border-forest bg-sage/35 px-3 py-1 text-xs font-bold text-pine"
              role="alert"
            >
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
              يتطلب مراجعة الصيدلي
            </span>
          )}
          {(data.assessment === "no_candidates" || ntiBlocked) && (
            <span
              className="inline-flex items-center gap-1.5 rounded-full border border-forest bg-sage/35 px-3 py-1 text-xs font-bold text-pine"
              role="alert"
            >
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
              لا توجد بدائل
            </span>
          )}
        </div>

        {/* Reason codes */}
        {data.reason_codes.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {data.reason_codes.map((code) => (
              <span
                key={code}
                className="rounded-full border border-sage/50 px-2.5 py-1 text-[0.65rem] text-forest/85"
              >
                {REASON_AR[code] ?? code}
              </span>
            ))}
          </div>
        )}

        {/* NTI warning */}
        {ntiBlocked && (
          <div
            className="mt-4 rounded-xl border border-forest bg-card p-4 text-pine"
            role="alert"
          >
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <p className="text-sm font-bold leading-7">
                هذا الدواء حساس (NTI): لا تغير الاسم التجاري دون استشارة الصيدلي أو الطبيب.
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Candidate list – only when not NTI-blocked and candidates exist */}
      {!ntiBlocked && data.candidates.length > 0 && (
        <div className="mt-4 space-y-3">
          {data.candidates.map((alt) => (
            <DrugCard
              key={alt.product.product_id}
              product={alt.product}
              score={alt.score}
              matchMethod={alt.match_method}
              pharmacistMode={pharmacistMode}
              onClick={
                onCandidateClick
                  ? () => onCandidateClick(alt.product.product_id)
                  : undefined
              }
            />
          ))}
        </div>
      )}

      {/* Empty candidates (non-NTI) */}
      {!ntiBlocked && data.candidates.length === 0 && data.assessment !== "no_candidates" && (
        <p className="mt-4 text-sm text-forest/80">لم يتم العثور على بدائل مطابقة.</p>
      )}
    </motion.div>
  );
}
