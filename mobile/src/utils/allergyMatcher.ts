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
      "penicillin",
      "amoxicillin",
      "ampicillin",
      "flucloxacillin",
      "piperacillin",
      "sultamicillin",
      "clavulanic",
      "clavulanate",
      "augmentin",
      "hibiotic",
      "amoxil",
      "flumox",
      "megamox",
      "curam",
      "بنسلين",
      "اموكسيسيلين",
      "أوجمنتين",
      "اوجمنتين",
    ],
  },
  {
    id: "nsaids",
    labelAr: "الأسبرين والمسكنات",
    examplesAr: "كتافلام، بروفين، فولتارين",
    triggers: [
      "aspirin",
      "acetylsalicylic",
      "diclofenac",
      "ibuprofen",
      "ketoprofen",
      "naproxen",
      "meloxicam",
      "piroxicam",
      "ketorolac",
      "indomethacin",
      "mefenamic",
      "dexketoprofen",
      "lornoxicam",
      "cataflam",
      "voltaren",
      "brufen",
      "ketolac",
      "profenid",
      "اسبرين",
      "أسبرين",
      "بروفين",
      "كتافلام",
      "فولتارين",
      "مسكنات",
    ],
  },
  {
    id: "sulfa",
    labelAr: "السلفا",
    examplesAr: "سبتازول، سلفاسالازين",
    triggers: [
      "sulfa",
      "sulfamethoxazole",
      "sulfasalazine",
      "sulfadiazine",
      "sulfacetamide",
      "trimethoprim",
      "cotrimoxazole",
      "co-trimoxazole",
      "septazole",
      "sutrim",
      "سلفا",
      "سبتازول",
    ],
  },
  {
    id: "cephalosporin",
    labelAr: "السيفالوسبورين",
    examplesAr: "سيفوتاكس، زينات، سوبراكس",
    triggers: [
      "cephalosporin",
      "ceftriaxone",
      "cefadroxil",
      "cefixime",
      "cefdinir",
      "cefuroxime",
      "cephalexin",
      "cefotaxime",
      "cefpodoxime",
      "cefradine",
      "cefepime",
      "cefotax",
      "zinnat",
      "suprax",
      "curisafe",
      "سيفالوسبورين",
    ],
  },
  {
    id: "g6pd",
    labelAr: "حساسية الفول (G6PD)",
    examplesAr: "أسبرين، سلفا، سيبروفار، نوفالجين",
    triggers: [
      "g6pd",
      "aspirin",
      "acetylsalicylic",
      "sulfamethoxazole",
      "sulfadiazine",
      "sulfasalazine",
      "ciprofloxacin",
      "norfloxacin",
      "ofloxacin",
      "nitrofurantoin",
      "chloramphenicol",
      "metamizole",
      "dipyrone",
      "novalgin",
      "primaquine",
      "dapsone",
      "methylene",
      "حساسية الفول",
      "انيميا الفول",
    ],
  },
  {
    id: "paracetamol",
    labelAr: "الباراسيتامول",
    examplesAr: "بنادول، أبيمول، سيتال",
    triggers: [
      "paracetamol",
      "acetaminophen",
      "panadol",
      "abimol",
      "cetal",
      "paramol",
      "باراسيتامول",
      "بنادول",
    ],
  },
  {
    id: "quinolones",
    labelAr: "الكينولون",
    examplesAr: "سيبروفار، تافانيك",
    triggers: [
      "quinolone",
      "ciprofloxacin",
      "levofloxacin",
      "moxifloxacin",
      "ofloxacin",
      "norfloxacin",
      "gemifloxacin",
      "ciprofar",
      "tavanic",
      "كينولون",
    ],
  },
  {
    id: "macrolides",
    labelAr: "الماكروليد",
    examplesAr: "زيثروماكس، زيثرون، كلاسيد",
    triggers: [
      "macrolide",
      "azithromycin",
      "clarithromycin",
      "erythromycin",
      "roxithromycin",
      "spiramycin",
      "zithromax",
      "xithrone",
      "klacid",
      "ماكروليد",
    ],
  },
];

export interface AllergyMatchResult {
  allergyLabel: string;
  matchedTerm: string;
}

export interface AllergyCheckTarget {
  name_en?: string | null;
  name_ar?: string | null;
  active_ingredients?: string[] | null;
}

function normalize(text: string): string {
  return text.trim().toLowerCase().replace(/\s+/g, " ");
}

/**
 * Expands a user allergy entry (e.g. "البنسلين" or "Penicillin" or "amoxicillin")
 * into all clinically related trigger keywords so family cross-reactivity is caught.
 */
function expandTriggers(allergyEntry: string): string[] {
  const norm = normalize(allergyEntry);
  if (!norm) return [];

  const matchedPreset = COMMON_ALLERGY_PRESETS.find(
    (p) =>
      normalize(p.labelAr) === norm ||
      p.id === norm ||
      p.triggers.some((t) => norm === t || (norm.length >= 4 && t === norm))
  );

  if (matchedPreset) {
    return Array.from(new Set([norm, ...matchedPreset.triggers]));
  }
  return [norm];
}

export function matchDrugAllergies(
  target: AllergyCheckTarget | null | undefined,
  userAllergies: string[]
): AllergyMatchResult | null {
  if (!target || userAllergies.length === 0) return null;

  const ingredients = (target.active_ingredients ?? []).map(normalize).filter(Boolean);
  const haystack = normalize(
    `${target.name_en ?? ""} ${target.name_ar ?? ""} ${ingredients.join(" ")}`
  );
  if (!haystack) return null;

  for (const rawAllergy of userAllergies) {
    const trimmed = rawAllergy.trim();
    if (!trimmed) continue;
    const triggers = expandTriggers(trimmed);

    for (const trig of triggers) {
      if (trig.length < 3) continue;
      // Prefer exact ingredient match first so we can show the triggering active substance
      const ingHit = ingredients.find((ing) => ing.includes(trig) || trig.includes(ing));
      if (ingHit) {
        return { allergyLabel: trimmed, matchedTerm: ingHit };
      }
      if (haystack.includes(trig)) {
        return { allergyLabel: trimmed, matchedTerm: trig };
      }
    }
  }

  return null;
}
