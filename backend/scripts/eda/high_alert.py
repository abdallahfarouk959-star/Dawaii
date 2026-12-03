"""National Egyptian High Alert Medication List 2025: community/ambulatory section.

The PDF table does not parse reliably with table extraction, and the community list is short, so the
named drugs and classes below were transcribed ONCE from the PDF and are VERIFIED AGAINST THE PDF
TEXT by verify(): every name must occur on the community pages, and the forms/strengths text is
read from the PDF line, not from this file. Class-only headings stay class rows: expanding a class
(e.g. sulfonylureas, insulins) into ingredients is a pharmacist decision."""

import re

import pdfplumber

SOURCE = "EDA National Egyptian High Alert Medication List 2025 (community/ambulatory section)"
COMMUNITY_PAGES = (10, 11, 12)

NAMED = {  # drug -> class heading in the list
    "Warfarin": "Antithrombotic agents - anticoagulants",
    "Unfractionated Heparin": "Antithrombotic agents - anticoagulants",
    "Enoxaparin": "Antithrombotic agents - low molecular weight heparin",
    "Nadroparin": "Antithrombotic agents - low molecular weight heparin",
    "Tinzaparin": "Antithrombotic agents - low molecular weight heparin",
    "Dabigatran": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Rivaroxaban": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Apixaban": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Edoxaban": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Fondaparinux": "Antithrombotic agents - direct oral anticoagulants / factor Xa inhibitors",
    "Argatroban": "Antithrombotic agents - direct thrombin inhibitors",
    "Bivalirudin": "Antithrombotic agents - direct thrombin inhibitors",
    "Recombinant Hirudin": "Antithrombotic agents - direct thrombin inhibitors",
    "Azathioprine": "Immunosuppressant agents, oral and parenteral",
    "Cyclosporine": "Immunosuppressant agents, oral and parenteral",
    "Tacrolimus": "Immunosuppressant agents, oral and parenteral",
    "Mycophenolate mofetil": "Immunosuppressant agents, oral and parenteral",
    "Sirolimus": "Immunosuppressant agents, oral and parenteral",
    "Everolimus": "Immunosuppressant agents, oral and parenteral",
    "Tramadol": "Opioids, all routes of administration",
    "Morphine sulfate": "Opioids, all routes of administration",
    "Pethidine": "Opioids, all routes of administration",
    "Fentanyl": "Opioids, all routes of administration",
    "Nalbuphine": "Opioids, all routes of administration",
    "Oxycodone": "Opioids, all routes of administration",
    "Ketamine": "Moderate and minimal sedation agents, oral, for children",
    "Carbamazepine": "Specific medications",
    "Epinephrine": "Specific medications",
    "Lamotrigine": "Specific medications",
    "Phenytoin": "Specific medications",
    "Valproic acid": "Specific medications",
}
CLASSES = [  # class-only headings (no single named drug): need pharmacist expansion
    "Chemotherapeutic agents, excluding hormonal therapy",
    "Oral and parenteral chemotherapy (e.g., capecitabine, cyclophosphamide)",
    "Oral targeted therapy and immunotherapy (e.g., palbociclib, imatinib, bosutinib)",
    "Insulins, all formulations and strengths",
    "Medications contraindicated during pregnancy (e.g., bosentan, isotretinoin)",
    "Pediatric liquid medications that require measurement",
    "Antidiabetic medications: oral sulfonylurea alone or in combination",
    "Antidiabetic medications: oral SGLT2 inhibitors alone or in combination",
    "Antidiabetic medications: GLP-1 medications",
]


def read_community_text(pdf_path: str) -> list[str]:
    lines: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for pno in COMMUNITY_PAGES:
            lines += (pdf.pages[pno - 1].extract_text() or "").splitlines()
    return [" ".join(ln.split()) for ln in lines]


def build(pdf_path: str) -> tuple[list[dict], list[str]]:
    """Returns (rows, problems). A problem = a name or class that the PDF does not contain."""
    lines = read_community_text(pdf_path)
    blob = "\n".join(lines).lower()
    rows: list[dict] = []
    problems: list[str] = []
    for drug, klass in NAMED.items():
        idx = next((i for i, ln in enumerate(lines) if ln.lower().startswith(drug.lower())), None)
        if idx is None:
            problems.append(f"NAME_NOT_FOUND: {drug}")
            continue
        forms = lines[idx][len(drug):].strip()
        rows.append({"row_type": "DRUG", "ingredient_key": re.sub(r"[^a-z]", "", drug.lower()), "drug": drug,
                     "class_name": klass, "forms_strengths_first_line": forms, "source": SOURCE,
                     "verification_status": "PRELIMINARY", "reviewed_by": "", "reviewed_at": ""})
    for c in CLASSES:
        key = re.sub(r"\s+", " ", c.split(":")[-1].split("(")[0].strip().lower())
        if key.split(",")[0][:18] not in blob:
            problems.append(f"CLASS_NOT_FOUND: {c}")
        rows.append({"row_type": "CLASS", "ingredient_key": "", "drug": "", "class_name": c,
                     "forms_strengths_first_line": "", "source": SOURCE, "verification_status": "PRELIMINARY",
                     "reviewed_by": "", "reviewed_at": ""})
    return rows, problems
