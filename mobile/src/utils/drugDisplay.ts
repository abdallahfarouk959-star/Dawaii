import type { MealRelation, ReleaseType, SafetyFlagType } from "../api/types";

export const FORM_AR: Record<string, string> = {
  TABLET: "أقراص",
  CAPSULE: "كبسولات",
  SYRUP: "شراب",
  SUSPENSION: "معلق فموي",
  INJECTION: "حقن",
  CREAM: "كريم",
  GEL: "جل",
  OINTMENT: "مرهم",
  LOTION: "لوشن",
  DROPS: "نقط",
  SPRAY: "بخاخ",
  INHALER: "بخاخ استنشاق",
  SUPPOSITORY: "لبوس",
  SACHET: "أكياس",
  SOLUTION: "محلول",
  POWDER: "بودرة",
  PATCH: "لاصقة طبية",
  SHAMPOO: "شامبو",
  WASH: "غسول",
  SOAP: "صابون",
  OTHER: "شكل صيدلي آخر",
};

export const RELEASE_AR: Record<ReleaseType, string> = {
  IMMEDIATE: "فوري الإطلاق",
  EXTENDED: "ممتد المفعول (XR)",
  UNSPECIFIED: "إطلاق قياسي",
};

export const MEAL_AR: Record<MealRelation, string> = {
  BEFORE_MEAL: "قبل الأكل",
  AFTER_MEAL: "بعد الأكل",
  WITH_MEAL: "مع الأكل",
  ANY: "في أي وقت",
};

export const FLAG_TITLE_AR: Record<SafetyFlagType, string> = {
  NTI: "دواء ضيق النطاق العلاجي (NTI)",
  DO_NOT_CRUSH: "ممتد المفعول — لا يُسحق ولا يُكسر",
  CONTROLLED: "دواء خاضع للرقابة (جدول)",
  PREGNANCY_RISK: "تنبيه للحمل والرضاعة",
};

export const DISCLAIMER_AR =
  "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، وتأكد من السعر في الصيدلية.";

export function formatFormAr(form: string | null | undefined): string {
  if (!form) return "دواء";
  return FORM_AR[form.toUpperCase()] ?? form;
}

export function formatPriceEgp(price: number | null | undefined): string {
  if (price === null || price === undefined || Number.isNaN(price)) {
    return "السعر غير متاح";
  }
  return `${price.toFixed(2)} ج.م`;
}

export function formatDistanceAr(meters: number): string {
  if (meters < 1000) return `${Math.round(meters)} م`;
  return `${(meters / 1000).toFixed(1)} كم`;
}

export function formatTime12hAr(hhmm: string): string {
  const [hStr, mStr] = hhmm.split(":");
  const h = Number(hStr);
  const m = mStr ?? "00";
  if (Number.isNaN(h)) return hhmm;
  const period = h >= 12 ? "م" : "ص";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${String(h12).padStart(2, "0")}:${m} ${period}`;
}

export function friendlyInsufficientReasonAr(reason: string | null | undefined): string {
  if (!reason) {
    return "لسه بنراجع بيانات الدواء ده — اسأل الصيدلي عن البديل المطابق.";
  }
  switch (reason) {
    case "STRENGTH_UNPARSED":
    case "COMBINATION_STRENGTH_UNPARSED":
      return "لسه بنراجع تركيز الدواء ده بدقة — استشر الصيدلي عن البديل المطابق.";
    case "ROUTE_UNKNOWN":
      return "مسار إعطاء هذا الدواء يحتاج تأكيد من الصيدلي قبل اختيار مثيل.";
    case "RELEASE_UNCERTAIN":
      return "نوع إطلاق الدواء (عادي أو ممتد المفعول) يحتاج مراجعة الصيدلي لسلامتك.";
    case "PRODUCT_UNAVAILABLE":
      return "هذا الصنف مسجل كغير متوفر حالياً — راجع الطبيب أو الصيدلي لبديل متاح.";
    case "NOT_A_MEDICINE":
      return "هذا المنتج مكمل أو مستحضر تجميلي ولا ينطبق عليه نظام المثائل الدوائية.";
    default:
      return "لسه بنراجع بيانات الدواء ده — اسأل الصيدلي عن البديل المطابق.";
  }
}
