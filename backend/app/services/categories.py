"""Deterministic mapping from source category strings to patient-facing groups."""

import re
from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..models import Drug, DrugDuplicateAlias


@dataclass(frozen=True, slots=True)
class CategoryDefinition:
    slug: str
    name_ar: str
    name_en: str
    description_ar: str
    icon_key: str
    keywords: tuple[str, ...]


CATEGORIES = (
    CategoryDefinition(
        "pain-fever", "المسكنات والصداع وخافضات الحرارة", "Pain & fever",
        "الأدوية المصنفة ضمن الألم والصداع والحرارة.", "pain",
        ("nsaid", "analgesic", "antipyretic", "migraine", "pain"),
    ),
    CategoryDefinition(
        "cold-flu-cough", "البرد والإنفلونزا والكحة", "Cold, flu & cough",
        "الأدوية المصنفة ضمن أعراض البرد والإنفلونزا والتنفس والكحة.", "respiratory",
        ("cold", "cough", "couch", "couph", "flu", "mucolytic", "expectorant",
         "antitussive", "decongestant", "bronchodilator", "asthma"),
    ),
    CategoryDefinition(
        "antibiotics", "المضادات الحيوية ومضادات العدوى", "Antibiotics & infections",
        "الأدوية المصنفة ضمن المضادات الحيوية ومضادات العدوى.", "infection",
        ("antibiotic", "antibacterial", "cephalosporin", "quinolone", "macrolide",
         "penicillin", "antifungal", "antiviral", "antiprotozoal", "antiseptic"),
    ),
    CategoryDefinition(
        "digestive-stomach", "الجهاز الهضمي والمعدة والقولون", "Digestive & stomach",
        "الأدوية المصنفة ضمن المعدة والجهاز الهضمي والقولون.", "digestive",
        ("peptic ulcer", "proton pump", "antacid", "git", "digestive", "antispasmodic",
         "laxative", "antidiarrheal", "antiemetic", "colon", "liver", "hemorrhoid",
         "haemorrhoid"),
    ),
    CategoryDefinition(
        "allergy-sinus", "الحساسية والجيوب الأنفية", "Allergy & sinuses",
        "الأدوية المصنفة ضمن الحساسية والجيوب الأنفية.", "allergy",
        ("antihistamine", "allergic", "allergy", "rhinitis", "sinus"),
    ),
    CategoryDefinition(
        "vitamins-supplements", "الفيتامينات والمكملات الغذائية", "Vitamins & supplements",
        "الفيتامينات والمعادن والمكملات المصنفة في قاعدة البيانات.", "supplements",
        ("vitamin", "multivitamin", "myltivitamin", "dietary supplement", "dietry",
         "iron", "calcium", "omega", "zinc", "magnesium", "mineral", "probiotic",
         "antioxidant", "immunity", "appetizer"),
    ),
    CategoryDefinition(
        "heart-blood-pressure", "القلب والضغط والدهون والسيولة", "Heart & blood pressure",
        "الأدوية المصنفة ضمن القلب وضغط الدم والدهون والسيولة.", "heart",
        ("hypertensive", "hypertension", "heart", "cardiac", "statin", "lipid",
         "cholesterol", "anticoagulant", "antiplatelet", "arrhythmia", "diuretic",
         "vasodilator"),
    ),
    CategoryDefinition(
        "diabetes-endocrine", "السكري والغدد والهرمونات", "Diabetes & hormones",
        "الأدوية المصنفة ضمن السكري والغدد والهرمونات.", "diabetes",
        ("diabetic", "diabetes", "insulin", "thyroid", "hormone", "glp 1"),
    ),
    CategoryDefinition(
        "bones-joints-muscles", "العظام والمفاصل والعضلات", "Bones, joints & muscles",
        "الأدوية المصنفة ضمن العظام والمفاصل والعضلات.", "bones",
        ("rheumatic", "osteoarthritis", "joint", "bone", "muscle relaxant", "gout",
         "osteoporosis", "chondroprotective"),
    ),
    CategoryDefinition(
        "neurology-psychiatry", "المخ والأعصاب والصحة النفسية", "Neurology & mental health",
        "الأدوية المصنفة ضمن المخ والأعصاب والصحة النفسية.", "neurology",
        ("psychiatric", "antidepressant", "antipsychotic", "epileptic", "parkinson",
         "brain", "nervous", "sleep", "hypnotic", "nootropic"),
    ),
    CategoryDefinition(
        "dermatology-skin", "الجلدية والعناية بالبشرة", "Dermatology & skin",
        "الأدوية والمنتجات المصنفة ضمن الجلد والعناية بالبشرة.", "skin",
        ("skin", "acne", "moisturizing", "moisturising", "whitening", "sun block",
         "sunscreen", "soothing", "scar", "wound", "burn", "eczema", "psoriasis",
         "topical"),
    ),
    CategoryDefinition(
        "hair-care", "العناية بالشعر وتساقطه", "Hair care",
        "الأدوية والمنتجات المصنفة ضمن العناية بالشعر وفروة الرأس.", "hair",
        ("hair", "dandruff", "alopecia"),
    ),
    CategoryDefinition(
        "eye-ear-nasal", "العيون والأذن والأنف", "Eye, ear & nasal",
        "الأدوية والمنتجات المصنفة ضمن العيون والأذن والأنف.", "senses",
        ("eye", "ear", "nasal", "ophthalmic", "contact lens"),
    ),
    CategoryDefinition(
        "pediatrics-infant", "الأطفال وألبان الرضع", "Children & infants",
        "الأدوية والمنتجات المصنفة ضمن الأطفال والرضع.", "children",
        ("milk", "infant", "colic", "diaper", "kids", "pediatric"),
    ),
    CategoryDefinition(
        "womens-health", "صحة المرأة", "Women's health",
        "الأدوية والمنتجات المصنفة ضمن صحة المرأة.", "womens-health",
        ("vaginal", "feminine", "contraceptive", "pregnancy", "menopause",
         "lactagogue", "gynaecology"),
    ),
    CategoryDefinition(
        "oncology-specialty", "الأورام والتخصصات الدقيقة", "Oncology & specialty",
        "الأدوية والمنتجات المصنفة ضمن الأورام أو تخصصات أخرى دقيقة.", "specialty",
        ("antineoplastic", "immunosuppressant", "vaccine", "contrast", "anesthetic",
         "anaesthesia"),
    ),
)

CATEGORY_BY_SLUG = {category.slug: category for category in CATEGORIES}


def _normalize_label(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


KEYWORD_PATTERNS = {
    category.slug: tuple(
        re.compile(
            r"(?<![a-z0-9])(?:anti ?|antihyper|hyper|hypo)?"
            + re.escape(_normalize_label(keyword))
            + r"(?:s|es|ic|ics|emic|emics)?(?![a-z0-9])"
        )
        for keyword in category.keywords
    )
    for category in CATEGORIES
}


@lru_cache(maxsize=8192)
def normalize_category(raw_category: str | None) -> CategoryDefinition:
    """Earliest matching term wins; ties follow CATEGORIES order; unknowns use specialty."""
    normalized = _normalize_label(raw_category or "")
    matches = [
        (match.start(), index, category)
        for index, category in enumerate(CATEGORIES)
        for pattern in KEYWORD_PATTERNS[category.slug]
        if (match := pattern.search(normalized)) is not None
    ]
    return min(matches, key=lambda match: match[:2])[2] if matches else CATEGORIES[-1]


def category_counts(db: Session) -> dict[str, dict[str, int]]:
    """Aggregate distinct source labels, assigning every row exactly once."""
    counts = {category.slug: {"core": 0, "total": 0} for category in CATEGORIES}
    rows = db.execute(
        select(
            Drug.category,
            func.count(Drug.id),
            func.sum(case((Drug.in_core.is_(True), 1), else_=0)),
        )
        .where(Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id)))
        .group_by(Drug.category)
    )
    for raw_category, total_count, core_count in rows:
        slug = normalize_category(raw_category).slug
        counts[slug]["total"] += total_count
        counts[slug]["core"] += core_count or 0
    return counts


def category_drug_page(
    db: Session, slug: str, *, page: int, limit: int, core_only: bool
) -> tuple[int, list[Drug]]:
    """Use the same Python rules as counts, then paginate matching rows in SQL."""
    raw_categories = [
        raw_category
        for raw_category in db.scalars(select(Drug.category).distinct())
        if raw_category is not None and normalize_category(raw_category).slug == slug
    ]
    predicate = Drug.category.in_(raw_categories)
    if slug == CATEGORIES[-1].slug:
        predicate = predicate | Drug.category.is_(None)
    filters = [predicate, Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id))]
    if core_only:
        filters.append(Drug.in_core.is_(True))
    total = db.scalar(select(func.count()).select_from(Drug).where(*filters)) or 0
    items = list(db.scalars(
        select(Drug)
        .where(*filters)
        .order_by(func.lower(Drug.name_en), Drug.id)
        .offset((page - 1) * limit)
        .limit(limit)
    ))
    return total, items
