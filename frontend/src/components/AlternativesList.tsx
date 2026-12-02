import { ShieldAlert, RefreshCw } from "lucide-react";
import type { AlternativeItem, AlternativesResponse } from "../types/api.ts";
import { displayPrice } from "../utils/drugDisplay.ts";
import { DrugCard } from "./DrugCard.tsx";
import { EvidenceCard } from "./EvidenceCard.tsx";

const REASON_AR: Record<string, string> = {
  STRENGTH_UNPARSED: "التركيز غير محدد بدقة.",
  FORM_UNKNOWN: "الشكل الصيدلي غير محدد.",
  ROUTE_UNKNOWN: "طريقة الاستخدام غير محددة.",
  INGREDIENT_UNKNOWN: "المادة الفعالة غير محددة.",
  RELEASE_UNKNOWN: "نوع الإطلاق غير محدد.",
  RELEASE_UNCERTAIN: "نوع الإطلاق يحتاج إلى مراجعة.",
  COMBINATION_STRENGTH_UNPARSED: "تركيز المواد الفعالة المركبة غير محدد بدقة.",
  SOURCES_DISAGREE_ON_INGREDIENTS: "مصادر البيانات تختلف حول المواد الفعالة.",
  SOURCES_DISAGREE_ON_STRENGTH: "مصادر البيانات تختلف حول التركيز.",
  POSSIBLE_DUPLICATE_ROW: "سجل الدواء يحتاج إلى مراجعة.",
  PRODUCT_UNAVAILABLE: "المنتج غير متاح.",
  NOT_A_MEDICINE: "هذا المنتج غير مصنف كدواء.",
  NOT_GRADEABLE: "لا تتوفر بيانات كافية لتصنيف البدائل.",
};

interface AlternativesListProps {
  data: AlternativesResponse | null;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onCandidateClick?: (drugId: number) => void;
}

export function AlternativesList({
  data,
  loading = false,
  error = null,
  onRetry,
  onCandidateClick,
}: AlternativesListProps) {
  if (loading) {
    return (
      <div className="flex items-center gap-3 rounded-2xl border border-sage/50 bg-card p-6 text-forest/80" role="status">
        <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
        <p className="text-sm">جارٍ تحميل البدائل…</p>
      </div>
    );
  }
  if (error !== null) {
    return (
      <div className="rounded-2xl border border-sage/50 bg-card p-6" role="alert">
        <p className="text-sm text-forest/85">{error}</p>
        {onRetry && (
          <button type="button" onClick={onRetry} className="mt-3 rounded-lg border border-sage/50 px-4 py-2 text-xs text-forest/90">
            إعادة المحاولة
          </button>
        )}
      </div>
    );
  }
  if (data === null) return null;

  const sections: { key: string; title: string; description: string; items: AlternativeItem[] }[] = [
    {
      key: "equivalents",
      title: "بدائل مطابقة (A)",
      description: "نفس المادة الفعالة والتركيز والشكل ونوع الإطلاق وطريقة الاستخدام.",
      items: data.equivalents,
    },
    {
      key: "related",
      title: "خيارات مرتبطة (B / C)",
      description: "قد يختلف التركيز أو الشكل الصيدلي أو نوع الإطلاق. راجع الصيدلي أو الطبيب.",
      items: data.related_options,
    },
    {
      key: "therapeutic",
      title: "بدائل علاجية (D)",
      description: "مواد فعالة مختلفة في نفس الفئة العلاجية. اختيارها يحتاج إلى قرار الطبيب.",
      items: data.therapeutic_alternatives,
    },
  ];

  return (
    <div className="space-y-6">
      {data.safety_flags.some((flag) => flag.type === "NTI") && (
        <div className="flex items-start gap-3 rounded-xl border border-forest bg-card p-4 text-pine" role="alert">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <p className="text-sm font-bold leading-7">
            هذا الدواء حساس (NTI): لا تغير الاسم التجاري دون استشارة الصيدلي أو الطبيب.
          </p>
        </div>
      )}

      {(data.equivalents_note !== null || sections.every((section) => section.items.length === 0)) && (
        <div className="rounded-2xl border border-sage/50 bg-card p-5 text-sm text-forest/85">
          <p>{data.equivalents_note === "INSUFFICIENT_DATA"
            ? "لا تتوفر بيانات كافية لتحديد بدائل مطابقة."
            : "لم يتم العثور على بدائل مطابقة."}</p>
          {data.insufficient_reason !== null && (
            <p className="mt-2">{REASON_AR[data.insufficient_reason] ?? "بيانات الدواء تحتاج إلى مراجعة الصيدلي."}</p>
          )}
        </div>
      )}

      {sections.filter((section) => section.items.length > 0).map((section) => (
        <section key={section.key} aria-label={section.title}>
          <h3 className="text-lg font-bold text-pine">{section.title} · {section.items.length}</h3>
          <p className="mt-1 text-xs leading-6 text-forest/85">{section.description}</p>
          <div className="mt-4 space-y-4">
            {section.items.map((alternative) => (
              <div key={alternative.id} className="space-y-2">
                <DrugCard
                  product={alternative}
                  safetyFlags={alternative.safety_flags}
                  onClick={onCandidateClick ? () => onCandidateClick(alternative.id) : undefined}
                />
                <PackagePriceComparison original={data.drug} alternative={alternative} />
                <EvidenceCard evidence={alternative.evidence} />
              </div>
            ))}
          </div>
        </section>
      ))}

      <p className="text-xs leading-7 text-forest/85">{data.disclaimer.message_ar}</p>
    </div>
  );
}
function PackagePriceComparison({
  original,
  alternative,
}: {
  original: AlternativesResponse["drug"];
  alternative: AlternativeItem;
}) {
  const originalPrice = original.price_egp;
  const alternativePrice = alternative.price_egp;
  const hasPackagePrices = originalPrice !== null && alternativePrice !== null;
  const hasCurrentPrices = originalPrice !== null && alternativePrice !== null && !original.price_stale && !alternative.price_stale;
  const difference = originalPrice !== null && alternativePrice !== null && !original.price_stale && !alternative.price_stale
    ? originalPrice - alternativePrice
    : null;
  const differencePercent = difference !== null && originalPrice !== null && originalPrice > 0
    ? Math.abs(difference / originalPrice) * 100
    : null;

  return (
    <div className="px-2 text-xs leading-6 text-forest/85">
      <p>سعر العبوة: <bdi>{displayPrice(alternativePrice)}</bdi></p>
      {!hasPackagePrices ? (
        <p>لا تتوفر أسعار العبوة اللازمة للمقارنة.</p>
      ) : !hasCurrentPrices ? (
        <p>قد تكون أسعار العبوة قديمة؛ لا تتوفر مقارنة سعرية موثوقة.</p>
      ) : difference === 0 ? (
        <p>السعر الفعلي للدواء يساوي سعر العبوة الأصلية.</p>
      ) : (
        <p>
          {difference! > 0 ? "أوفر في سعر العبوة بـ " : "أعلى من سعر العبوة بـ "}
          <bdi>{displayPrice(Math.abs(difference!))}</bdi>
          {differencePercent !== null && " (" + differencePercent.toFixed(1) + "%)"}
        </p>
      )}
    </div>
  );
}
