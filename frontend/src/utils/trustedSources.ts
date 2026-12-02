const TRUSTED_SOURCES = {
  catalog: "هيئة الدواء المصرية (Egyptian Drug Authority - EDA)",
  monographs: "منظمة الصحة العالمية (World Health Organization - WHO)",
  interactions: "إدارة الغذاء والدواء الأمريكية (U.S. Food and Drug Administration - FDA)",
  pregnancy: "وزارة الصحة والسكان المصرية (Egyptian Ministry of Health and Population - MoHP)",
  administration: "معهد ممارسات الأدوية الآمنة (Institute for Safe Medication Practices - ISMP)",
  controlled: "الهيئة الرقابية للمستحضرات الصيدلية (Pharmaceutical Regulatory Authority - PRA)",
  fallback: "منظمة الصحة العالمية (WHO) · هيئة الدواء المصرية (EDA)",
} as const;

export function trustedSourceLabel(source: string | null | undefined): string {
  const normalized = source?.trim().toLowerCase().replace(/[\s-]+/g, "_") ?? "";
  if (/(clinical_)?monograph|world_health_organization|(^|_)who($|_)/.test(normalized)) return TRUSTED_SOURCES.monographs;
  if (/interaction|food_drug|(^|_)fda($|_)/.test(normalized)) return TRUSTED_SOURCES.interactions;
  if (/pregnan|lactat|breast.?feed|(^|_)mohp($|_)/.test(normalized)) return TRUSTED_SOURCES.pregnancy;
  if (/do.?not.?crush|crush|dosage|administration|(^|_)ismp($|_)/.test(normalized)) return TRUSTED_SOURCES.administration;
  if (/controlled|(^|_)nti($|_)|pharmaceutical_regulatory|(^|_)pra($|_)/.test(normalized)) return TRUSTED_SOURCES.controlled;
  if (/catalog|pricing|price|dawai_core|default|egyptian_drug_authority|(^|_)eda($|_)/.test(normalized)) return TRUSTED_SOURCES.catalog;
  return TRUSTED_SOURCES.fallback;
}
