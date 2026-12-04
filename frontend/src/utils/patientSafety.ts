export interface PatientSafetyProfile {
  chronic_conditions?: string[] | null;
  allergies?: string[] | null;
  is_pregnant_or_lactating?: boolean | null;
}

export interface PatientSafetyMedication {
  is_active?: boolean | null;
  active_ingredient?: string | null;
  active_ingredients?: string[] | null;
  drug_name?: string | null;
}

export interface SafetyDrug {
  name_en?: string | null;
  name_ar?: string | null;
  drug_name?: string | null;
  active_ingredient?: string | string[] | null;
  active_ingredients?: string[] | null;
  pregnancy_risk?: boolean | null;
  pregnancy_warning?: boolean | null;
  contraindicated_in_pregnancy?: boolean | null;
  contraindications?: string | string[] | null;
  contraindications_ar?: string | null;
  contraindications_en?: string | null;
  safety_flags?: Array<{ type?: string; severity?: string; message_ar?: string; message_en?: string }> | null;
}

const CONDITION_TERMS: Record<string, string[]> = {
  pressure: ["hypertension", "high blood pressure", "blood pressure", "ضغط", "ارتفاع ضغط"],
  diabetes: ["diabetes", "diabetic", "blood sugar", "السكري", "سكر"],
  asthma: ["asthma", "bronchospasm", "respiratory", "حساسية الصدر", "الربو", "الشعب الهوائية"],
  kidney: ["kidney", "renal", "renal impairment", "قصور الكلى", "الكلى", "كلوي"],
  heart: ["heart disease", "heart failure", "cardiac", "cardiovascular", "أمراض القلب", "القلب"],
  ulcer: ["ulcer", "peptic", "gastric", "stomach", "قرحة المعدة", "قرحة", "المعدة"],
};

export interface AllergyPreset {
  id: string;
  labelAr: string;
  examplesAr: string;
  triggers: string[];
}

export const COMMON_ALLERGY_PRESETS: AllergyPreset[] = [
  {
    id: "penicillin",
    labelAr: "البنسلين",
    examplesAr: "أوجمنتين، هايبيوتك، أموكسيل",
    triggers: [
      "penicillin", "amoxicillin", "ampicillin", "flucloxacillin", "piperacillin",
      "sultamicillin", "clavulanic", "clavulanate", "augmentin", "hibiotic",
      "amoxil", "flumox", "megamox", "curam", "البنسلين", "بنسلين", "أموكسيسيلين", "اوجمنتين",
    ],
  },
  {
    id: "nsaids",
    labelAr: "الأسبرين والمسكنات",
    examplesAr: "كتافلام، بروفين، فولتارين",
    triggers: [
      "nsaid", "nsaids", "aspirin", "acetylsalicylic", "diclofenac", "ibuprofen",
      "ketoprofen", "naproxen", "meloxicam", "piroxicam", "ketorolac", "indomethacin",
      "mefenamic", "dexketoprofen", "lornoxicam", "celecoxib", "etoricoxib",
      "cataflam", "voltaren", "brufen", "ketolac", "profenid",
      "أسبرين", "اسبرين", "بروفين", "كتافلام", "فولتارين", "مسكنات", "مضادات الالتهاب",
    ],
  },
  {
    id: "sulfa",
    labelAr: "السلفا",
    examplesAr: "سبتازول، سلفاسالازين",
    triggers: [
      "sulfa", "sulfonamide", "sulfamethoxazole", "sulfasalazine", "sulfadiazine",
      "sulfacetamide", "trimethoprim", "cotrimoxazole", "septazole", "sutrim",
      "السلفا", "سلفا", "سبتازول",
    ],
  },
  {
    id: "cephalosporin",
    labelAr: "السيفالوسبورين",
    examplesAr: "سيفوتاكس، زينات، سوبراكس",
    triggers: [
      "cephalosporin", "ceftriaxone", "cefadroxil", "cefixime", "cefdinir",
      "cefuroxime", "cephalexin", "cefotaxime", "cefpodoxime", "cefradine",
      "cefepime", "cefotax", "zinnat", "suprax", "curisafe", "السيفالوسبورين", "سيفالوسبورين",
    ],
  },
  {
    id: "g6pd",
    labelAr: "حساسية الفول (G6PD)",
    examplesAr: "أسبرين، سلفا، سيبروفار، نوفالجين",
    triggers: [
      "g6pd", "favism", "aspirin", "acetylsalicylic", "sulfamethoxazole",
      "sulfadiazine", "sulfasalazine", "ciprofloxacin", "norfloxacin", "ofloxacin",
      "nitrofurantoin", "chloramphenicol", "metamizole", "dipyrone", "novalgin",
      "primaquine", "dapsone", "methylene", "حساسية الفول", "انيميا الفول",
    ],
  },
  {
    id: "paracetamol",
    labelAr: "الباراسيتامول",
    examplesAr: "بنادول، أبيمول، سيتال",
    triggers: [
      "paracetamol", "acetaminophen", "panadol", "abimol", "cetal", "paramol",
      "الباراسيتامول", "باراسيتامول", "بنادول", "بانادول",
    ],
  },
  {
    id: "quinolones",
    labelAr: "الكينولون",
    examplesAr: "سيبروفار، تافانيك",
    triggers: [
      "quinolone", "fluoroquinolone", "ciprofloxacin", "levofloxacin", "moxifloxacin",
      "ofloxacin", "norfloxacin", "gemifloxacin", "ciprofar", "tavanic", "الكينولون", "كينولون",
    ],
  },
  {
    id: "macrolides",
    labelAr: "الماكروليد",
    examplesAr: "زيثروماكس، زيثرون، كلاسيد",
    triggers: [
      "macrolide", "azithromycin", "clarithromycin", "erythromycin", "roxithromycin",
      "spiramycin", "zithromax", "xithrone", "klacid", "الماكروليد", "ماكروليد",
    ],
  },
];

const ALLERGY_ALIASES: Record<string, string[]> = Object.fromEntries(
  COMMON_ALLERGY_PRESETS.map((preset) => [preset.id, [preset.labelAr, preset.id, ...preset.triggers]]),
);

function normalize(value: string): string {
  return value
    .toLocaleLowerCase()
    .normalize("NFKD")
    .replace(/[\u064B-\u065F\u0670]/g, "")
    .replace(/[أإآ]/g, "ا")
    .replace(/ى/g, "ي")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

function asStrings(value: string | string[] | null | undefined): string[] {
  if (Array.isArray(value)) return value.filter((item) => typeof item === "string" && item.trim());
  return typeof value === "string" && value.trim()
    ? value.split(/[,،;+/]+/).map((item) => item.trim()).filter(Boolean)
    : [];
}

function findConditionKey(value: string): string | null {
  const normalized = normalize(value);
  for (const [key, aliases] of Object.entries({
    pressure: ["hypertension", "high blood pressure", "ضغط", "الضغط المرتفع"],
    diabetes: ["diabetes", "سكري", "السكري"],
    asthma: ["asthma", "الربو", "حساسية الصدر"],
    kidney: ["kidney", "renal", "الكلى", "قصور الكلى"],
    heart: ["heart", "القلب", "أمراض القلب"],
    ulcer: ["ulcer", "قرحة", "المعدة"],
  })) {
    if (aliases.some((alias) => normalized.includes(normalize(alias)))) return key;
  }
  return null;
}

function medicationIngredients(medication: PatientSafetyMedication): string[] {
  return [...asStrings(medication.active_ingredient), ...asStrings(medication.active_ingredients)]
    .map(normalize)
    .filter(Boolean);
}

export function getPatientSafetyWarnings(
  drug: SafetyDrug,
  profile: PatientSafetyProfile | null | undefined,
  medications: PatientSafetyMedication[] = [],
): string[] {
  if (!profile) return [];

  const warnings: string[] = [];
  const drugIngredients = [...asStrings(drug.active_ingredient), ...asStrings(drug.active_ingredients)].map(normalize).filter(Boolean);
  const drugNames = [drug.name_en, drug.name_ar, drug.drug_name].filter((value): value is string => Boolean(value)).map(normalize);
  const matchableDrugText = [...drugIngredients, ...drugNames].join(" ");

  if (profile.is_pregnant_or_lactating) {
    const pregnancyFlag = drug.pregnancy_risk === true || drug.pregnancy_warning === true ||
      drug.contraindicated_in_pregnancy === true ||
      (drug.safety_flags ?? []).some((flag) => flag.type === "PREGNANCY_RISK");
    if (pregnancyFlag) warnings.push("يوجد تنبيه متعلق بالحمل أو الرضاعة لهذا الدواء. راجعي الطبيب أو الصيدلي قبل استخدامه.");
  }

  const conditionWarnings = new Set<string>();
  const contraindicationText = normalize([
    ...asStrings(drug.contraindications),
    drug.contraindications_ar,
    drug.contraindications_en,
    ...(drug.safety_flags ?? []).flatMap((flag) => [flag.message_ar, flag.message_en]),
  ].filter((value): value is string => Boolean(value)).join(" "));
  for (const condition of profile.chronic_conditions ?? []) {
    const key = findConditionKey(condition);
    const terms = key ? CONDITION_TERMS[key] : [condition];
    const matched = terms.some((term) => contraindicationText.includes(normalize(term)));
    if (matched) conditionWarnings.add(condition);
  }
  if (conditionWarnings.size) {
    warnings.push(`قد يتعارض هذا الدواء مع حالتك الصحية (${[...conditionWarnings].join("، ")}). راجع الطبيب أو الصيدلي.`);
  }

  const allergyMatches = new Set<string>();
  for (const allergy of profile.allergies ?? []) {
    const normalizedAllergy = normalize(allergy);
    if (!normalizedAllergy) continue;
    const aliasGroup = Object.values(ALLERGY_ALIASES).find((aliases) => aliases.some((alias) => {
      const normalizedAlias = normalize(alias);
      return normalizedAlias === normalizedAllergy || normalizedAllergy.includes(normalizedAlias);
    }));
    const terms = aliasGroup?.map(normalize) ?? [normalizedAllergy];
    if (terms.some((term) => matchableDrugText.includes(term))) allergyMatches.add(allergy);
  }
  if (allergyMatches.size) {
    warnings.push(`قد يحتوي هذا الدواء على مادة مرتبطة بحساسية مسجلة لديك (${[...allergyMatches].join("، ")}). لا تستخدمه قبل استشارة الطبيب أو الصيدلي.`);
  }

  const existingIngredients = new Set(
    medications.filter((medication) => medication.is_active !== false).flatMap(medicationIngredients),
  );
  const duplicates = drugIngredients.filter((ingredient) => existingIngredients.has(ingredient));
  if (duplicates.length) warnings.push("توجد مادة فعالة مطابقة في دواء نشط ضمن قائمتك. تحقق من الجرعات مع الطبيب أو الصيدلي لتجنب التكرار.");

  return warnings;
}
