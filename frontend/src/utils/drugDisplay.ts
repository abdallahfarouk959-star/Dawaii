import type { ReleaseType } from "../types/api.ts";

const FORM_AR: Record<string, string> = {
  TABLET: "قرص",
  CAPSULE: "كبسولة",
  SYRUP: "شراب",
  INJECTION: "حقن",
  CREAM: "كريم",
  DROPS: "قطرة",
  SUPPOSITORY: "تحاميل",
  INHALER: "بخاخ",
  PATCH: "لاصقة",
  OTHER: "أخرى",
};

export const RELEASE_AR: Record<ReleaseType, string> = {
  IMMEDIATE: "فوري الإطلاق",
  EXTENDED: "ممتد المفعول",
  UNSPECIFIED: "نوع الإطلاق غير محدد",
};

export function displayForm(form: string | null): string {
  return form === null ? "الشكل غير محدد" : FORM_AR[form.toUpperCase()] ?? form;
}

export function displayPrice(price: number | null): string {
  return price === null ? "السعر غير متاح" : `${price.toFixed(2)} EGP`;
}
