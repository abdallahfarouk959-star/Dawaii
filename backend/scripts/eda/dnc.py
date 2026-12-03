"""Parse the Egyptian Do Not Crush Medication List 2026 (EDREX: NDL.CAP.care.005).

Output rows are DRAFTS (PRELIMINARY). Each row: ingredient, dosage form text, EDA category and the
EDA comment. Mapping to patient-facing flag text happens in the flag builder, by category."""

import re

import pdfplumber

SOURCE = "EDA Egyptian Do Not Crush Medication List 2026 (EDREX: NDL.CAP.care.005, issued 15 April 2026)"

SECTIONS = [
    "Irritants",
    "Modified-Release Oral Solid Dosage Forms",
    "Enteric Coated Tablets",
    "Dissolvable Dosage Forms and Medications whose Effectiveness is Affected by Crushing",
    "Drugs Considered to Be Hazardous",
    "Medications with Very Precise Dosing Requirements",
    "Tablets that are Coated for Taste-Modification and Capsules",
    "Capsules with Liquid Content",
    "Medications Manufactured with Special Technologies",
]
CATEGORY = {
    SECTIONS[0]: "IRRITANT", SECTIONS[1]: "MODIFIED_RELEASE", SECTIONS[2]: "ENTERIC_COATED",
    SECTIONS[3]: "DISSOLVABLE_OR_AFFECTED", SECTIONS[4]: "HAZARDOUS", SECTIONS[5]: "PRECISE_DOSING",
    SECTIONS[6]: "TASTE_COATING", SECTIONS[7]: "LIQUID_FILLED", SECTIONS[8]: "SPECIAL_TECHNOLOGY",
}


def _clean(s: str | None) -> str:
    return " ".join((s or "").replace("\n", " ").split())


def _section_of(text: str) -> str | None:
    t = re.sub(r"\s+", " ", text.lower())
    for sec in SECTIONS:
        if re.sub(r"\s+", " ", sec.lower()) in t:
            return sec
    return None


def parse(pdf_path: str) -> list[dict]:
    rows: list[dict] = []
    section = None
    with pdfplumber.open(pdf_path) as pdf:
        for pno, page in enumerate(pdf.pages, 1):
            if pno < 10 or pno > 19:  # the list itself (pages 9-18 of the document)
                continue
            for table in page.extract_tables():
                for raw in table:
                    cells = [_clean(c) for c in raw]
                    non_empty = [c for c in cells if c]
                    if not non_empty:
                        continue
                    sec = _section_of(" ".join(non_empty)) if len(non_empty) == 1 else None
                    if sec:
                        section = sec
                        continue
                    if cells[0].lower().startswith("active ingredient"):
                        continue
                    if len(cells) < 3 or not cells[0]:
                        continue
                    rows.append({
                        "ingredient_raw": cells[0], "dosage_form_raw": cells[1], "comment": cells[2],
                        "section": section or "", "category": CATEGORY.get(section or "", ""), "page": pno,
                    })
    return rows
