"""Egyptian clinical allergy family cross-reactivity matching.

Mirrors the 8 clinical allergy families used in Mobile (allergyMatcher.ts) and
Web (patientSafety.ts) so a patient's declared allergy (e.g. "البنسلين" or
"حساسية الفول (G6PD)") reliably catches cross-reactive active ingredients and
Egyptian commercial brands in chat, drug info, alternatives, and triage.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..engines.text_norm import normalize


@dataclass(frozen=True)
class AllergyFamily:
    id: str
    label_ar: str
    ingredients_summary: str
    brands_ar: str
    triggers: tuple[str, ...]


ALLERGY_FAMILIES: tuple[AllergyFamily, ...] = (
    AllergyFamily(
        id="penicillin",
        label_ar="البنسلين",
        ingredients_summary="Amoxicillin, Ampicillin, Flucloxacillin, Piperacillin, Sultamicillin, Penicillin G/V",
        brands_ar=(
            "Augmentin (أوجمنتين)، Hibiotic (هايبيوتك)، Amoxil (أموكسيل)، "
            "Flumox (فلوموكس)، Megamox (ميجاموكس)، Curam (كيورام)، Unasyn (يوناسين)"
        ),
        triggers=(
            "penicillin", "amoxicillin", "ampicillin", "flucloxacillin",
            "piperacillin", "sultamicillin", "clavulanic", "clavulanate",
            "augmentin", "hibiotic", "amoxil", "flumox", "megamox", "curam",
            "بنسلين", "بنسيلين", "اموكسيسيلين", "اموكسيسيللين", "اوجمنتين", "هايبيوتك",
            "اموكسيل", "فلوموكس", "ميجاموكس", "كيورام",
        ),
    ),
    AllergyFamily(
        id="nsaids",
        label_ar="الأسبرين والمسكنات",
        ingredients_summary=(
            "Aspirin (Acetylsalicylic acid), Ibuprofen, Diclofenac, "
            "Ketoprofen, Naproxen, Meloxicam, Ketorolac"
        ),
        brands_ar=(
            "Aspocid (أسبوسيد)، Brufen (بروفين)، Cataflam (كتافلام)، "
            "Voltaren (فولتارين)، Ketolac (كيتولاك)، Profenid (بروفينيد)"
        ),
        triggers=(
            "nsaid", "nsaids", "aspirin", "acetylsalicylic", "diclofenac",
            "ibuprofen", "ketoprofen", "naproxen", "meloxicam", "piroxicam",
            "ketorolac", "indomethacin", "mefenamic", "dexketoprofen",
            "lornoxicam", "celecoxib", "etoricoxib", "cataflam", "voltaren",
            "brufen", "ketolac", "profenid", "اسبرين", "بروفين", "كتافلام",
            "فولتارين", "كيتولاك", "مسكنات", "مضادات الالتهاب",
        ),
    ),
    AllergyFamily(
        id="sulfa",
        label_ar="السلفا",
        ingredients_summary="Sulfamethoxazole (Co-trimoxazole), Sulfasalazine, Sulfadiazine, Sulfacetamide",
        brands_ar="Septazole (سبتازول)، Sutrim (سوتريم)، Salazopyrin (سلازوبيرين)",
        triggers=(
            "sulfa", "sulfonamide", "sulfamethoxazole", "sulfasalazine",
            "sulfadiazine", "sulfacetamide", "trimethoprim", "cotrimoxazole",
            "co-trimoxazole", "septazole", "sutrim", "سلفا", "سبتازول",
            "سلفاسالازين",
        ),
    ),
    AllergyFamily(
        id="cephalosporin",
        label_ar="السيفالوسبورين",
        ingredients_summary="Ceftriaxone, Cefotaxime, Cefuroxime, Cefixime, Cefadroxil, Cephalexin, Cefdinir",
        brands_ar=(
            "Cefotax (سيفوتاكس)، Zinnat (زينات)، Suprax (سوبراكس)، "
            "Curisafe (كيوريسيف)، Ceftriaxone (سيفترياكسون)"
        ),
        triggers=(
            "cephalosporin", "ceftriaxone", "cefadroxil", "cefixime",
            "cefdinir", "cefuroxime", "cephalexin", "cefotaxime",
            "cefpodoxime", "cefradine", "cefepime", "cefotax", "zinnat",
            "suprax", "curisafe", "سيفالوسبورين", "سيفوتاكس", "زينات",
            "سوبراكس", "كيوريسيف",
        ),
    ),
    AllergyFamily(
        id="g6pd",
        label_ar="حساسية الفول (G6PD)",
        ingredients_summary=(
            "Aspirin, Sulfamethoxazole (Sulfa), Ciprofloxacin, Norfloxacin, "
            "Nitrofurantoin, Metamizole (Dipyrone), Primaquine"
        ),
        brands_ar=(
            "Aspocid/Aspirin (الأسبرين)، Septazole (سبتازول)، Ciprofar (سيبروفار)، "
            "Novalgin (نوفالجين)، Macrofuran (ماكروفيوران)"
        ),
        triggers=(
            "g6pd", "favism", "aspirin", "acetylsalicylic", "sulfamethoxazole",
            "sulfadiazine", "sulfasalazine", "ciprofloxacin", "norfloxacin",
            "ofloxacin", "nitrofurantoin", "chloramphenicol", "metamizole",
            "dipyrone", "novalgin", "primaquine", "dapsone", "methylene",
            "حساسيه الفول", "انيميا الفول", "الفول", "نوفالجين", "سيبروفار",
        ),
    ),
    AllergyFamily(
        id="paracetamol",
        label_ar="الباراسيتامول",
        ingredients_summary="Paracetamol (Acetaminophen)",
        brands_ar="Panadol (بانادول)، Abimol (أبيمول)، Cetal (سيتال)، Paramol (بارامول)، Adol (أدول)",
        triggers=(
            "paracetamol", "acetaminophen", "panadol", "abimol", "cetal",
            "paramol", "باراسيتامول", "بانادول", "بنادول", "ابيمول", "سيتال",
        ),
    ),
    AllergyFamily(
        id="quinolones",
        label_ar="الكينولون",
        ingredients_summary="Ciprofloxacin, Levofloxacin, Moxifloxacin, Ofloxacin, Norfloxacin",
        brands_ar="Ciprofar (سيبروفار)، Tavanic (تافانيك)، Avalox (أفالوكس)، Ciprobay (سيبروباي)",
        triggers=(
            "quinolone", "fluoroquinolone", "ciprofloxacin", "levofloxacin",
            "moxifloxacin", "ofloxacin", "norfloxacin", "gemifloxacin",
            "ciprofar", "tavanic", "كينولون", "سيبروفار", "تافانيك",
        ),
    ),
    AllergyFamily(
        id="macrolides",
        label_ar="الماكروليد",
        ingredients_summary="Azithromycin, Clarithromycin, Erythromycin, Spiramycin",
        brands_ar="Zithromax (زيثروماكس)، Xithrone (زيثرون)، Klacid (كلاسيد)، Zisrocin (زيسروسين)",
        triggers=(
            "macrolide", "azithromycin", "clarithromycin", "erythromycin",
            "roxithromycin", "spiramycin", "zithromax", "xithrone", "klacid",
            "ماكروليد", "زيثروماكس", "زيثرون", "كلاسيد",
        ),
    ),
)

# Pre-normalized trigger lookup for O(1)-style fast matching.
_NORMALIZED_FAMILIES: tuple[tuple[AllergyFamily, str, str, tuple[str, ...]], ...] = tuple(
    (
        fam,
        normalize(fam.label_ar, strip_definite_article=False),
        normalize(fam.label_ar, strip_definite_article=True),
        tuple(dict.fromkeys(
            norm
            for raw in fam.triggers
            for norm in (
                normalize(raw, strip_definite_article=False),
                normalize(raw, strip_definite_article=True),
            )
            if norm
        )),
    )
    for fam in ALLERGY_FAMILIES
)


def _match_family(allergy: str) -> AllergyFamily | None:
    norm_full = normalize(allergy, strip_definite_article=False)
    norm_stripped = normalize(allergy, strip_definite_article=True)
    if not norm_full:
        return None
    for fam, label_full, label_stripped, triggers in _NORMALIZED_FAMILIES:
        if (
            norm_full == fam.id
            or norm_full == label_full
            or norm_stripped == label_stripped
            or (len(norm_stripped) >= 3 and norm_stripped in label_stripped)
            or any(
                norm_full == t or norm_stripped == t or (len(t) >= 4 and t in norm_full)
                for t in triggers
            )
        ):
            return fam
    return None


def expand_allergy_triggers(allergy: str) -> tuple[str, ...]:
    """Expand a user's allergy string into normalized trigger tokens."""
    norm_full = normalize(allergy, strip_definite_article=False)
    norm_stripped = normalize(allergy, strip_definite_article=True)
    if not norm_full:
        return ()
    fam = _match_family(allergy)
    if fam is None:
        return tuple(dict.fromkeys(t for t in (norm_full, norm_stripped) if t))
    for candidate, _lf, _ls, triggers in _NORMALIZED_FAMILIES:
        if candidate.id == fam.id:
            return tuple(dict.fromkeys((norm_full, norm_stripped, *triggers)))
    return (norm_full,)


def match_allergy_family(text: str) -> AllergyFamily | None:
    """Public helper to find which clinical allergy family a text or allergy name refers to."""
    return _match_family(text)


def format_family_avoidance_ar(fam: AllergyFamily) -> str:
    return (
        f"• عائلة «{fam.label_ar}»:\n"
        f"  - مواد فعالة يجب تجنبها: {fam.ingredients_summary}.\n"
        f"  - أمثلة تجارية شهيرة في مصر: {fam.brands_ar}."
    )


def find_allergy_conflict(
    allergies: list[str] | tuple[str, ...],
    *,
    name_en: str | None = None,
    name_ar: str | None = None,
    active_ingredient_key: str | None = None,
    active_ingredients: list[str] | tuple[str, ...] | None = None,
    extra_searchable: str | None = None,
) -> tuple[str, str] | None:
    """Return (declared_allergy, matched_term) if any allergy conflicts with the drug.

    Family cross-reactivity triggers are matched strictly against the drug's
    names and active ingredients (to avoid false positives from leaflet text
    that mentions safe alternatives). Direct raw allergy strings also fall back
    to extra_searchable (e.g., contraindications/warnings) for backwards
    compatibility with exact-substring allergy checks.
    """
    if not allergies:
        return None

    identity_parts = [
        name_en,
        name_ar,
        active_ingredient_key,
        *(active_ingredients or ()),
    ]
    identity_full = normalize(" ".join(filter(None, identity_parts)), strip_definite_article=False)
    identity_stripped = normalize(" ".join(filter(None, identity_parts)), strip_definite_article=True)
    identity_tokens = set(identity_full.split()) | set(identity_stripped.split())

    extra_norm = normalize(extra_searchable or "", strip_definite_article=False)

    for allergy in allergies:
        raw_full = normalize(allergy, strip_definite_article=False)
        if not raw_full:
            continue
        fam = _match_family(allergy)
        triggers = expand_allergy_triggers(allergy)
        for trigger in triggers:
            if not trigger:
                continue
            if " " in trigger:
                if trigger in identity_full or trigger in identity_stripped:
                    return (allergy, trigger)
            elif trigger in identity_tokens or (len(trigger) >= 5 and trigger in identity_full):
                return (allergy, trigger)
        if fam is None and raw_full in extra_norm:
            return (allergy, raw_full)
    return None
