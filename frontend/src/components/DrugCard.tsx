import { ShieldAlert, ShieldCheck, ChevronLeft } from "lucide-react";
import { motion, useReducedMotion } from "framer-motion";
import type { DrugProduct, MatchMethod } from "../types/api.ts";
import { DrugImageSlot } from "./DrugImageSlot.tsx";

// ─── Arabic display helpers ──────────────────────────────────

const FORM_AR: Record<string, string> = {
  tablet: "قرص",
  capsule: "كبسولة",
  syrup: "شراب",
  injection: "حقن",
  cream: "كريم",
  drops: "قطرة",
  suppository: "تحاميل",
  inhaler: "بخاخ",
  patch: "لاصقة",
  other: "أخرى",
};

const ROUTE_AR: Record<string, string> = {
  oral: "فموي",
  iv: "وريدي",
  im: "عضلي",
  sc: "تحت الجلد",
  topical: "موضعي",
  inhalation: "استنشاق",
  rectal: "شرجي",
  ophthalmic: "عيني",
  otic: "أذني",
  nasal: "أنفي",
  other: "أخرى",
};

const RELEASE_AR: Record<string, string> = {
  immediate: "فوري الإطلاق",
  extended: "ممتد المفعول",
  delayed: "مؤجل الإطلاق",
  other: "أخرى",
};

const METHOD_AR: Record<MatchMethod, string> = {
  exact_ingredient: "تطابق المادة الفعالة",
  fuzzy_name: "تطابق اسم قريب",
  barcode: "باركود",
  phonetic: "تطابق صوتي",
  partial_ingredient: "تطابق جزئي",
  classification: "تصنيف علاجي",
};

// ─── Component ──────────────────────────────────────────────

interface DrugCardProps {
  product: DrugProduct;
  score?: number;
  matchMethod?: MatchMethod;
  pharmacistMode?: boolean;
  onClick?: () => void;
}

export function DrugCard({
  product,
  score,
  matchMethod,
  pharmacistMode = false,
  onClick,
}: DrugCardProps) {
  const reducedMotion = useReducedMotion();

  return (
    <motion.article
      initial={reducedMotion ? false : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.3 }}
      className="group rounded-2xl border border-sage/50 bg-card"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-4 p-5">
        <div className="flex min-w-0 flex-1 items-start gap-3.5">
          <DrugImageSlot
            imageUrl={product.image_url}
            alt={product.name_ar}
            size="compact"
          />
          <div className="min-w-0 flex-1">
            <h3 className="text-base font-bold text-pine">{product.name_ar}</h3>
            {product.name_en !== null && (
              <p className="mt-1 font-english text-sm text-forest/85" dir="ltr">
                {product.name_en}
              </p>
            )}
            <p className="mt-2 text-xs text-forest/80">
              {product.manufacturer !== null ? product.manufacturer : "الشركة المصنعة غير محددة"}
            </p>
          </div>
        </div>

        {product.price_egp !== null && (
          <div className="shrink-0 text-end" dir="ltr">
            <p className="text-[0.65rem] text-forest/80">السعر الرسمي</p>
            <p className="mt-1 font-english text-xl font-bold text-pine">
              {product.price_egp}{" "}
              <span className="text-xs font-medium text-forest/85">EGP</span>
            </p>
          </div>
        )}
      </div>

      {/* Clinical details */}
      <div className="border-t border-sage/50 px-5 py-3">
        {/* Ingredients */}
        <div className="flex flex-wrap gap-2">
          {product.ingredients.map((ing) => (
            <span
              key={`${ing.inn}-${ing.strength}`}
              className="rounded-full border border-sage/50 px-2.5 py-1 font-english text-[0.65rem] text-forest/90"
              dir="ltr"
            >
              {ing.inn} {ing.strength} {ing.unit}
            </span>
          ))}
        </div>

        {/* Form / Route / Release / Pack */}
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-forest/80">
          <span>
            {product.dosage_form !== null
              ? FORM_AR[product.dosage_form] ?? product.dosage_form
              : "الشكل غير محدد"}
          </span>
          <span>·</span>
          <span>
            {product.route !== null
              ? ROUTE_AR[product.route] ?? product.route
              : "طريقة الاستخدام غير محددة"}
          </span>
          <span>·</span>
          <span>
            {product.release !== null
              ? RELEASE_AR[product.release] ?? product.release
              : "نوع الإطلاق غير محدد"}
          </span>
          {product.pack_text !== null && (
            <>
              <span>·</span>
              <span>{product.pack_text}</span>
            </>
          )}
        </div>
      </div>

      {/* Safety badges */}
      <div className="flex flex-wrap items-center gap-2 border-t border-sage/50 px-5 py-3">
        {/* NTI */}
        {product.nti_status === "yes" && (
          <span
            className="inline-flex items-center gap-1.5 rounded-full bg-pine px-2.5 py-1 text-[0.65rem] font-bold text-base"
            role="alert"
          >
            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
            NTI – حساس
          </span>
        )}
        {product.nti_status === "unknown" && (
          <span
            className="inline-flex items-center gap-1.5 rounded-full border border-forest bg-sage/35 px-2.5 py-1 text-[0.65rem] font-bold text-pine"
            role="alert"
          >
            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
            NTI – غير مؤكد
          </span>
        )}

        {/* Do Not Crush */}
        {product.do_not_crush_status === "yes" && (
          <span className="rounded-full border border-forest bg-sage/35 px-2.5 py-1 text-[0.65rem] font-bold text-pine">
            لا يُسحق
          </span>
        )}
        {product.do_not_crush_status === "unknown" && (
          <span className="rounded-full border border-forest bg-sage/35 px-2.5 py-1 text-[0.65rem] font-bold text-pine">
            السحق – غير مؤكد
          </span>
        )}

        {/* Review required */}
        {product.review_required && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-forest bg-sage/35 px-2.5 py-1 text-[0.65rem] font-bold text-pine">
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
            يتطلب مراجعة
          </span>
        )}

        {/* Safe indicators */}
        {product.nti_status === "no" &&
          product.do_not_crush_status === "no" &&
          !product.review_required && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sage/60 bg-base px-2.5 py-1 text-[0.65rem] font-bold text-forest">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              لا توجد تحذيرات
            </span>
          )}
      </div>

      {/* Pharmacist-mode match details */}
      {pharmacistMode && score !== undefined && matchMethod !== undefined && (
        <div className="border-t border-sage/50 px-5 py-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="text-forest/80">تفاصيل المطابقة:</span>
            <span className="rounded-full bg-pine px-2.5 py-1 font-english text-[0.65rem] font-bold text-base" dir="ltr">
              Score {(score * 100).toFixed(0)}%
            </span>
            <span className="rounded-full border border-sage/50 px-2.5 py-1 text-[0.65rem] text-forest/90">
              {METHOD_AR[matchMethod]}
            </span>
          </div>
        </div>
      )}

      {/* Action */}
      {onClick && (
        <button
          type="button"
          onClick={onClick}
          className="flex w-full items-center justify-between border-t border-sage/50 px-5 py-3 text-sm text-forest/90 transition-colors hover:bg-base hover:text-forest"
        >
          <span>عرض التفاصيل والبدائل</span>
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </motion.article>
  );
}
