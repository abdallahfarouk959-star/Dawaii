import { ShieldAlert, ChevronLeft } from "lucide-react";
import { motion, useReducedMotion } from "framer-motion";
import type { DrugSummary, SafetyFlagOut } from "../types/api.ts";
import { displayForm, displayPrice, RELEASE_AR } from "../utils/drugDisplay.ts";
import { DrugImageSlot } from "./DrugImageSlot.tsx";
import { TranslatedMedicalText } from "./TranslatedMedicalText.tsx";

interface DrugCardProps {
  product: DrugSummary & { barcode?: string | null };
  safetyFlags?: SafetyFlagOut[];
  onClick?: () => void;
}

export function DrugCard({ product, safetyFlags = [], onClick }: DrugCardProps) {
  const reducedMotion = useReducedMotion();
  const nameAr = product.name_ar?.trim();

  return (
    <motion.article
      initial={reducedMotion ? false : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.3 }}
      className="group min-w-0 rounded-2xl border border-sage/50 bg-card"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 p-5">
        <div className="flex min-w-0 basis-full items-start gap-3.5 sm:flex-1 sm:basis-0">
          <DrugImageSlot
            imageUrl={product.image_url}
            alt={nameAr || product.name_en}
            priceEgp={product.price_egp}
            barcode={product.barcode}
            size="compact"
          />
          <div className="min-w-0 flex-1">
            <h3 className="break-words text-base font-bold text-pine [overflow-wrap:anywhere]" dir="auto">
              {nameAr || product.name_en}
            </h3>
            {nameAr && (
              <p className="mt-1 break-words font-english text-sm text-forest/85 [overflow-wrap:anywhere]" dir="ltr">
                {product.name_en}
              </p>
            )}
            <p className="mt-2 break-words text-xs text-forest/80 [overflow-wrap:anywhere]">
              {product.manufacturer ?? "الشركة المصنعة غير محددة"}
            </p>
            {product.barcode?.trim() && (
              <p className="mt-2 inline-flex flex-wrap items-center gap-1.5 rounded-full border border-sage/50 bg-base px-2.5 py-1 text-xs text-forest/90">
                <span>الباركود</span>
                <bdi className="font-english" dir="ltr">{product.barcode}</bdi>
              </p>
            )}
          </div>
        </div>
        <div className="shrink-0 text-end">
          <p className="text-[0.65rem] text-forest/80">سعر العبوة</p>
          <p className="mt-1 font-english text-base font-bold text-pine" dir="auto">
            {displayPrice(product.price_egp)}
          </p>
          {product.price_stale && (
            <p className="mt-1 text-xs text-forest/80">قد يكون السعر قديماً، تأكد من الصيدلية.</p>
          )}
        </div>
      </div>

      <div className="min-w-0 border-t border-sage/50 px-5 py-3">
        <p className="mb-2 text-xs font-bold text-forest/85">المادة الفعالة</p>
        <div className="min-w-0 flex flex-wrap gap-1.5">
          {product.active_ingredients.map((ingredient, index) => (
            <span
              key={`${ingredient}-${index}`}
              className="max-w-full rounded-xl border border-sage/50 px-2.5 py-1 font-english text-xs leading-snug whitespace-normal break-words [overflow-wrap:anywhere] text-left text-forest/90"
              dir="ltr"
            >
              {ingredient}
            </span>
          ))}
          {product.active_ingredients.length === 0 && (
            <span className="text-xs text-forest/80">المادة الفعالة غير محددة</span>
          )}
        </div>
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-forest/80">
          <span>{product.strength_display ?? "التركيز غير محدد"}</span>
          <span>·</span>
          <span>{displayForm(product.dosage_form)}</span>
          <span>·</span>
          <span>{RELEASE_AR[product.release_type]}</span>
        </div>
      </div>

      {safetyFlags.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 border-t border-sage/50 px-5 py-3">
          {safetyFlags.map((flag, index) => (
            <span
              key={`${flag.type}-${index}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-forest bg-sage/35 px-2.5 py-1 text-xs font-bold text-pine"
            >
              <ShieldAlert className="h-3 w-3" aria-hidden="true" />
              <TranslatedMedicalText
                text={flag.message_ar || flag.message_en}
                preserveTerms={[product.name_en, ...product.active_ingredients]}
              />
            </span>
          ))}
        </div>
      )}

      {onClick && (
        <div className="border-t border-sage/50 p-4">
          <button
            type="button"
            onClick={onClick}
            className="group/details flex min-h-12 w-full items-center justify-between gap-3 rounded-lg border border-pine bg-pine px-4 py-3 text-start text-sm font-semibold leading-6 text-[color:theme(colors.base)] transition-colors duration-200 md:border-forest/60 md:bg-forest/15 md:text-pine md:hover:border-pine md:hover:bg-pine md:hover:text-[color:theme(colors.base)] focus-visible:border-pine focus-visible:bg-pine focus-visible:text-[color:theme(colors.base)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pine"
          >
            <span>عرض التفاصيل والبدائل</span>
            <ChevronLeft
              className="h-4 w-4 shrink-0 transition-transform duration-200 motion-safe:-translate-x-1 md:motion-safe:translate-x-0 md:motion-safe:group-hover/details:-translate-x-1 md:motion-safe:group-focus-visible/details:-translate-x-1"
              aria-hidden="true"
            />
          </button>
        </div>
      )}
    </motion.article>
  );
}
