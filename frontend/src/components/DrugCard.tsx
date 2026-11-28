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
      className="group rounded-2xl border border-slate/50 bg-card"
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
            <h3 className="text-base font-bold text-teal">{product.name_ar}</h3>
            {product.name_en !== null && (
              <p className="mt-1 font-english text-sm text-teal/75" dir="ltr">
                {product.name_en}
              </p>
            )}
            <p className="mt-2 text-xs text-teal/60">
              {product.manufacturer !== null ? product.manufacturer : "الشركة المصنعة غير محددة"}
            </p>
          </div>
        </div>

        {product.price_egp !== null && (
          <div className="shrink-0 text-end" dir="ltr">
            <p className="text-[0.65rem] text-teal/60">السعر الرسمي</p>
            <p className="mt-1 font-english text-xl font-bold text-teal">
              {product.price_egp}{" "}
              <span className="text-xs font-medium text-teal/70">EGP</span>
            </p>
          </div>
        )}
      </div>

      {/* Clinical details */}
      <div className="border-t border-slate/40 px-5 py-3">
        {/* Ingredients */}
        <div className="flex flex-wrap gap-2">
          {product.ingredients.map((ing) => (
            <span
              key={`${ing.inn}-${ing.strength}`}
              className="rounded-full border border-slate/60 px-2.5 py-1 font-english text-[0.65rem] text-teal/80"
              dir="ltr"
            >
              {ing.inn} {ing.strength} {ing.unit}
            </span>
          ))}
        </div>

        {/* Form / Route / Release / Pack */}
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-teal/60">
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
      <div className="flex flex-wrap items-center gap-2 border-t border-slate/40 px-5 py-3">
        {/* NTI */}
        {product.nti_status === "yes" && (
          <span
            className="inline-flex items-center gap-1.5 rounded-full bg-teal px-2.5 py-1 text-[0.65rem] font-bold text-base"
            role="alert"
          >
            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
            NTI – حساس
          </span>
        )}
        {product.nti_status === "unknown" && (
          <span
            className="inline-flex items-center gap-1.5 rounded-full border border-teal/70 px-2.5 py-1 text-[0.65rem] font-bold text-teal"
            role="alert"
          >
            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
            NTI – غير مؤكد
          </span>
        )}

        {/* Do Not Crush */}
        {product.do_not_crush_status === "yes" && (
          <span className="rounded-full border border-teal/70 px-2.5 py-1 text-[0.65rem] font-bold text-teal">
            لا يُسحق
          </span>
        )}
        {product.do_not_crush_status === "unknown" && (
          <span className="rounded-full border border-slate/60 px-2.5 py-1 text-[0.65rem] text-teal/70">
            السحق – غير مؤكد
          </span>
        )}

        {/* Review required */}
        {product.review_required && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-teal/70 px-2.5 py-1 text-[0.65rem] text-teal">
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
            يتطلب مراجعة
          </span>
        )}

        {/* Safe indicators */}
        {product.nti_status === "no" &&
          product.do_not_crush_status === "no" &&
          !product.review_required && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-slate/50 px-2.5 py-1 text-[0.65rem] text-teal/70">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              لا توجد تحذيرات
            </span>
          )}
      </div>

      {/* Pharmacist-mode match details */}
      {pharmacistMode && score !== undefined && matchMethod !== undefined && (
        <div className="border-t border-slate/40 px-5 py-3">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="text-teal/60">تفاصيل المطابقة:</span>
            <span className="rounded-full bg-teal px-2.5 py-1 font-english text-[0.65rem] font-bold text-base" dir="ltr">
              Score {(score * 100).toFixed(0)}%
            </span>
            <span className="rounded-full border border-slate/60 px-2.5 py-1 text-[0.65rem] text-teal/80">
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
          className="flex w-full items-center justify-between border-t border-slate/40 px-5 py-3 text-sm text-teal/80 transition-colors hover:bg-base hover:text-teal"
        >
          <span>عرض التفاصيل والبدائل</span>
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </motion.article>
  );
}
