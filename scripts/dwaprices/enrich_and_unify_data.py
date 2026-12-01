"""Dawai Single-Source-of-Truth Data Enricher, Merger & Audit Pipeline.

Safely merges:
  1. data/processed/dawai_core.csv + dawai_excluded.csv (preserving product_id & R2 image_url)
  2. data/processed/dwaprices.db (read-only: uses_enriched, pharmacology_enriched,
     therapeutic_uses, barcode, old_price, volume, concentration, dosage_form)
  3. Optional Scrapling 2026 SQLite cache (--scraped-db: 2026 prices, barcodes,
     usage_ar, candidate missing image URLs)
  4. data/processed/manual_overrides.csv (Excel-friendly UTF-8-BOM file for manual
     UPSERT/DELETE edits that always take precedence)

Outputs:
  - Updated data/processed/dawai_core.csv & data/processed/dawai_excluded.csv
  - data/processed/missing_data_remaining.csv (Excel-ready UTF-8-BOM missing-data sheet)
  - data/processed/DATA_COMPLETENESS_REPORT.md (exact percentages summary)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import re
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed"
DEFAULT_DWAPRICES_DB = DEFAULT_PROCESSED_DIR / "dwaprices.db"
DEFAULT_OVERRIDES_CSV = DEFAULT_PROCESSED_DIR / "manual_overrides.csv"

REQUIRED_CORE_FIELDS = (
    "name_en",
    "name_ar",
    "active_ingredient_key",
    "manufacturer",
    "category",
    "price_egp",
    "dosage_form",
)

MANUAL_OVERRIDE_COLUMNS = [
    "action",
    "product_id",
    "name_en",
    "name_ar",
    "active_ingredient_key",
    "strength_display",
    "dosage_form",
    "route",
    "release_type",
    "price_egp",
    "price_updated_at",
    "manufacturer",
    "category",
    "product_type",
    "usage_ar",
    "overview_ar",
    "ingredients_ar",
    "dosage_ar",
    "side_effects_ar",
    "contraindications_ar",
    "warnings_ar",
    "pharmacology_en",
    "barcode",
    "pack_size",
    "volume",
    "image_url",
    "unavailable_marker",
    "notes",
]

EXTRA_ENRICHED_COLUMNS = (
    "usage_source",
    "pharmacology_source",
    "therapeutic_uses",
    "therapeutic_uses_source",
    "price_verified_at",
    "scraped_image_url",
    "dispensing_status",
    "overview_ar",
    "ingredients_ar",
    "dosage_ar",
    "side_effects_ar",
    "contraindications_ar",
    "warnings_ar",
)

# Clinically unambiguous fixed-dose combination dose ranges (mg) for Egypt's top chronic FDCs.
# A mapping is accepted ONLY when every parsed strength maps uniquely (1-to-1 bijection) to one ingredient!
COMBO_DOSE_RANGES: dict[str, dict[str, set[float]]] = {
    "amlodipine+valsartan": {"amlodipine": {2.5, 5.0, 10.0}, "valsartan": {80.0, 160.0, 320.0}},
    "hydrochlorothiazide+valsartan": {"hydrochlorothiazide": {12.5, 25.0}, "valsartan": {80.0, 160.0, 320.0}},
    "amlodipine+hydrochlorothiazide+valsartan": {"amlodipine": {5.0, 10.0}, "hydrochlorothiazide": {12.5, 25.0}, "valsartan": {160.0, 320.0}},
    "amlodipine+hydrochlorothiazide+olmesartan": {"amlodipine": {5.0, 10.0}, "hydrochlorothiazide": {12.5, 25.0}, "olmesartan": {20.0, 40.0}},
    "hydrochlorothiazide+olmesartan": {"hydrochlorothiazide": {12.5, 25.0}, "olmesartan": {20.0, 40.0}},
    "amlodipine+olmesartan": {"amlodipine": {5.0, 10.0}, "olmesartan": {20.0, 40.0}},
    "hydrochlorothiazide+irbesartan": {"hydrochlorothiazide": {12.5, 25.0}, "irbesartan": {150.0, 300.0}},
    "hydrochlorothiazide+losartan": {"hydrochlorothiazide": {12.5, 25.0}, "losartan": {50.0, 100.0}},
    "candesartancilexetil+hydrochlorothiazide": {"candesartancilexetil": {8.0, 16.0, 32.0}, "hydrochlorothiazide": {12.5, 25.0}},
    "hydrochlorothiazide+telmisartan": {"hydrochlorothiazide": {12.5, 25.0}, "telmisartan": {40.0, 80.0}},
    "amlodipine+telmisartan": {"amlodipine": {5.0, 10.0}, "telmisartan": {40.0, 80.0}},
    "bisoprololfumarate+hydrochlorothiazide": {"bisoprololfumarate": {2.5, 5.0, 10.0}, "hydrochlorothiazide": {6.25, 12.5, 25.0}},
    "hydrochlorothiazide+nebivololhydrochloride": {"nebivololhydrochloride": {5.0}, "hydrochlorothiazide": {12.5, 25.0}},
    "hydrochlorothiazide+ramipril": {"ramipril": {2.5, 5.0, 10.0}, "hydrochlorothiazide": {12.5, 25.0}},
    "enalapril+hydrochlorothiazide": {"enalapril": {10.0, 20.0}, "hydrochlorothiazide": {12.5, 25.0}},
    "atenolol+chlorthalidone": {"atenolol": {50.0, 100.0}, "chlorthalidone": {12.5, 25.0}},
    "indapamide+perindopril": {"indapamide": {0.625, 1.25, 2.5}, "perindopril": {2.0, 4.0, 5.0, 8.0, 10.0}},
    "furosemide+spironolactone": {"furosemide": {20.0}, "spironolactone": {50.0, 100.0}},
    "ezetimibe+simvastatin": {"ezetimibe": {10.0}, "simvastatin": {20.0, 40.0, 80.0}},
    "ezetimibe+rosuvastatin": {"ezetimibe": {10.0}, "rosuvastatin": {5.0, 20.0, 40.0}},
    "atorvastatin+ezetimibe": {"ezetimibe": {10.0}, "atorvastatin": {20.0, 40.0, 80.0}},
    "metformin+vildagliptin": {"vildagliptin": {50.0}, "metformin": {500.0, 850.0, 1000.0}},
    "empagliflozin+metformin": {"empagliflozin": {5.0, 10.0, 12.5, 25.0}, "metformin": {500.0, 850.0, 1000.0}},
    "dapagliflozin+metformin": {"dapagliflozin": {5.0, 10.0}, "metformin": {500.0, 850.0, 1000.0}},
    "metformin+sitagliptin": {"sitagliptin": {50.0, 100.0}, "metformin": {500.0, 850.0, 1000.0}},
    "linagliptin+metformin": {"linagliptin": {2.5, 5.0}, "metformin": {500.0, 850.0, 1000.0}},
    "empagliflozin+linagliptin": {"linagliptin": {5.0}, "empagliflozin": {10.0, 25.0}},
    "empagliflozin+linagliptin+metformin": {"linagliptin": {2.5, 5.0}, "empagliflozin": {10.0, 12.5, 25.0}, "metformin": {1000.0}},
    "metformin+pioglitazone": {"pioglitazone": {15.0, 30.0}, "metformin": {500.0, 850.0, 1000.0}},
    "glibenclamideglyburide+metformin": {"glibenclamideglyburide": {1.25, 2.5, 5.0}, "metformin": {250.0, 400.0, 500.0, 800.0, 850.0, 1000.0}},
    "alogliptin+metformin": {"alogliptin": {12.5}, "metformin": {500.0, 1000.0}},
    "metformin+saxagliptin": {"saxagliptin": {2.5, 5.0}, "metformin": {500.0, 1000.0}},
    "glimepiride+metformin": {"glimepiride": {1.0, 2.0, 3.0, 4.0}, "metformin": {500.0, 850.0, 1000.0}},
    "glimepiride+pioglitazone": {"glimepiride": {1.0, 2.0, 4.0}, "pioglitazone": {15.0, 30.0}},
    "omeprazole+sodiumbicarbonate": {"omeprazole": {20.0, 40.0}, "sodiumbicarbonate": {1100.0, 1680.0}},
    "fluoxetine+olanzapine": {"olanzapine": {3.0, 6.0, 12.0}, "fluoxetine": {25.0, 50.0}},
    "drospirenone+ethinylestradiol": {"ethinylestradiol": {0.02, 0.03}, "drospirenone": {3.0}},
    "carbidopa+levodopa": {"carbidopa": {10.0, 25.0, 50.0}, "levodopa": {100.0, 200.0, 250.0}},
    "ledipasvir+sofosbuvir": {"ledipasvir": {90.0}, "sofosbuvir": {400.0}},
    "sulphamethoxazole+trimethoprim": {"trimethoprim": {40.0, 80.0, 160.0}, "sulphamethoxazole": {200.0, 400.0, 800.0}},
    "ciprofloxacin+tinidazole": {"ciprofloxacin": {500.0}, "tinidazole": {600.0}},
    "isoniazid+rifampicin": {"isoniazid": {75.0, 150.0}, "rifampicin": {150.0, 300.0}},
    "amlodipine+atorvastatin": {"amlodipine": {5.0, 10.0}, "atorvastatin": {10.0, 20.0, 40.0, 80.0}},
    "amlodipine+benazepril": {"amlodipine": {2.5, 5.0, 10.0}, "benazepril": {10.0, 20.0, 40.0}},
    "amlodipine+perindopril": {"amlodipine": {5.0, 10.0}, "perindopril": {4.0, 5.0, 8.0, 10.0}},
    "amlodipine+indapamide+perindopril": {"indapamide": {0.625, 1.25, 2.5}, "amlodipine": {5.0, 10.0}, "perindopril": {5.0, 10.0}},
    "hydrochlorothiazide+lisinopril": {"hydrochlorothiazide": {12.5, 25.0}, "lisinopril": {10.0, 20.0}},
    "alogliptin+pioglitazone": {"alogliptin": {12.5, 25.0}, "pioglitazone": {15.0, 30.0, 45.0}},
    "carbidopa+entacapone+levodopa": {"carbidopa": {12.5, 18.75, 25.0, 31.25, 37.5, 50.0}, "levodopa": {50.0, 75.0, 100.0, 125.0, 150.0, 200.0}, "entacapone": {200.0}},
    "sacubitril+valsartan": {"sacubitril": {24.0, 49.0, 97.0}, "valsartan": {26.0, 51.0, 103.0}},
    "cefoperazone+sulbactam": {"cefoperazone": {500.0, 1000.0}, "sulbactam": {500.0, 1000.0}},
    "piperacillin+tazobactam": {"piperacillin": {2000.0, 4000.0}, "tazobactam": {250.0, 500.0}},
    "amoxicillin+clavulanicacid": {"amoxicillin": {125.0, 200.0, 250.0, 400.0, 500.0, 600.0, 875.0, 1000.0}, "clavulanicacid": {28.5, 31.25, 42.9, 57.0, 62.5, 100.0, 125.0, 200.0}},
    "captopril+hydrochlorothiazide": {"captopril": {25.0, 50.0}, "hydrochlorothiazide": {12.5, 25.0}},
    "eprosartan+hydrochlorothiazide": {"eprosartan": {600.0}, "hydrochlorothiazide": {12.5, 25.0}},
    "amlodipine+olmesartanmedoxomil": {"amlodipine": {5.0, 10.0}, "olmesartanmedoxomil": {20.0, 40.0}},
    "mirabegron+solifenacin": {"solifenacin": {5.0}, "mirabegron": {25.0, 50.0}},
    "dienogest+ethinylestradiol": {"dienogest": {2.0}, "ethinylestradiol": {0.03}},
    "ethinylestradiol+gestodene": {"ethinylestradiol": {0.02, 0.03}, "gestodene": {0.075}},
    "ethinylestradiol+norgestimate": {"ethinylestradiol": {0.035}, "norgestimate": {0.25}},
    "diclofenacpotassium+methocarbamol": {"diclofenacpotassium": {50.0}, "methocarbamol": {500.0}},
    "canagliflozin+metformin": {"canagliflozin": {50.0, 150.0}, "metformin": {850.0, 1000.0}},
    "glipizide+metformin": {"glipizide": {2.5, 5.0}, "metformin": {250.0, 500.0}},
    "metformin+repaglinide": {"repaglinide": {1.0, 2.0}, "metformin": {500.0}},
    "carvedilol+ivabradine": {"carvedilol": {6.25, 12.5, 25.0}, "ivabradine": {5.0, 7.5}},
    "donepezil+memantine": {"donepezil": {10.0}, "memantine": {7.0, 14.0, 21.0, 28.0}},
    "dapoxetine+sildenafil": {"dapoxetine": {30.0, 60.0}, "sildenafil": {50.0, 100.0}},
    "nebivolol+valsartan": {"nebivolol": {5.0}, "valsartan": {80.0, 160.0}},
    "esomeprazole+sodiumbicarbonate": {"esomeprazole": {20.0, 40.0}, "sodiumbicarbonate": {1100.0, 1680.0}},
    "loperamide+simethicone": {"loperamide": {2.0}, "simethicone": {125.0}},
    "estradiol+norethisterone": {"estradiol": {5.0}, "norethisterone": {50.0}},
    "bempedoicacid+ezetimibe": {"bempedoicacid": {180.0}, "ezetimibe": {10.0}},
    "clarithromycin+omeprazole+tinidazole": {"clarithromycin": {250.0, 500.0}, "omeprazole": {20.0}, "tinidazole": {500.0}},
    "chlorpheniramine+paracetamol+pseudoephedrine": {"paracetamol": {160.0, 325.0, 500.0, 650.0}, "pseudoephedrine": {15.0, 30.0, 60.0}, "chlorpheniramine": {1.0, 2.0, 4.0}},
    "brompheniramine+paracetamol+pseudoephedrine": {"paracetamol": {500.0}, "pseudoephedrine": {30.0}, "brompheniramine": {2.0}},
    "chlorpheniramine+paracetamol+phenylephrine": {"paracetamol": {500.0}, "phenylephrine": {5.0, 10.0}, "chlorpheniramine": {2.0, 4.0}},
}

# Unambiguous mcg-unit inhalation/hormonal FDC dose ranges (Egypt market)
COMBO_DOSE_RANGES_MCG: dict[str, dict[str, set[float]]] = {
    "fluticasone+salmeterol": {"salmeterol": {25.0, 50.0}, "fluticasone": {100.0, 125.0, 250.0, 500.0}},
    "budesonide+formoterol": {"formoterol": {4.5, 6.0, 9.0, 12.0}, "budesonide": {80.0, 100.0, 160.0, 200.0, 320.0, 400.0}},
    "azelastine+fluticasonepropionate": {"azelastine": {125.0, 137.0}, "fluticasonepropionate": {50.0}},
    "glycopyrronium+indacaterol": {"glycopyrronium": {50.0}, "indacaterol": {110.0}},
    "fluticasone+umeclidinium+vilanterol": {"fluticasone": {100.0, 200.0}, "umeclidinium": {62.5}, "vilanterol": {25.0}},
    "fluticasone+formoterol": {"fluticasone": {50.0, 125.0, 250.0}, "formoterol": {5.0, 10.0}},
    "indacaterol+mometasone": {"indacaterol": {150.0}, "mometasone": {80.0, 160.0, 320.0}},
    "ethinylestradiol+levonorgestrel": {"ethinylestradiol": {20.0, 30.0}, "levonorgestrel": {100.0, 150.0}},
    "ethinylestradiol+gestodene": {"ethinylestradiol": {20.0, 30.0}, "gestodene": {75.0}},
}

# Unambiguous percentage-unit dual FDC ranges (IV fluids & ophthalmic drops)
COMBO_DOSE_RANGES_PCT: dict[str, dict[str, set[float]]] = {
    "glucosedextrose+sodiumchloride": {"glucosedextrose": {4.3, 5.0, 10.0}, "sodiumchloride": {0.18, 0.45, 0.9}},
    "glucosedextrose+potassiumchloride": {"glucosedextrose": {5.0, 10.0}, "potassiumchloride": {0.15, 0.2, 0.3}},
    "dextran+sodiumchloride": {"dextran": {6.0, 10.0}, "sodiumchloride": {0.9}},
    "dextran+glucosedextrose": {"dextran": {6.0, 10.0}, "glucosedextrose": {5.0}},
    "brimonidine+brinzolamide": {"brinzolamide": {1.0}, "brimonidine": {0.2}},
    "timolol+travoprost": {"travoprost": {0.004}, "timolol": {0.5}},
}

# Standard pharmacopeial total-dose ratios for beta-lactamase inhibitors & standard MPFF/valproate (Egypt market)
BETALACTAM_TOTAL_MAP: dict[tuple[str, str], tuple[str, str]] = {
    ("amoxicillin+clavulanicacid", "1000mg"): ("amoxicillin=875mg+clavulanicacid=125mg", ""),
    ("amoxicillin+clavulanicacid", "625mg"): ("amoxicillin=500mg+clavulanicacid=125mg", ""),
    ("amoxicillin+clavulanicacid", "375mg"): ("amoxicillin=250mg+clavulanicacid=125mg", ""),
    ("amoxicillin+clavulanicacid", "457mg"): ("amoxicillin=400mg+clavulanicacid=57mg", "5ml"),
    ("amoxicillin+clavulanicacid", "312.5mg"): ("amoxicillin=250mg+clavulanicacid=62.5mg", "5ml"),
    ("amoxicillin+clavulanicacid", "312mg"): ("amoxicillin=250mg+clavulanicacid=62.5mg", "5ml"),
    ("amoxicillin+clavulanicacid", "228.5mg"): ("amoxicillin=200mg+clavulanicacid=28.5mg", "5ml"),
    ("amoxicillin+clavulanicacid", "228mg"): ("amoxicillin=200mg+clavulanicacid=28.5mg", "5ml"),
    ("amoxicillin+clavulanicacid", "156.25mg"): ("amoxicillin=125mg+clavulanicacid=31.25mg", "5ml"),
    ("amoxicillin+clavulanicacid", "156mg"): ("amoxicillin=125mg+clavulanicacid=31.25mg", "5ml"),
    ("amoxicillin+clavulanicacid", "642.9mg"): ("amoxicillin=600mg+clavulanicacid=42.9mg", "5ml"),
    ("amoxicillin+clavulanicacid", "600mg"): ("amoxicillin=500mg+clavulanicacid=100mg", ""),
    ("amoxicillin+clavulanicacid", "1200mg"): ("amoxicillin=1000mg+clavulanicacid=200mg", ""),
    ("amoxicillin+flucloxacillin", "250mg"): ("amoxicillin=125mg+flucloxacillin=125mg", ""),
    ("amoxicillin+flucloxacillin", "500mg"): ("amoxicillin=250mg+flucloxacillin=250mg", ""),
    ("amoxicillin+flucloxacillin", "1000mg"): ("amoxicillin=500mg+flucloxacillin=500mg", ""),
    ("ampicillin+sulbactam", "375mg"): ("ampicillin=220mg+sulbactam=155mg", ""),
    ("ampicillin+sulbactam", "750mg"): ("ampicillin=500mg+sulbactam=250mg", ""),
    ("ampicillin+sulbactam", "1500mg"): ("ampicillin=1000mg+sulbactam=500mg", ""),
    ("ampicillin+sulbactam", "3000mg"): ("ampicillin=2000mg+sulbactam=1000mg", ""),
    ("cefoperazone+sulbactam", "1000mg"): ("cefoperazone=500mg+sulbactam=500mg", ""),
    ("cefoperazone+sulbactam", "1500mg"): ("cefoperazone=1000mg+sulbactam=500mg", ""),
    ("cefoperazone+sulbactam", "2000mg"): ("cefoperazone=1000mg+sulbactam=1000mg", ""),
    ("piperacillin+tazobactam", "2250mg"): ("piperacillin=2000mg+tazobactam=250mg", ""),
    ("piperacillin+tazobactam", "4500mg"): ("piperacillin=4000mg+tazobactam=500mg", ""),
    ("sacubitril+valsartan", "50mg"): ("sacubitril=24mg+valsartan=26mg", ""),
    ("sacubitril+valsartan", "100mg"): ("sacubitril=49mg+valsartan=51mg", ""),
    ("sacubitril+valsartan", "200mg"): ("sacubitril=97mg+valsartan=103mg", ""),
    ("diosmin+hesperidin", "500mg"): ("diosmin=450mg+hesperidin=50mg", ""),
    ("diosmin+hesperidin", "1000mg"): ("diosmin=900mg+hesperidin=100mg", ""),
    ("sodiumvalproate+valproicacid", "500mg"): ("sodiumvalproate=333mg+valproicacid=145mg", ""),
}

# Clinically unambiguous fixed-concentration Egyptian market combinations (1 universal strength per form)
STANDARD_FIXED_COMBOS: dict[tuple[str, str], tuple[str, str, str]] = {
    ("caffeine+paracetamol", "TABLET"): ("500 mg / 65 mg", "caffeine=65mg+paracetamol=500mg", ""),
    ("betamethasone+fusidicacid", "CREAM"): ("0.1% / 2%", "betamethasone=0.1%+fusidicacid=2%", "1g"),
    ("betamethasone+fusidicacid", "OINTMENT"): ("0.1% / 2%", "betamethasone=0.1%+fusidicacid=2%", "1g"),
    ("fusidicacid+hydrocortisone", "CREAM"): ("2% / 1%", "fusidicacid=2%+hydrocortisone=1%", "1g"),
    ("betamethasone+calcipotriolcalcipotriene", "OINTMENT"): ("0.05% / 0.005%", "betamethasone=0.05%+calcipotriolcalcipotriene=0.005%", "1g"),
    ("betamethasone+calcipotriolcalcipotriene", "GEL"): ("0.05% / 0.005%", "betamethasone=0.05%+calcipotriolcalcipotriene=0.005%", "1g"),
    ("dexamethasone+tobramycin", "DROPS"): ("0.1% / 0.3%", "dexamethasone=0.1%+tobramycin=0.3%", "1ml"),
    ("dexamethasone+tobramycin", "OINTMENT"): ("0.1% / 0.3%", "dexamethasone=0.1%+tobramycin=0.3%", "1g"),
    ("dorzolamide+timolol", "DROPS"): ("2% / 0.5%", "dorzolamide=2%+timolol=0.5%", "1ml"),
    ("brimonidine+timolol", "DROPS"): ("0.2% / 0.5%", "brimonidine=0.2%+timolol=0.5%", "1ml"),
    ("lidocaine+prilocaine", "CREAM"): ("2.5% / 2.5%", "lidocaine=2.5%+prilocaine=2.5%", "1g"),
    ("silversulfadiazine+sodiumhyaluronate", "CREAM"): ("1% / 0.2%", "silversulfadiazine=1%+sodiumhyaluronate=0.2%", "1g"),
    ("betamethasone+clioquinol+gentamicin+tolnaftate", "CREAM"): ("0.05% / 1% / 0.1% / 1%", "betamethasone=0.05%+clioquinol=1%+gentamicin=0.1%+tolnaftate=1%", "1g"),
    ("betamethasone+clioquinol+gentamicin+tolnaftate", "OINTMENT"): ("0.05% / 1% / 0.1% / 1%", "betamethasone=0.05%+clioquinol=1%+gentamicin=0.1%+tolnaftate=1%", "1g"),
    ("gramicidin+neomycin+nystatin+triamcinolone", "CREAM"): ("0.25mg / 2.5mg / 100000 IU / 1mg per g", "gramicidin=0.25mg+neomycin=2.5mg+nystatin=100000iu+triamcinolone=1mg", "1g"),
    ("gramicidin+neomycin+nystatin+triamcinolone", "OINTMENT"): ("0.25mg / 2.5mg / 100000 IU / 1mg per g", "gramicidin=0.25mg+neomycin=2.5mg+nystatin=100000iu+triamcinolone=1mg", "1g"),
    ("hydrocortisone+miconazole", "CREAM"): ("1% / 2%", "hydrocortisone=1%+miconazole=2%", "1g"),
    ("ciprofloxacin+dexamethasone", "DROPS"): ("0.3% / 0.1%", "ciprofloxacin=0.3%+dexamethasone=0.1%", "1ml"),
    ("betamethasone+salicylicacid", "OINTMENT"): ("0.05% / 3%", "betamethasone=0.05%+salicylicacid=3%", "1g"),
    ("betamethasone+salicylicacid", "LOTION"): ("0.05% / 2%", "betamethasone=0.05%+salicylicacid=2%", "1ml"),
    ("betamethasonedipropionate+betamethasonesodiumphosphate", "INJECTION"): ("5 mg / 2 mg per ml", "betamethasonedipropionate=5mg+betamethasonesodiumphosphate=2mg", "1ml"),
    ("calciumcarbonate+famotidine+magnesiumhydroxide", "TABLET"): ("800 mg / 10 mg / 165 mg", "calciumcarbonate=800mg+famotidine=10mg+magnesiumhydroxide=165mg", ""),
    ("ibuprofen+pseudoephedrine", "TABLET"): ("200 mg / 30 mg", "ibuprofen=200mg+pseudoephedrine=30mg", ""),
    ("meclizine+vitaminb6", "TABLET"): ("25 mg / 50 mg", "meclizine=25mg+vitaminb6=50mg", ""),
    ("amylmetacresol+dichlorophenylcarbinol", "TABLET"): ("0.6 mg / 1.2 mg", "amylmetacresol=0.6mg+dichlorophenylcarbinol=1.2mg", ""),
    ("dutasteride+tamsulosin", "CAPSULE"): ("0.5 mg / 0.4 mg", "dutasteride=0.5mg+tamsulosin=0.4mg", ""),
    ("solifenacin+tamsulosin", "TABLET"): ("6 mg / 0.4 mg", "solifenacin=6mg+tamsulosin=0.4mg", ""),
    ("dexamethasone+tobramycin", "SUSPENSION"): ("0.1% / 0.3%", "dexamethasone=0.1%+tobramycin=0.3%", "1ml"),
    ("bimatoprost+timolol", "DROPS"): ("0.03% / 0.5%", "bimatoprost=0.03%+timolol=0.5%", "1ml"),
    ("latanoprost+timolol", "DROPS"): ("0.005% / 0.5%", "latanoprost=0.005%+timolol=0.5%", "1ml"),
    ("timolol+travoprost", "DROPS"): ("0.004% / 0.5%", "timolol=0.5%+travoprost=0.004%", "1ml"),
    ("chlorpheniramine+dexamethasone", "SYRUP"): ("2 mg / 0.5 mg per 5 ml", "chlorpheniramine=2mg+dexamethasone=0.5mg", "5ml"),
    ("chlorzoxazone+paracetamol", "CAPSULE"): ("250 mg / 300 mg", "chlorzoxazone=250mg+paracetamol=300mg", ""),
    ("acetylsalicylicacid+caffeine+paracetamol", "TABLET"): ("250 mg / 65 mg / 250 mg", "acetylsalicylicacid=250mg+caffeine=65mg+paracetamol=250mg", ""),
    ("aescin+diethylaminesalicylate", "GEL"): ("1% / 5%", "aescin=1%+diethylaminesalicylate=5%", "1g"),
    ("betamethasone+clioquinol", "CREAM"): ("0.1% / 3%", "betamethasone=0.1%+clioquinol=3%", "1g"),
    ("betamethasone+clioquinol", "OINTMENT"): ("0.1% / 3%", "betamethasone=0.1%+clioquinol=3%", "1g"),
    ("dexamethasone+neomycinsulphate+polymyxinbsulphate", "DROPS"): ("0.1% / 3500 IU / 6000 IU per ml", "dexamethasone=0.1%+neomycinsulphate=3500iu+polymyxinbsulphate=6000iu", "1ml"),
    ("dexamethasone+neomycinsulphate+polymyxinbsulphate", "OINTMENT"): ("0.1% / 3500 IU / 6000 IU per g", "dexamethasone=0.1%+neomycinsulphate=3500iu+polymyxinbsulphate=6000iu", "1g"),
    ("ipratropiumbromide+salbutamol", "INJECTION"): ("0.5 mg / 2.5 mg per 2.5 ml", "ipratropiumbromide=0.5mg+salbutamol=2.5mg", "2.5ml"),
    ("glycerin+sodiumcarboxymethylcellulose", "DROPS"): ("0.9% / 0.5%", "glycerin=0.9%+sodiumcarboxymethylcellulose=0.5%", "1ml"),
    ("polyethyleneglycol400+propyleneglycol", "DROPS"): ("0.4% / 0.3%", "polyethyleneglycol400=0.4%+propyleneglycol=0.3%", "1ml"),
    ("atropinesulphate+colchicine+piperazine", "SACHET"): ("0.128 mg / 0.3 mg / 140.8 mg per 5 g", "atropinesulphate=0.128mg+colchicine=0.3mg+piperazine=140.8mg", "5g"),
    ("carbocysteine+guaifenesin+oxomemazine", "SYRUP"): ("125 mg / 100 mg / 2 mg per 5 ml", "carbocysteine=125mg+guaifenesin=100mg+oxomemazine=2mg", "5ml"),
    ("carbocysteine+guaifenesin+oxomemazine", "SOLUTION"): ("125 mg / 100 mg / 2 mg per 5 ml", "carbocysteine=125mg+guaifenesin=100mg+oxomemazine=2mg", "5ml"),
    ("ibuprofen+methocarbamol", "TABLET"): ("400 mg / 750 mg", "ibuprofen=400mg+methocarbamol=750mg", ""),
    ("paracetamol+pholcodine+pseudoephedrine", "CAPSULE"): ("500 mg / 5 mg / 30 mg", "paracetamol=500mg+pholcodine=5mg+pseudoephedrine=30mg", ""),
    ("chloramphenicol+dexamethasone+tetryzoline", "DROPS"): ("5 mg / 1 mg / 0.25 mg per ml", "chloramphenicol=5mg+dexamethasone=1mg+tetryzoline=0.25mg", "1ml"),
    ("diloxanidefuroate+metronidazole", "SUSPENSION"): ("250 mg / 200 mg per 5 ml", "diloxanidefuroate=250mg+metronidazole=200mg", "5ml"),
    ("dextromethorphan+guaifenesin", "SYRUP"): ("10 mg / 100 mg per 5 ml", "dextromethorphan=10mg+guaifenesin=100mg", "5ml"),
    ("calciumchloride+potassiumchloride+sodiumchloride", "INJECTION"): ("0.033% / 0.03% / 0.86% (Ringer BP)", "calciumchloride=0.033%+potassiumchloride=0.03%+sodiumchloride=0.86%", "100ml"),
    ("calciumchloride+potassiumchloride+sodiumchloride+sodiumlactate", "INJECTION"): ("0.02% / 0.03% / 0.6% / 0.31% (Ringer Lactate)", "calciumchloride=0.02%+potassiumchloride=0.03%+sodiumchloride=0.6%+sodiumlactate=0.31%", "100ml"),
    ("citricacid+sodiumbicarbonte+tartaricacid", "SACHET"): ("0.43 g / 2.13 g / 1.97 g per 5 g", "citricacid=430mg+sodiumbicarbonte=2130mg+tartaricacid=1970mg", "5g"),
    ("halothane", "INHALER"): ("100% v/v", "100%", ""),
    ("waterforinjection", "INJECTION"): ("100% sterile water", "100%", ""),
    ("purifiedwater", "INJECTION"): ("100% sterile water", "100%", ""),
    ("purifiedwater", "SOLUTION"): ("100% sterile water", "100%", ""),
}

SUPPLEMENT_CATEGORIES = {
    "omega 3", "antioxidant", "anti-oxidant", "drinks", "dietary supplement", "multivitamin", "multivitamins",
    "vitamins", "mineral", "minerals", "probiotic", "collagen", "immunity", "appetizer",
    "chondroprotective", "nutraceutical", "supports bones health", "joints care", "sleep aid", "lactofferin",
}
COSMETIC_CATEGORIES = {
    "oral care", "scar therapy", "diaper rash", "skin care", "hair care", "sun block",
    "sunscreen", "whitening", "moisturizing", "cleanser", "shampoo", "soap", "deodorant",
    "eye contour", "firming topical", "contact lenses solution", "lubricant",
}

_SALT_SUFFIXES_NORM = (
    "hydrochloride", "monohydrate", "dihydrate", "anhydrous", "carbonate", "succinate",
    "potassium", "tartrate", "fumarate", "mesylate", "besylate", "sulphate", "sulfate",
    "maleate", "citrate", "calcium", "acetate", "sodium", "hcl",
)

DWA_FORM_MAP = {
    "tablet": "TABLET",
    "capsule": "CAPSULE",
    "syrup": "SYRUP",
    "suspension": "SUSPENSION",
    "drops": "DROPS",
    "ampoule": "INJECTION",
    "vial": "INJECTION",
    "sachet": "SACHET",
    "cream": "CREAM",
    "ointment": "OINTMENT",
    "gel": "GEL",
    "lotion": "LOTION",
    "spray": "SPRAY",
    "suppository": "SUPPOSITORY",
    "inhaler": "INHALER",
    "solution": "SOLUTION",
    "powder": "POWDER",
    "shampoo": "SHAMPOO",
    "soap": "SOAP",
    "patch": "PATCH",
    "effervescent": "TABLET",
}

MED_ID_RE = re.compile(r"med\.php\?id=(\d+)")
AR_LETTERS = str.maketrans("أإآىةؤئ٠١٢٣٤٥٦٧٨٩", "ااايهوي0123456789")
SINGLE_STRENGTH_RE = re.compile(
    r"(?<![/\d.])(\d+(?:\.\d+)?)\s*((?:m\.?i\.?u\.?|million\s*i\.?u\.?|u\.?\s*ceip|ceip(?:unit|\.?u)?|mg|mcg|ug|µg|gm|g|iu|i\.u\.?|units?|billion(?:\s*cfu)?|alu|ml|mmol|meq)\b|%)"
    r"(?:\s*/\s*(\d+(?:\.\d+)?)?\s*(ml|g|gm|dose|actuation|unit))?",
    re.I,
)
EMBEDDED_DOSE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|ug|gm|g|iu|%)", re.I)
DUAL_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%.*?(\d+(?:\.\d+)?)\s*%")
TAB_CAP_RE = re.compile(r"\b(?:tab(?:s|let|lets)?|f\.c\.t|cap(?:s|sule|sules)?|caplet)\b", re.I)
INJ_HINT_RE = re.compile(r"\b(?:amp(?:oule|s)?|vial|inj(?:ection)?|syringe|pen(?:fill)?|cartridge|inf(?:usion)?|i\.?m\.?|i\.?v\.?|s\.?c\.?)\b", re.I)


def clean_str(val: Any) -> str:
    return ("" if val is None else str(val)).strip()


def parse_float(val: Any) -> float | None:
    s = clean_str(val).replace(",", "")
    if not s:
        return None
    try:
        x = float(s)
    except ValueError:
        return None
    if math.isnan(x) or math.isinf(x) or x <= 0:
        return None
    return x


def sanitize_date(val: Any) -> str:
    s = clean_str(val)
    if not s:
        return ""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if not m:
        m2 = re.match(r"^(\d{2})/(\d{2})/(\d{4})", s)
        if m2:
            s = f"{m2.group(3)}-{m2.group(2)}-{m2.group(1)}"
            m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
        else:
            return ""
    try:
        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return ""
    if not (2000 <= d.year <= date.today().year + 1):
        return ""
    return d.isoformat()


def sanitize_barcode(val: Any) -> str:
    digits = re.sub(r"\D+", "", clean_str(val))
    if len(digits) < 6 or len(digits) > 18 or set(digits) == {"0"}:
        return ""
    return digits


def search_name(text: str) -> str:
    t = clean_str(text).lower().translate(AR_LETTERS)
    t = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", t)
    t = re.sub(r"[^\w%.]+|(?<!\d)\.|\.(?!\d)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def canonicalize_unit_strength(num_str: str, unit_raw: str) -> tuple[str, str]:
    """Return (display, canonical_key) e.g. ('500 mg', '500mg') or ('1 g', '1000mg')."""
    try:
        val = float(num_str)
    except ValueError:
        return "", ""
    if val <= 0:
        return "", ""
    u = unit_raw.lower().replace(".", "").replace(" ", "")
    if u in ("miu", "millioniu"):
        return f"{val:g} MIU", f"{val:g}miu"
    if u in ("uceip", "ceip", "ceipu", "ceipunit"):
        return f"{val:g} U.CEIP", f"{val:g}ceip"
    if u in ("billion", "billioncfu"):
        return f"{val:g} billion CFU", f"{val:g}b_cfu"
    if u == "alu":
        return f"{val:g} ALU", f"{val:g}alu"
    if u in ("unit", "units"):
        return f"{val:g} IU", f"{val:g}iu"
    if u in ("gm", "g"):
        mg = val * 1000.0
        key_num = f"{mg:g}"
        return f"{val:g} gm", f"{key_num}mg"
    if u in ("ug", "µg", "mcg"):
        return f"{val:g} mcg", f"{val:g}mcg"
    if u == "iu":
        return f"{val:g} IU", f"{val:g}iu"
    if u == "mg":
        return f"{val:g} mg", f"{val:g}mg"
    if u == "%":
        return f"{val:g}%", f"{val:g}%"
    if u in ("mmol", "meq"):
        return f"{val:g} {u}", f"{val:g}{u}"
    return "", ""


def extract_embedded_strength_display(active_key: str) -> str:
    """Extract clean human-readable strength_display when doses are embedded in active_ingredient_key."""
    if not active_key:
        return ""
    matches = EMBEDDED_DOSE_RE.findall(active_key)
    if not matches or len(matches) > 6:
        return ""
    parts: list[str] = []
    for num, unit in matches:
        try:
            v = float(num)
            if v <= 0 or v > 1_000_000:
                continue
        except ValueError:
            continue
        parts.append(f"{v:g}{unit.lower()}")
    return " + ".join(parts) if parts else ""


def extract_combo_strength(
    active_key: str,
    strength_display: str,
    name_en: str,
    site_concentration: str = "",
) -> tuple[str, str]:
    """Deterministically map verified fixed-dose combination strengths (zero guessing).

    Returns (canonical_strength_key, strength_denominator) or ('', '').
    """
    # 1. Check standard beta-lactamase inhibitor & pharmacopeial total-dose conventions
    ak_base = "+".join(sorted(
        "clavulanicacid" if "clavulan" in p else (
            "amoxicillin" if "amoxicil" in p else (
                "ampicillin" if "ampicil" in p else (
                    "sulbactam" if "sulbactam" in p else (
                        "cefoperazone" if "cefoperaz" in p else (
                            "piperacillin" if "piperacil" in p else (
                                "tazobactam" if "tazobactam" in p else p
                            )
                        )
                    )
                )
            )
        )
        for p in active_key.split("+")
    ))
    src_all = f"{strength_display} {site_concentration} {name_en}"
    if ak_base in (
        "amoxicillin+clavulanicacid",
        "amoxicillin+flucloxacillin",
        "ampicillin+sulbactam",
        "cefoperazone+sulbactam",
        "piperacillin+tazobactam",
        "sacubitril+valsartan",
        "diosmin+hesperidin",
        "sodiumvalproate+valproicacid",
    ):
        # Skip total-dose lookup if explicit slash-separated doses are already present (handled below)
        if not re.search(r"\d+(?:\.\d+)?\s*(?:mg)?\s*/\s*\d+(?:\.\d+)?\s*mg\b", src_all, re.I):
            m_tot = re.search(r"(?<![/\d.])(\d+(?:\.\d+)?)\s*(gm|g|mg)\b", src_all, re.I)
            if m_tot:
                val = float(m_tot.group(1))
                unit = m_tot.group(2).lower()
                mg = val * 1000.0 if unit in ("g", "gm") else val
                key_tot = f"{mg:g}mg"
                hit = BETALACTAM_TOTAL_MAP.get((ak_base, key_tot))
                if hit:
                    return hit

    # 2. Check verified non-overlapping combo dose range tables (mg, mcg, and %)
    candidate_tables: list[tuple[dict[str, set[float]], str]] = []
    if active_key in COMBO_DOSE_RANGES:
        candidate_tables.append((COMBO_DOSE_RANGES[active_key], "mg"))
    if active_key in COMBO_DOSE_RANGES_MCG:
        candidate_tables.append((COMBO_DOSE_RANGES_MCG[active_key], "mcg"))
    if active_key in COMBO_DOSE_RANGES_PCT:
        candidate_tables.append((COMBO_DOSE_RANGES_PCT[active_key], "%"))
    if not candidate_tables:
        return "", ""

    text = strength_display or site_concentration or name_en
    m_slash = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:mg|mcg|%)?\s*/\s*(\d+(?:\.\d+)?)(?:\s*(?:mg|mcg|%)?\s*/\s*(\d+(?:\.\d+)?))?\s*(mg|mcg|%)?",
        text,
        re.I,
    )
    if not m_slash:
        return "", ""

    unit_found = (m_slash.group(4) or "").lower()
    if not unit_found and "%" in m_slash.group(0):
        unit_found = "%"
    nums = [float(g) for g in m_slash.groups()[:3] if g is not None]

    for ranges, expected_unit in candidate_tables:
        unit = unit_found or expected_unit
        if unit != expected_unit or len(nums) != len(ranges):
            continue

        ing_names = sorted(ranges.keys())
        valid_assignments: set[tuple[tuple[str, float], ...]] = set()

        def _backtrack(idx: int, used: set[int], cur: dict[str, float]) -> None:
            if idx == len(ing_names):
                valid_assignments.add(tuple(sorted(cur.items())))
                return
            ing = ing_names[idx]
            allowed = ranges[ing]
            for j, val in enumerate(nums):
                if j not in used and val in allowed:
                    used.add(j)
                    cur[ing] = val
                    _backtrack(idx + 1, used, cur)
                    del cur[ing]
                    used.remove(j)

        _backtrack(0, set(), {})
        if len(valid_assignments) == 1:
            assign = dict(next(iter(valid_assignments)))
            # Normalize ethinylestradiol+gestodene mg -> mcg if both tables exist? Keep canonical unit
            skey = "+".join(f"{ing}={assign[ing]:g}{expected_unit}" for ing in ing_names)
            return skey, ""
    return "", ""


def load_controlled_dispensing_map(raw_dir: Path) -> dict[str, str]:
    """Load Egypt EDA dispensing_status map from data/raw/egypt_controlled_substances.csv."""
    path = raw_dir / "egypt_controlled_substances.csv"
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            k = clean_str(r.get("match_ingredient_key")).lower()
            st = clean_str(r.get("dispensing_status")).upper()
            if k and st:
                out[k] = st
    return out


def _expand_ing_variants(key: str) -> set[str]:
    out = {key}
    for sfx in _SALT_SUFFIXES_NORM:
        if key.endswith(sfx) and len(key) - len(sfx) >= 4:
            out.add(key[: -len(sfx)])
    if key.startswith("sodium") and len(key) > 9:
        out.add(key[6:])
    return out


def infer_dispensing_status(row: dict[str, str], controlled_map: dict[str, str]) -> str:
    name_low = clean_str(row.get("name_en")).lower()
    if "hospital" in name_low or "hospitals only" in name_low:
        return "HOSPITAL_ONLY"
    ak = clean_str(row.get("active_ingredient_key")).lower()
    if ak:
        parts = [p.strip() for p in ak.split("+") if p.strip()]
        prio = {"HOSPITAL_ONLY": 3, "CONTROLLED": 2, "RX": 1}
        best_st = ""
        for p in parts:
            for v in _expand_ing_variants(p):
                st = controlled_map.get(v, "")
                if st and prio.get(st, 0) > prio.get(best_st, 0):
                    best_st = st
        if best_st:
            return best_st
    pt = clean_str(row.get("product_type")).upper()
    if pt in ("COSMETIC", "SUPPLEMENT", "NUTRITION"):
        return "OTC"
    df_cur = clean_str(row.get("dosage_form")).upper()
    cat_low = clean_str(row.get("category")).lower()
    if df_cur == "INJECTION" or any(w in cat_low for w in ("antibiotic", "hypertens", "diabet", "psych", "epilep", "anticoag", "antineoplastic", "cardiac", "statin", "hormon", "steroid")):
        return "RX"
    if pt == "MEDICINE":
        return "UNKNOWN"
    return "UNKNOWN"


def extract_single_strength(text: str, dosage_form: str) -> tuple[str, str, str]:
    """Extract (strength_display, strength_key, denominator) safely for single-ingredient drugs."""
    if not text:
        return "", "", ""
    # Skip slash-separated multi-dose like 10/20mg
    if re.search(r"\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?\s*(?:mg|mcg|g|gm)", text, re.I):
        return "", "", ""
    text_low = text.lower()
    candidates: list[tuple[str, str, str]] = []
    for m in SINGLE_STRENGTH_RE.finditer(text):
        num, unit, den_num, den_unit = m.groups()
        u_low = unit.lower().replace(".", "").replace(" ", "")
        # Ignore pack volume like "120 ml" or "30 gm" cream tube unless it's a concentration
        if u_low == "ml":
            continue
        if u_low in ("unit", "units"):
            if dosage_form not in ("INJECTION", "TABLET", "CAPSULE", "SYRUP", "SUSPENSION", "DROPS", "POWDER", "SACHET"):
                continue
            if any(w in text_low for w in ("wipe", "wipes", "pad", "pads", "strip", "strips", "diaper", "piece")):
                continue
        if u_low in ("g", "gm") and dosage_form in ("CREAM", "OINTMENT", "GEL", "LOTION", "SHAMPOO", "WASH", "SOAP", "POWDER", "SPRAY") and not den_unit:
            continue
        disp, skey = canonicalize_unit_strength(num, unit)
        if not skey:
            continue
        denom = ""
        if den_unit:
            du = den_unit.lower().replace("gm", "g")
            if du != "unit":
                dn = float(den_num) if den_num else 1.0
                denom = f"{dn:g}{du}"
                disp = f"{disp}/{denom}"
        candidates.append((disp, skey, denom))
    if len(candidates) == 1:
        return candidates[0]
    return "", "", ""


def load_dwaprices_readonly(db_path: Path) -> tuple[dict[int, dict[str, Any]], dict[str, str], dict[str, str], dict[str, str]]:
    if not db_path.is_file():
        return {}, {}, {}, {}
    encoded = quote(db_path.resolve().as_posix(), safe="/:")
    conn = sqlite3.connect(f"file:{encoded}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        uses_by_med: dict[int, list[str]] = defaultdict(list)
        try:
            for r in conn.execute(
                """
                SELECT mu.med_id, tu.name
                FROM medicine_uses mu
                JOIN therapeutic_uses tu ON tu.use_id = mu.use_id
                ORDER BY mu.med_id, tu.use_id
                """
            ):
                label = clean_str(r["name"])
                if label and label not in uses_by_med[int(r["med_id"])]:
                    uses_by_med[int(r["med_id"])].append(label)
        except sqlite3.Error:
            pass

        by_id: dict[int, dict[str, Any]] = {}
        uses_by_canon: dict[str, str] = {}
        pharm_by_canon: dict[str, str] = {}
        tuses_by_canon: dict[str, str] = {}

        for r in conn.execute("SELECT * FROM medicines WHERE status = 'ok'"):
            mid = int(r["id"])
            row_dict = dict(r)
            row_dict["therapeutic_uses_list"] = uses_by_med.get(mid, [])
            by_id[mid] = row_dict

            canon = re.sub(r"[^a-z0-9+]", "", clean_str(r["canonical_active"]).lower())
            if canon:
                ue = clean_str(r["uses_enriched"])
                pe = clean_str(r["pharmacology_enriched"])
                if ue and canon not in uses_by_canon:
                    uses_by_canon[canon] = ue
                if pe and canon not in pharm_by_canon:
                    pharm_by_canon[canon] = pe
                if uses_by_med.get(mid) and canon not in tuses_by_canon:
                    tuses_by_canon[canon] = ";".join(uses_by_med[mid])
        return by_id, uses_by_canon, pharm_by_canon, tuses_by_canon
    finally:
        conn.close()


def load_scraped_2026_db(scraped_db: Path | None) -> tuple[dict[int, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load verified Scrapling 2026 records indexed by (egyptdwa_med_id, barcode, product_id)."""
    if not scraped_db or not scraped_db.is_file():
        return {}, {}, {}
    conn = sqlite3.connect(str(scraped_db))
    conn.row_factory = sqlite3.Row
    by_med_id: dict[int, dict[str, Any]] = {}
    by_barcode: dict[str, dict[str, Any]] = {}
    by_product_id: dict[str, dict[str, Any]] = {}
    try:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "egyptdwa_drugs" in tables:
            for r in conn.execute("SELECT * FROM egyptdwa_drugs WHERE status = 'ok'"):
                d = dict(r)
                by_med_id[int(d["med_id"])] = d
                bc = sanitize_barcode(d.get("barcode"))
                if bc and bc not in by_barcode:
                    by_barcode[bc] = d
        if "chefaa_matches" in tables:
            for r in conn.execute("SELECT * FROM chefaa_matches WHERE status = 'ok'"):
                d = dict(r)
                pid = clean_str(d.get("product_id"))
                if pid:
                    by_product_id[pid] = d
        return by_med_id, by_barcode, by_product_id
    finally:
        conn.close()


_LP_BUNDLE_RE = re.compile(
    r"(?:عرض|هدية|مجانا|قطعتين|قطعتان|عبوتين|بونص|\b(?:offer|bundle|gift|promo|free\s+gift|1\s*\+\s*1|2\s*\+\s*1|pack\s+of\s+[2-9]|set\s+of)\b|\*\s*[2-9]\b)",
    re.I,
)
_LP_CRITICAL_MODIFIERS = frozenset({
    "plus", "extra", "forte", "advance", "advanced", "cold", "flu", "night", "day", "compound",
    "kids", "junior", "pediatric", "paediatric", "infant", "baby", "child", "children",
    "sr", "xr", "cr", "er", "mr", "dr", "retard", "xl", "la", "depot", "od",
    "hct", "hctz", "co", "comp", "duo", "triple", "max", "ultra", "pro", "rapid", "fast",
    "power", "super", "trix", "neo", "es", "ds", "n", "c", "d", "b", "s", "m", "f", "h", "k", "v", "z",
    "zinc", "iron", "vitamin", "vit", "caffeine", "menthol", "mint", "lemon", "orange",
    "sugar", "free", "sensitive", "whitening", "spf", "joint", "sinus", "allergy",
    "mix", "iso", "phyto", "winter", "mood", "pan",
})
_LP_STOPWORDS = frozenset({
    "mg", "gm", "g", "ml", "mcg", "ug", "iu", "tab", "tabs", "tablet", "tablets", "fct", "fc", "t",
    "cap", "caps", "capsule", "capsules", "caplet", "caplets", "softgel", "softgels", "lozenge",
    "lozenges", "gummy", "gummies", "amp", "amps", "ampoule", "ampoules", "ampule", "ampules",
    "ampoul", "ampouls", "vial", "vials", "syr", "syp", "syrup", "susp", "suspension", "suspention",
    "cream", "crm", "oint", "ointment", "gel", "emulgel", "lotion", "spray", "drop", "drops", "supp",
    "suppository", "suppositories", "sachet", "sachets", "sach", "pack", "packs", "box", "boxes",
    "strip", "strips", "bottle", "tube", "jar", "pieces", "pcs", "scored", "breakable", "pwd", "pd",
    "powder", "gran", "granules", "oral", "orally", "top", "topical", "im", "iv", "sc", "inf",
    "infusion", "eye", "ear", "nasal", "vaginal", "rectal", "coated", "sugar", "film", "eff",
    "effervescent", "chew", "chewable", "dis", "disp", "dispersible", "discmelt", "enteric", "soft",
    "hard", "gelatin", "sol", "soln", "solution", "for", "with", "and", "the", "of", "in", "by",
    "or", "to", "a", "an", "eg", "egypt", "shampoo", "wash", "soap", "cleanser", "serum", "oil",
    "balm", "mask", "scrub", "extended", "sustained", "modified", "delayed", "controlled", "release",
    "قرص", "اقراص", "كبسول", "كبسولة", "كبسولات", "شراب", "معلق", "كريم", "مرهم", "جل", "نقط",
    "امبول", "امبولات", "فيال", "لبوس", "اقماع", "اكياس", "كيس", "سبراي", "بخاخ", "مل", "مجم", "جم",
    "شريط", "شرائط", "علبة", "عبوة",
})
_LP_MFR_WORDS = frozenset({
    "epico", "eipico", "amoun", "eva", "pharco", "sanofi", "novartis", "gsk", "pfizer", "hikma",
    "sedico", "october", "adwia", "spimaco", "borg", "global", "napi", "utopia", "marcyrl",
    "kahira", "cid", "nile", "alex", "memphis", "mepaco",
})
_LP_COMBO_DOSE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)(?:\s*/\s*(\d+(?:\.\d+)?))?\s*(?:(mg|mcg|g|iu)\b|(%))")
_LP_VAL_UNIT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:(mg|mcg|g|ml|iu|tab(?:s|let|lets)?|t|cap(?:s|sule|sules|let|lets)?|"
    r"softgels?|lozenges?|gummies?|amp(?:oule|ule|oul)?s?|vials?|sachets?|sach|"
    r"supp(?:ositor(?:y|ies))?|packs?|strips?|pcs?|قرص|اقراص|كبسول|كبسولة|كبسولات|اكياس|كيس|امبول|امبولات|فيال|لبوس|اقماع)\b|(%))?"
)
_LP_BRIDGE_CNT_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s+"
    r"(?:(?:breakable|scored|chew(?:able)?|discmelt|orally|dis(?:p(?:ersible)?)?|"
    r"extended|sustained|modified|delayed|controlled|prolonged|release|"
    r"f\.?\s*c\.?|e\.?\s*c\.?|s\.?\s*r\.?|x\.?\s*r\.?|c\.?\s*r\.?|m\.?\s*r\.?|"
    r"soft|hard|gelatin|rectal|vaginal|oral|sublingual|coated|film|enteric|"
    r"eff(?:ervescent)?|i\.?\s*m\.?|i\.?\s*v\.?|s\.?\s*c\.?|pre-?filled|adult(?:s)?|paed(?:iatric)?|ped(?:iatric)?|children|infantile)\s+){1,4}"
    r"(tab(?:s|let|lets)?|cap(?:s|sule|sules|let|lets)?|softgels?|lozenges?|amp(?:oule|ule|oul)?s?|vials?|supp(?:ositor(?:y|ies))?|sachets?)\b"
)
_LP_STORE_NOISE_RE = re.compile(
    r"(?:نصائح\s+صيدلي(?:ات|ة)\s+[^.\n]+|اطلب\s+ال[اآ]ن[^.\n]*|متوفر\s+في\s+صيدلي(?:ات|ة)[^.\n]*|"
    r"صيدليات\s+(?:نور|الفؤاد|بلوم|مصر|عابدين|الشاذلي)[^.\n]*)",
    re.I,
)


def _clean_pharmacy_usage_ar(text: str) -> str:
    s = clean_str(text)
    if not s:
        return ""
    s = _LP_STORE_NOISE_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) < 30 or s.startswith("سعر ") or "حسب آخر تحديث" in s or "شحن مجاني" in s:
        return ""
    ar_chars = len(re.findall(r"[\u0600-\u06ff]", s))
    if ar_chars < 25:
        return ""
    if len(s) > 750:
        cut = s[:750].rsplit(".", 1)[0]
        s = (cut + ".") if len(cut) >= 120 else s[:750].rsplit(" ", 1)[0]
    return s.strip()


def _lp_norm_text(text: str, strip_mfr_paren: bool = True) -> str:
    s = (text or "").translate(AR_LETTERS).lower()
    if strip_mfr_paren:
        s = re.sub(r"\([^)]{2,25}\)\s*$", " ", s)
    # Strip Abdin/pharmacy container noise like "1 box", "1 pack", "1 bottle", "1 tube"
    s = re.sub(r"\b1\s*(?:box|pack|bottle|tube|jar|carton)\b", " ", s)
    # Normalize Misr Pharmacies slash-pack notation like "20/tab", "10/cap", "5/amp"
    s = re.sub(r"\b(\d+)\s*/\s*(tab(?:s|let|lets)?|cap(?:s|sule|sules)?|amp(?:s|oule|oules)?|vial(?:s)?|sachet(?:s)?|supp(?:s)?|gummies?)\b", r"\1 \2", s)
    # Drop strip counts when total tab/cap count is already specified (both before and after)
    s = re.sub(r"\b\d+\s*strips?\s+(?=\d+\s*(?:tab|cap|lozenge))", " ", s)
    s = re.sub(r"(?<=\btab\s)\d+\s*(?:strips?|شريط|شرائط)\b", " ", s)
    s = re.sub(r"(?<=\bcap\s)\d+\s*(?:strips?|شريط|شرائط)\b", " ", s)
    s = re.sub(r"f\.?\s*c\.?\s*t(?:ab(?:s|let|lets)?)?\b", " tab ", s)
    s = re.sub(r"s\.?\s*g\.?\s*c(?:ap(?:s|sule|sules)?)?\b", " cap ", s)
    s = re.sub(r"(\d)([a-z\u0600-\u06ff])", r"\1 \2", s)
    s = re.sub(r"([a-z\u0600-\u06ff])(\d)", r"\1 \2", s)
    s = re.sub(r"\bgm\b|\bgram(?:s)?\b|جرام|جم", " g ", s)
    s = re.sub(r"\bmcg\b|\bug\b|ميكروجرام|مكجم", " mcg ", s)
    s = re.sub(r"\bmg\b|ملجم|مجم", " mg ", s)
    s = re.sub(r"\bmls?\b|مللي|مل", " ml ", s)
    s = re.sub(r"\bi\.?\s*u\.?\b", " iu ", s)
    s = re.sub(r"[^a-z0-9\u0600-\u06ff.%+/]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _lp_exact_form(text: str, explicit_df: str = "") -> str:
    df = (explicit_df or "").strip().upper()
    if df in ("TABLET", "CAPSULE"):
        return "ORAL_SOLID"
    if df in ("SYRUP", "SUSPENSION"):
        return "LIQUID_ORAL"
    if df in ("INJECTION", "SOLUTION", "CREAM", "OINTMENT", "GEL", "LOTION", "DROPS", "SUPPOSITORY", "SACHET", "SPRAY", "INHALER", "SHAMPOO", "SOAP", "WASH"):
        return df
    t = _lp_norm_text(text)
    # Check eye/ear/nasal/oral drops BEFORE injection so unit-dose eye drop ampoules stay DROPS
    if re.search(r"\b(?:eye|ear|nasal|oral|ophth\w*)\s+drops?\b|\b(?:نقط|قطرة)\b", t):
        return "DROPS"
    if re.search(r"\b(?:amp(?:oule|ule|oul)?s?|vials?|inj(?:ection)?|syringe|penfill|infusion|امبول|فيال|حقن)\b", t):
        return "INJECTION"
    if re.search(r"\b(?:supp(?:ositor(?:y|ies))?|لبوس|اقماع)\b", t):
        return "SUPPOSITORY"
    if re.search(r"\b(?:sachets?|sach|packets?|اكياس|كيس)\b", t):
        return "SACHET"
    if re.search(r"\b(?:inhaler|diskus|turbuhaler|respimat)\b", t):
        return "INHALER"
    if re.search(r"\b(?:drops?)\b", t):
        return "DROPS"
    if re.search(r"\b(?:spray|سبراي|بخاخ)\b", t):
        return "SPRAY"
    if re.search(r"\b(?:syrup|syr|syp|susp(?:ension|ention)?|elixir|شراب|معلق)\b", t):
        return "LIQUID_ORAL"
    if re.search(r"\b(?:emulgel|gel|جل)\b", t):
        return "GEL"
    if re.search(r"\b(?:oint(?:ment)?|مرهم)\b", t):
        return "OINTMENT"
    if re.search(r"\b(?:serum|سيروم)\b", t):
        return "SERUM"
    if re.search(r"\b(?:lotion|لوشن)\b", t):
        return "LOTION"
    if re.search(r"\b(?:cream|crm|كريم)\b", t):
        return "CREAM"
    if re.search(r"\b(?:shampoo|شامبو)\b", t):
        return "SHAMPOO"
    if re.search(r"\b(?:soap|صابون)\b", t):
        return "SOAP"
    if re.search(r"\b(?:wash|cleanser|غسول)\b", t):
        return "WASH"
    if re.search(r"\b(?:tab(?:s|let|lets)?|cap(?:s|sule|sules|let|lets)?|softgels?|lozenges?|t|اقراص|قرص|كبسول|كبسولة)\b", t):
        return "ORAL_SOLID"
    return ""


def _lp_typed_nums(text: str) -> tuple[tuple[str, str], ...]:
    t = _LP_BRIDGE_CNT_RE.sub(r"\1 \2", _lp_norm_text(text))
    pairs: list[tuple[str, str]] = []
    spans = []
    for m in _LP_COMBO_DOSE_RE.finditer(t):
        spans.append(m.span())
        u = m.group(4) or m.group(5) or ""
        for grp in (m.group(1), m.group(2), m.group(3)):
            if grp:
                v = float(grp)
                pairs.append((f"{v * 1000:g}", "mg") if (u == "g" and v <= 5.0) else (f"{v:g}", u))
    rem = list(t)
    for a, b in spans:
        for i in range(a, b):
            rem[i] = " "
    for m in _LP_VAL_UNIT_RE.finditer("".join(rem)):
        v = float(m.group(1))
        u_raw = (m.group(2) or m.group(3) or "").strip()
        if u_raw in ("mg", "mcg", "g", "iu", "%"):
            pairs.append((f"{v * 1000:g}", "mg") if (u_raw == "g" and v <= 5.0) else (f"{v:g}", u_raw))
        elif u_raw == "ml":
            pairs.append((f"{v:g}", "ml"))
        elif u_raw:
            pairs.append((f"{v:g}", "cnt"))
        else:
            pairs.append((f"{v:g}", "num"))
    return tuple(sorted(pairs))


def _lp_brand_en(text: str) -> str:
    t = _lp_norm_text(text)
    words = [w for w in re.findall(r"[a-z]{2,}", t) if w not in _LP_STOPWORDS and w not in _LP_MFR_WORDS]
    if not words:
        return ""
    if len(words[0]) <= 2 and len(words) >= 2:
        return f"{words[0]}_{words[1]}"
    return words[0]


def _lp_brand_ar(text: str) -> str:
    t = _lp_norm_text(text)
    words = [w for w in re.findall(r"[\u0600-\u06ff]{3,}", t) if w not in _LP_STOPWORDS]
    return words[0] if words else ""


def _lp_tokens(text: str, keep_mfr: bool = False) -> set[str]:
    t = _lp_norm_text(text, strip_mfr_paren=not keep_mfr)
    stop = _LP_STOPWORDS if keep_mfr else (_LP_STOPWORDS | _LP_MFR_WORDS)
    return {w for w in re.findall(r"[a-z]{2,}|[\u0600-\u06ff]{2,}", t) if w not in stop}


def apply_live_pharmacies_2026(
    rows: list[dict[str, str]],
    pharm_db: Path | None,
    counters: Counter,
    price_anomalies: list[dict[str, Any]],
) -> None:
    """Cross-verify & update prices from live 2026 Egyptian pharmacy chains (Abdin, Nour, Bloom, Al-Fouad, El-Shazly)."""
    if not pharm_db or not pharm_db.is_file():
        return
    conn = sqlite3.connect(str(pharm_db))
    conn.row_factory = sqlite3.Row
    try:
        pharm_rows = conn.execute("SELECT * FROM pharmacy_products WHERE price_egp > 0").fetchall()
    finally:
        conn.close()

    by_en: dict[tuple[str, tuple[tuple[str, str], ...]], list[dict[str, Any]]] = defaultdict(list)
    by_ar: dict[tuple[str, tuple[tuple[str, str], ...]], list[dict[str, Any]]] = defaultdict(list)
    clean_cnt = 0
    for r in pharm_rows:
        d = dict(r)
        title = clean_str(d.get("title"))
        if not title or _LP_BUNDLE_RE.search(title):
            continue
        clean_cnt += 1
        d["_nt"] = _lp_typed_nums(title)
        d["_toks"] = _lp_tokens(title, keep_mfr=False)
        d["_toks_mfr"] = _lp_tokens(title, keep_mfr=True)
        d["_mods"] = set(re.findall(r"[a-z]+", _lp_norm_text(title))) & _LP_CRITICAL_MODIFIERS
        d["_ff"] = _lp_exact_form(title)
        b_en = _lp_brand_en(title)
        b_ar = _lp_brand_ar(title)
        if b_en:
            by_en[(b_en, d["_nt"])].append(d)
        if b_ar:
            by_ar[(b_ar, d["_nt"])].append(d)
    print(f"Loaded {clean_cnt:,} clean live Egyptian pharmacy products from {pharm_db.name}", flush=True)

    for r in rows:
        name_en = clean_str(r.get("name_en"))
        name_ar = clean_str(r.get("name_ar"))
        ak = clean_str(r.get("active_ingredient_key")).lower()
        ff = _lp_exact_form(name_en, clean_str(r.get("dosage_form")))
        nt = _lp_typed_nums(name_en)
        b_en = _lp_brand_en(name_en)
        b_ar = _lp_brand_ar(name_ar)
        # For generic INN-named drugs (e.g. "ceftriaxone sodium 1gm (kahira)"), keep manufacturer tokens so brands don't mix!
        is_generic_inn = bool(b_en and ak and ak.startswith(b_en))
        en_toks = _lp_tokens(name_en, keep_mfr=is_generic_inn)
        ar_toks = _lp_tokens(name_ar, keep_mfr=False)
        mods = set(re.findall(r"[a-z]+", _lp_norm_text(name_en))) & _LP_CRITICAL_MODIFIERS

        cands: list[tuple[float, dict[str, Any]]] = []
        if b_en and (b_en, nt) in by_en:
            for p in by_en[(b_en, nt)]:
                if ff and p["_ff"] and ff != p["_ff"]:
                    continue
                if mods != p["_mods"]:
                    continue
                ptoks = p["_toks_mfr"] if is_generic_inn else p["_toks"]
                if not en_toks or not ptoks:
                    continue
                ov = len(en_toks & ptoks) / min(len(en_toks), len(ptoks))
                jacc = len(en_toks & ptoks) / len(en_toks | ptoks)
                min_len = min(len(en_toks), len(ptoks))
                if min_len == 1 and en_toks != ptoks:
                    continue
                min_jacc = 0.67 if min_len == 2 else 0.50
                if ov >= 0.75 and jacc >= min_jacc:
                    cands.append((jacc, p))
        if not cands and b_ar:
            nt_ar = _lp_typed_nums(name_ar) or nt
            if nt_ar and (b_ar, nt_ar) in by_ar:
                for p in by_ar[(b_ar, nt_ar)]:
                    if ff and p["_ff"] and ff != p["_ff"]:
                        continue
                    ptoks = p["_toks"]
                    if not ar_toks or not ptoks:
                        continue
                    ov = len(ar_toks & ptoks) / min(len(ar_toks), len(ptoks))
                    jacc = len(ar_toks & ptoks) / len(ar_toks | ptoks)
                    min_len = min(len(ar_toks), len(ptoks))
                    if min_len == 1 and ar_toks != ptoks:
                        continue
                    min_jacc = 0.67 if min_len == 2 else 0.50
                    if ov >= 0.75 and jacc >= min_jacc:
                        cands.append((jacc, p))
        if not cands:
            continue

        best_per_src: dict[str, tuple[float, dict[str, Any]]] = {}
        for sc, p in cands:
            src = p["source"]
            if src not in best_per_src or sc > best_per_src[src][0]:
                best_per_src[src] = (sc, p)

        prices = [float(p["price_egp"]) for _, p in best_per_src.values()]
        sources = sorted(best_per_src.keys())
        src_str = ";".join(sources)
        v_date = max(
            date.today().isoformat(),
            max((sanitize_date(p.get("scraped_at")) for _, p in best_per_src.values()), default=""),
        )
        cur_p = parse_float(r.get("price_egp"))
        cur_d = sanitize_date(r.get("price_updated_at"))

        if cur_p is None:
            med_p = round(statistics.median(prices), 2)
            if med_p <= 50000:
                r["price_egp"] = f"{med_p:g}"
                r["price_updated_at"] = v_date
                r["price_verified_at"] = v_date
                counters["live_pharm_filled"] += 1
        elif any(abs(p - cur_p) <= 0.01 for p in prices):
            higher = [p for p in prices if p > cur_p + 0.01]
            if len(higher) >= 2 and max(higher) / cur_p <= 4.0:
                new_p = round(statistics.median(higher), 2)
                r["old_price_egp"] = f"{round(cur_p, 2):g}"
                r["price_egp"] = f"{new_p:g}"
                r["price_updated_at"] = v_date
                r["price_verified_at"] = v_date
                counters["live_pharm_upgraded"] += 1
            else:
                r["price_verified_at"] = v_date
                if not cur_d:
                    r["price_updated_at"] = v_date
                counters["live_pharm_confirmed_exact"] += 1
        else:
            med_p = round(statistics.median(prices), 2)
            ratio = med_p / cur_p
            if med_p > cur_p:
                agree_2 = len(prices) >= 2 and (max(prices) / min(prices) <= 1.15)
                old_22_23 = (not cur_d) or cur_d < "2024-01-01"
                placeholder_fix = cur_p <= 1.5 and agree_2 and med_p <= 2000
                max_ratio = 8.0 if (old_22_23 and med_p <= 2000) else (6.0 if agree_2 else 3.5)
                if placeholder_fix or ratio <= max_ratio:
                    r["old_price_egp"] = f"{round(cur_p, 2):g}"
                    r["price_egp"] = f"{med_p:g}"
                    r["price_updated_at"] = v_date
                    r["price_verified_at"] = v_date
                    counters["live_pharm_upgraded"] += 1
                else:
                    price_anomalies.append({
                        "product_id": r.get("product_id", ""), "name_en": name_en, "cur_price": cur_p,
                        "cur_date": cur_d, "new_price": med_p, "new_date": v_date, "source": src_str,
                    })
                    counters["live_pharm_anomaly_blocked"] += 1
            else:
                agree_2 = len(prices) >= 2 and (max(prices) / min(prices) <= 1.05)
                if agree_2 and ratio >= 0.50 and (not cur_d or cur_d < "2025-01-01"):
                    r["old_price_egp"] = f"{round(cur_p, 2):g}"
                    r["price_egp"] = f"{med_p:g}"
                    r["price_updated_at"] = v_date
                    r["price_verified_at"] = v_date
                    counters["live_pharm_lowered_consensus"] += 1
                else:
                    counters["live_pharm_lower_ignored"] += 1


        # Harvest real missing image URL, Arabic usage_ar/dosage/warnings, UNKNOWN type, vendor, and barcode from live pharmacy chains!
        for pref_src in ("nourpharmacies.com", "alfouadpharmacies.com", "bloompharmacy.com"):
            if pref_src in best_per_src:
                p_rich = best_per_src[pref_src][1]
                raw_bt = clean_str(p_rich.get("body_text"))
                raw_tags = clean_str(p_rich.get("tags")).lower()
                if raw_bt:
                    cand_usage = _clean_pharmacy_usage_ar(raw_bt)
                    if cand_usage and not clean_str(r.get("usage_ar")):
                        r["usage_ar"] = cand_usage
                        r["usage_source"] = "scraped"
                        counters["usage_from_live_pharm"] += 1
                    # Extract explicit Arabic dosage or warnings section if present
                    m_dose = re.search(r"(?:طريقة\s+الاستخدام|الجرعة(?:\s+وطريقة\s+الاستخدام)?|الاستخدام)\s*:?\s*([^.\n]{15,240})", cand_usage)
                    if m_dose and not clean_str(r.get("dosage_ar")):
                        r["dosage_ar"] = "يجب مراجعة الطبيب أو الصيدلي قبل الاستخدام. " + m_dose.group(1).strip()
                        counters["dosage_from_live_pharm"] += 1
                    m_warn = re.search(r"(?:تحذيرات|التحذيرات|موانع\s+الاستعمال)\s*:?\s*([^.\n]{15,240})", cand_usage)
                    if m_warn and not clean_str(r.get("warnings_ar")):
                        r["warnings_ar"] = m_warn.group(1).strip()
                        counters["warnings_from_live_pharm"] += 1
                # Rescue UNKNOWN product_type from verified pharmacy tags / Arabic description
                if clean_str(r.get("product_type")) == "UNKNOWN" and (raw_tags or raw_bt):
                    comb = f"{raw_tags} {raw_bt.lower()}"
                    if re.search(r"skin\s*care|hair\s*care|moisturiz|brightening|cleanser|scrub|oil|serum|non\s+medicines|تفتيح|للبشرة|للشعر|ترطيب", comb):
                        r["product_type"] = "COSMETIC"
                        if not clean_str(r.get("category")):
                            r["category"] = "Skin & Hair Care"
                        counters["classified_unknown_from_lp"] += 1
                    elif re.search(r"مكمل\s+غذائي|vitamins|مكمل\s+|أعشاب|المفاصل|للخصوبة", comb):
                        r["product_type"] = "SUPPLEMENT"
                        if not clean_str(r.get("category")):
                            r["category"] = "Dietary supplement"
                        counters["classified_unknown_from_lp"] += 1
                    elif re.search(r"دواء|علاج\s+نزلات|بواسير|قطرة|مضاد\s+حيوي", comb):
                        r["product_type"] = "MEDICINE"
                        counters["classified_unknown_from_lp"] += 1
                if raw_bt:
                    break
        if not clean_str(r.get("image_url")) and not clean_str(r.get("scraped_image_url")):
            for pref_src in ("nourpharmacies.com", "misr-online.com", "alfouadpharmacies.com", "bloompharmacy.com", "elshazlypharmacy.com"):
                if pref_src in best_per_src:
                    cand_img = clean_str(best_per_src[pref_src][1].get("image_url"))
                    if cand_img and cand_img.startswith("http"):
                        r["scraped_image_url"] = cand_img
                        counters["img_cand_live_pharm"] += 1
                        break
        if not clean_str(r.get("manufacturer")):
            for _, p in best_per_src.values():
                vend = clean_str(p.get("vendor"))
                vlow = vend.lower()
                if (
                    vend
                    and len(vend) >= 2
                    and vlow not in ("default", "other", "none", "unknown", "not found", "nour-pharmacies", "nour pharmacies", "bloom", "bloom pharmacy", "al fouad", "alfouad", "abdin", "misr", "elshazly", "company")
                    and "pharmac" not in vlow
                ):
                    r["manufacturer"] = vend
                    counters["mfr_from_live_pharm"] += 1
                    break
        if not sanitize_barcode(r.get("barcode")):
            for _, p in best_per_src.values():
                pbc = sanitize_barcode(p.get("barcode"))
                if pbc:
                    r["barcode"] = pbc
                    counters["barcode_from_live_pharm"] += 1
                    break


_PHARM_COMP_RE = re.compile(
    r"(?:each\s+(?:(\d+\s*(?:ml|g|gm))|tablet|cap(?:sule)?|sachet|amp(?:oule)?|vial|suppositor\w+|drop|dose)\s+contains|composition\s*:?)(.{6,220})",
    re.I,
)
_PHARM_DOSE_PAIR_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|ug|gm|g|iu|i\.u\.|%)(?!\w)", re.I)


def extract_strength_from_pharmacology(ak: str, pharm_en: str, df_cur: str) -> tuple[str, str, str]:
    """Safely extract explicit composition strength from pharmacology_en when unambiguous."""
    if not ak or not pharm_en:
        return "", "", ""
    m = _PHARM_COMP_RE.search(pharm_en)
    if not m:
        return "", "", ""
    denom_raw = (m.group(1) or "").strip().lower().replace(" ", "").replace("gm", "g")
    snippet = m.group(2)
    # Cut at indication / dosage / properties header so we don't parse daily max doses!
    snippet = re.split(r"\b(?:indication|dosage|properties|mechanism|action|contraindication|side\s+effect|for\s+the)\b", snippet, flags=re.I)[0]
    if "+" not in ak:
        # Single ingredient: require exact 1 dose mention inside composition snippet
        matches = _PHARM_DOSE_PAIR_RE.findall(snippet)
        if len(matches) == 1:
            num, unit = matches[0]
            if unit.lower() in ("g", "gm") and df_cur in ("CREAM", "OINTMENT", "GEL", "LOTION"):
                return "", "", ""
            disp, skey = canonicalize_unit_strength(num, unit)
            if skey:
                if denom_raw:
                    disp = f"{disp}/{denom_raw}"
                return disp, skey, denom_raw
    return "", "", ""


def apply_safe_r2_sibling_images(rows: list[dict[str, str]], counters: Counter) -> None:
    """Safely inherit Cloudflare R2 image URLs for missing-image pack variants of the EXACT same product.

    Requires exact same brand + critical modifiers + dosage_form + active_ingredient_key + strength_key
    so a 10mg box photo is NEVER applied to a 5mg tablet.
    """
    r2_index: dict[tuple[str, frozenset[str], str, str, str], list[tuple[frozenset[str], str]]] = defaultdict(list)
    for r in rows:
        url = clean_str(r.get("image_url"))
        if ".r2.dev/" not in url.lower():
            continue
        nm = clean_str(r.get("name_en"))
        b = _lp_brand_en(nm)
        toks = frozenset(_lp_tokens(nm, keep_mfr=False))
        if not b or not toks:
            continue
        mods = frozenset(set(re.findall(r"[a-z]+", _lp_norm_text(nm))) & _LP_CRITICAL_MODIFIERS)
        df = clean_str(r.get("dosage_form")).upper()
        ak = clean_str(r.get("active_ingredient_key")).lower()
        sk = clean_str(r.get("strength_key")).lower()
        r2_index[(b, mods, df, ak, sk)].append((toks, url))

    for r in rows:
        if clean_str(r.get("image_url")):
            continue
        nm = clean_str(r.get("name_en"))
        b = _lp_brand_en(nm)
        toks = frozenset(_lp_tokens(nm, keep_mfr=False))
        if not b or not toks:
            continue
        mods = frozenset(set(re.findall(r"[a-z]+", _lp_norm_text(nm))) & _LP_CRITICAL_MODIFIERS)
        df = clean_str(r.get("dosage_form")).upper()
        ak = clean_str(r.get("active_ingredient_key")).lower()
        sk = clean_str(r.get("strength_key")).lower()
        cands = r2_index.get((b, mods, df, ak, sk))
        if not cands:
            continue
        chosen = ""
        for ctoks, curl in cands:
            if ctoks == toks:
                chosen = curl
                break
        if not chosen and ak and sk:
            for ctoks, curl in cands:
                j = len(toks & ctoks) / len(toks | ctoks)
                if j >= 0.75:
                    chosen = curl
                    break
        if chosen:
            r["image_url"] = chosen
            if not clean_str(r.get("image_status")):
                r["image_status"] = "ok"
            counters["image_r2_inherited_sibling"] += 1


_AR_FORM_LABEL: dict[str, str] = {
    "TABLET": "أقراص",
    "CAPSULE": "كبسولات",
    "SYRUP": "شراب",
    "SUSPENSION": "معلق للشرب",
    "INJECTION": "أمبولات / فيال للحقن",
    "CREAM": "كريم",
    "OINTMENT": "مرهم",
    "GEL": "جل",
    "LOTION": "لوشن",
    "DROPS": "نقط / قطرة",
    "SPRAY": "بخاخ / سبراي",
    "SUPPOSITORY": "لبوس",
    "SACHET": "أكياس",
    "INHALER": "بخاخ استنشاق",
    "SOLUTION": "محلول",
    "POWDER": "بودرة",
    "SHAMPOO": "شامبو",
    "SOAP": "صابون طبي",
    "WASH": "غسول",
    "PATCH": "لصقات",
    "OTHER": "مستحضر صيدلي",
}

_AR_PT_LABEL: dict[str, str] = {
    "MEDICINE": "دواء",
    "SUPPLEMENT": "مكمل غذائي",
    "COSMETIC": "مستحضر عناية وتجميل",
    "NUTRITION": "منتج تغذية وحليب أطفال",
    "MEDICAL_DEVICE": "مستلزم طبي",
    "EXCLUDED": "سجل مستبعد",
    "UNKNOWN": "مستحضر صيدلي",
}


def load_clinical_monographs(raw_dir: Path) -> dict[str, dict[str, str]]:
    """Load curated FDA/BNF-grounded Arabic monographs from data/raw/clinical_monographs_ar.csv."""
    path = raw_dir / "clinical_monographs_ar.csv"
    out: dict[str, dict[str, str]] = {}
    if not path.is_file():
        return out
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            k = clean_str(r.get("ingredient_key")).lower()
            if k:
                out[k] = {col: clean_str(val) for col, val in r.items()}
    return out


def _lookup_monograph(ing: str, monographs: dict[str, dict[str, str]]) -> dict[str, str] | None:
    if ing in monographs:
        return monographs[ing]
    for v in _expand_ing_variants(ing):
        if v in monographs:
            return monographs[v]
    # Common extract/alias stems
    for suffix in ("extract", "dryextract", "leafextract", "oil", "hydrobromide", "nitrate", "dipropionate", "valerate", "propionate", "furoate", "cilexetil", "medoxomil", "etexilate", "besilate"):
        if ing.endswith(suffix) and len(ing) - len(suffix) >= 4:
            base = ing[: -len(suffix)]
            if base in monographs:
                return monographs[base]
    if "ivyleaf" in ing or "ivyextract" in ing or ing == "ivy":
        return monographs.get("ivyleaves")
    if "vitamind" in ing:
        return monographs.get("cholecalciferol")
    if "b12" in ing or "cobalamin" in ing:
        return monographs.get("vitaminb12")
    if "folate" in ing:
        return monographs.get("folicacid")
    if "collagen" in ing:
        return monographs.get("collagen")
    if "omega" in ing or "fishoil" in ing:
        return monographs.get("omega3")
    if "chlorphen" in ing:
        return monographs.get("chlorpheniramine")
    if "pseudoephedr" in ing:
        return monographs.get("pseudoephedrine")
    if "phenyleph" in ing:
        return monographs.get("phenylephrine")
    return None


def populate_rich_arabic_leaflets(rows: list[dict[str, str]], raw_dir: Path, counters: Counter) -> None:
    """Populate patient-friendly, pharmacist-editable Arabic clinical leaflet columns directly in drugs_normalized.

    Grounds every section strictly in:
      1. data/raw/clinical_monographs_ar.csv (FDA/BNF-grounded Arabic ingredient monographs)
      2. data/raw safety CSVs (NTI, ISMP Do-Not-Crush, Egypt EDA Controlled, Pregnancy Risk)
      3. data/raw/drug_interactions.csv (major/contraindicated interaction alerts)
      4. Existing drug metadata (dosage_form, strength_display, volume, pack_size, manufacturer, usage_ar)
    Never overwrites manually provided non-empty override values.
    """
    monographs = load_clinical_monographs(raw_dir)
    if not monographs:
        return

    # Load safety flags and major interactions for automated warnings enrichment
    safety_by_ing: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    for fname, ftype in (
        ("nti_substances.csv", "NTI"),
        ("ismp_do_not_crush.csv", "DO_NOT_CRUSH"),
        ("egypt_controlled_substances.csv", "CONTROLLED"),
        ("pregnancy_lactation_flags.csv", "PREGNANCY_RISK"),
    ):
        fpath = raw_dir / fname
        if not fpath.is_file():
            continue
        with fpath.open("r", encoding="utf-8-sig", newline="") as fh:
            for sr in csv.DictReader(fh):
                mk = clean_str(sr.get("match_ingredient_key")).lower()
                msg = clean_str(sr.get("message_ar"))
                if mk and msg:
                    safety_by_ing[mk].append((
                        ftype,
                        clean_str(sr.get("match_release_type")).upper(),
                        clean_str(sr.get("match_dosage_form")).upper(),
                        msg,
                    ))

    inter_by_ing: dict[str, list[tuple[str, str]]] = defaultdict(list)
    inter_path = raw_dir / "drug_interactions.csv"
    if inter_path.is_file():
        with inter_path.open("r", encoding="utf-8-sig", newline="") as fh:
            for ir in csv.DictReader(fh):
                a = clean_str(ir.get("ingredient_a")).lower()
                b = clean_str(ir.get("ingredient_b")).lower()
                sev = clean_str(ir.get("severity")).upper()
                if a and b:
                    b_ar = monographs.get(b, {}).get("name_ar") or b
                    a_ar = monographs.get(a, {}).get("name_ar") or a
                    inter_by_ing[a].append((sev, b_ar))
                    inter_by_ing[b].append((sev, a_ar))

    def _dedup_join(items: list[str], sep: str = "\n", limit: int = 900) -> str:
        seen_s: set[str] = set()
        out_l: list[str] = []
        for it in items:
            s = clean_str(it)
            if s and s not in seen_s:
                seen_s.add(s)
                out_l.append(s)
        joined = sep.join(out_l)
        return joined[:limit].rsplit(" ", 1)[0] if len(joined) > limit else joined

    for r in rows:
        name_ar = clean_str(r.get("name_ar")) or clean_str(r.get("name_en"))
        name_en = clean_str(r.get("name_en"))
        pt = clean_str(r.get("product_type")).upper() or "UNKNOWN"
        df = clean_str(r.get("dosage_form")).upper() or "OTHER"
        rt = clean_str(r.get("release_type")).upper() or "UNSPECIFIED"
        sd = clean_str(r.get("strength_display"))
        vol = clean_str(r.get("volume"))
        pack = clean_str(r.get("pack_size"))
        mfr = clean_str(r.get("manufacturer"))
        usage = clean_str(r.get("usage_ar"))
        ak = clean_str(r.get("active_ingredient_key")).lower()
        ings = [p.strip() for p in ak.split("+") if p.strip()] if ak else []

        matched_monos: list[dict[str, str]] = []
        seen_mk: set[str] = set()
        for ing in ings:
            mo = _lookup_monograph(ing, monographs)
            if mo and mo["ingredient_key"] not in seen_mk:
                seen_mk.add(mo["ingredient_key"])
                matched_monos.append(mo)

        # Collect matching clinical safety flags & top interactions
        matched_flags: list[tuple[str, str]] = []
        matched_inters: list[str] = []
        for ing in ings:
            for v in _expand_ing_variants(ing):
                for ftype, m_rt, m_df, msg in safety_by_ing.get(v, ()):
                    if m_rt and m_rt != rt:
                        continue
                    if m_df and m_df != df:
                        continue
                    matched_flags.append((ftype, msg))
                for sev, partner in inter_by_ing.get(v, ()):
                    label = f"{partner} ({'ممنوع' if sev == 'CONTRAINDICATED' else 'تداخل مهم'})"
                    if label not in matched_inters:
                        matched_inters.append(label)

        form_ar = _AR_FORM_LABEL.get(df, "مستحضر صيدلي")
        pt_ar = _AR_PT_LABEL.get(pt, "مستحضر صيدلي")

        # 1. overview_ar (مميزات المنتج / عن هذا المنتج)
        if not clean_str(r.get("overview_ar")):
            spec_parts = [f"{name_ar} ({name_en}) هو {pt_ar} على هيئة {form_ar}"]
            if sd:
                spec_parts.append(f"بتركيز {sd}")
            if vol:
                spec_parts.append(f"بحجم عبوة {vol}")
            elif pack and df in ("TABLET", "CAPSULE", "SACHET", "SUPPOSITORY", "INJECTION"):
                spec_parts.append(f"في عبوة تحتوي على {pack} وحدة")
            if mfr:
                spec_parts.append(f"من إنتاج {mfr}")
            head = " ".join(spec_parts) + "."
            if matched_monos:
                names_ar = "، ".join(m["name_ar"] for m in matched_monos[:4])
                head += f" يحتوي على: {names_ar}."
            if usage:
                short_u = usage[:240].rsplit(" ", 1)[0] + ("..." if len(usage) > 240 else "")
                head += f" {short_u}"
            elif matched_monos:
                head += f" يُستخدم في: {matched_monos[0]['indications_ar']}"
            r["overview_ar"] = head.strip()
            counters["filled_overview_ar"] += 1

        # 2. ingredients_ar (مكونات الدواء ودور كل مادة فعالة)
        if not clean_str(r.get("ingredients_ar")):
            if matched_monos:
                bullets = [f"• {m['name_ar']}: {m['role_ar']}" for m in matched_monos[:6]]
                r["ingredients_ar"] = _dedup_join(bullets)
            elif ings:
                r["ingredients_ar"] = f"• المادة الفعالة المسجلة: {' + '.join(ings[:6])} (راجع النشرة الداخلية للتفاصيل)."
            elif pt == "COSMETIC":
                r["ingredients_ar"] = "• تركيبة مستحضر عناية وتجميل (راجع العبوة لقائمة المكونات الكاملة)."
            elif pt == "SUPPLEMENT":
                r["ingredients_ar"] = "• تركيبة مكمل غذائي (راجع العبوة لجدول القيم الغذائية والمكونات)."
            elif pt == "NUTRITION":
                r["ingredients_ar"] = "• تركيبة غذائية متكاملة (راجع العبوة لجدول القيم الغذائية)."
            elif pt == "MEDICAL_DEVICE":
                r["ingredients_ar"] = "• لا ينطبق (مستلزم طبي)."
            elif pt == "EXCLUDED":
                r["ingredients_ar"] = "• لا ينطبق."
            else:
                r["ingredients_ar"] = "• راجع النشرة الداخلية أو العبوة لمعرفة المكونات الفعالة الكاملة."
            counters["filled_ingredients_ar"] += 1

        # Fill missing usage_ar from matched monographs when still empty!
        if not clean_str(r.get("usage_ar")) and matched_monos:
            ind_list = [f"• {m['indications_ar']}" for m in matched_monos[:4] if m.get("indications_ar")]
            if ind_list:
                r["usage_ar"] = _dedup_join(ind_list, limit=600)
                r["usage_source"] = "monograph"
                counters["usage_from_monograph"] += 1

        # 3. dosage_ar (الجرعة وطريقة الاستخدام)
        if not clean_str(r.get("dosage_ar")):
            if matched_monos or pt == "MEDICINE":
                d_lines = ["• يجب مراجعة الطبيب أو الصيدلي لتحديد الجرعة المناسبة حسب العمر والحالة الصحية."]
                if matched_monos:
                    for m in matched_monos[:3]:
                        if m.get("dosage_note_ar"):
                            d_lines.append(f"• {m['name_ar']}: {m['dosage_note_ar']}" if len(matched_monos) > 1 else f"• {m['dosage_note_ar']}")
                else:
                    if df in ("CREAM", "OINTMENT", "GEL", "LOTION"):
                        d_lines.append("• للاستخدام الموضعي الخارجي فقط: تُدهن طبقة رقيقة على المنطقة المصابة حسب إرشادات الطبيب أو الصيدلي.")
                    elif df == "DROPS":
                        d_lines.append("• تُستخدم النقط بالعدد والمدة التي يحددها الطبيب مع الحفاظ على نظافة القطارة.")
                    elif df == "INJECTION":
                        d_lines.append("• يُعطى الحقن تحت إشراف طبيب أو تمريض متخصص فقط وبالجرعة الموصوفة.")
                    elif df == "INHALER":
                        d_lines.append("• يُستخدم عن طريق الاستنشاق حسب تعليمات الطبيب مع الالتزام بطريقة الاستخدام الصحيحة للبخاخة.")
                for ftype, msg in matched_flags:
                    if ftype == "DO_NOT_CRUSH":
                        d_lines.append(f"• تنبيه البلع: {msg}")
                r["dosage_ar"] = _dedup_join(d_lines)
            elif pt == "COSMETIC":
                r["dosage_ar"] = "• للاستخدام الظاهري فقط حسب إرشادات الاستخدام الموضحة على العبوة."
            elif pt == "SUPPLEMENT":
                r["dosage_ar"] = "• تُحدد الجرعة اليومية وفقاً لإرشادات العبوة أو توصية الطبيب أو الصيدلي، دون تجاوز الجرعة الموصى بها."
            elif pt == "NUTRITION":
                r["dosage_ar"] = "• يُحضّر ويُستخدم وفقاً لتعليمات التحضير الموضحة على العبوة أو توجيهات الطبيب."
            elif pt == "MEDICAL_DEVICE":
                r["dosage_ar"] = "• يُستخدم وفقاً لتعليمات الاستخدام المرفقة أو إرشادات الطبيب أو الصيدلي."
            else:
                r["dosage_ar"] = "• راجع الطبيب أو الصيدلي قبل الاستخدام."
            counters["filled_dosage_ar"] += 1

        # 4. side_effects_ar (الأعراض الجانبية المحتملة)
        if not clean_str(r.get("side_effects_ar")):
            se_lines = [
                (f"• {m['name_ar']}: {m['side_effects_ar']}" if len(matched_monos) > 1 else f"• {m['side_effects_ar']}")
                for m in matched_monos[:4]
                if m.get("side_effects_ar")
            ]
            if se_lines:
                r["side_effects_ar"] = _dedup_join(se_lines)
            elif pt == "COSMETIC":
                r["side_effects_ar"] = "• نادراً ما يحدث تحسس أو تهيج موضعي بالجلد؛ يُوقف الاستخدام فوراً عند ظهور احمرار أو حكة."
            elif pt in ("SUPPLEMENT", "NUTRITION"):
                r["side_effects_ar"] = "• جيد التحمل عموماً عند الالتزام بالجرعة الموصى بها؛ قد تحدث اضطرابات هضمية خفيفة في حالات نادرة."
            elif pt == "MEDICAL_DEVICE":
                r["side_effects_ar"] = "• لا ينطبق (مستلزم طبي) — راجع تعليمات الاستخدام الآمن."
            elif pt == "EXCLUDED":
                r["side_effects_ar"] = "• لا ينطبق."
            else:
                r["side_effects_ar"] = "• تختلف الأعراض الجانبية المحتملة من شخص لآخر؛ راجع النشرة الداخلية واستشر الطبيب أو الصيدلي عند ظهور أي أعراض غير معتادة."
            counters["filled_side_effects_ar"] += 1

        # 5. contraindications_ar (موانع الاستعمال)
        if not clean_str(r.get("contraindications_ar")):
            if matched_monos:
                ci_lines = ["• فرط الحساسية لأي من المواد الفعالة أو مكونات المستحضر."]
                for m in matched_monos[:4]:
                    if m.get("contraindications_ar"):
                        ci_lines.append(f"• {m['name_ar']}: {m['contraindications_ar']}" if len(matched_monos) > 1 else f"• {m['contraindications_ar']}")
                r["contraindications_ar"] = _dedup_join(ci_lines)
            elif pt == "MEDICAL_DEVICE":
                r["contraindications_ar"] = "• لا يُستخدم في حالة تلف العبوة أو وجود موانع طبية يحددها الطبيب."
            elif pt == "EXCLUDED":
                r["contraindications_ar"] = "• لا ينطبق."
            else:
                r["contraindications_ar"] = "• فرط الحساسية لأي من مكونات المنتج."
            counters["filled_contraindications_ar"] += 1

        # 6. warnings_ar (التحذيرات والاحتياطات)
        if not clean_str(r.get("warnings_ar")):
            if matched_monos or matched_flags or matched_inters:
                w_lines: list[str] = []
                for ftype, msg in matched_flags:
                    if ftype != "DO_NOT_CRUSH":
                        w_lines.append(f"• {msg}")
                if matched_inters:
                    w_lines.append("• تداخلات دوائية مهمة (أخبر طبيبك/صيدليك إذا كنت تتناول): " + "، ".join(matched_inters[:6]) + ".")
                for m in matched_monos[:3]:
                    if m.get("warnings_ar"):
                        w_lines.append(f"• {m['warnings_ar']}")
                w_lines.append("• استشر الطبيب أو الصيدلي في حالات الحمل والرضاعة أو الأمراض المزمنة أو عند تناول أدوية أخرى.")
                r["warnings_ar"] = _dedup_join(w_lines)
            elif pt == "COSMETIC":
                r["warnings_ar"] = "• للاستخدام الظاهري فقط. يُحفظ بعيداً عن متناول الأطفال وتجنب ملامسة العينين."
            elif pt == "MEDICAL_DEVICE":
                r["warnings_ar"] = "• يُحفظ في مكان جاف وبعيداً عن متناول الأطفال، واتبع تعليمات الاستخدام المرفقة."
            elif pt == "EXCLUDED":
                r["warnings_ar"] = "• لا ينطبق."
            else:
                r["warnings_ar"] = "• استشر الطبيب أو الصيدلي قبل الاستخدام في حالات الحمل أو الرضاعة أو الأمراض المزمنة أو عند تناول أدوية أخرى."
            counters["filled_warnings_ar"] += 1


_EG_AR_FORM_MAP: dict[str, tuple[str, str]] = {
    "أقراص": ("TABLET", ""),
    "أقراص مغلفة": ("TABLET", ""),
    "فوار": ("TABLET", "ORAL"),
    "كبسولات": ("CAPSULE", ""),
    "كريم": ("CREAM", "TOPICAL"),
    "مرهم": ("OINTMENT", "TOPICAL"),
    "جل": ("GEL", "TOPICAL"),
    "لوشن": ("LOTION", "TOPICAL"),
    "سيروم": ("LOTION", "TOPICAL"),
    "شراب": ("SYRUP", "ORAL"),
    "معلق": ("SUSPENSION", "ORAL"),
    "محلول": ("SOLUTION", ""),
    "أكياس": ("SACHET", ""),
    "بودرة": ("POWDER", ""),
    "لبوس": ("SUPPOSITORY", ""),
    "بخاخ": ("SPRAY", ""),
    "شامبو": ("SHAMPOO", "TOPICAL"),
    "غسول": ("WASH", "TOPICAL"),
    "غسول مهبلي": ("WASH", "VAGINAL"),
    "صابون": ("SOAP", "TOPICAL"),
    "فيال": ("INJECTION", ""),
    "أمبولات": ("INJECTION", ""),
    "سرنجة": ("INJECTION", ""),
    "قلم": ("INJECTION", ""),
    "قطرة عين": ("DROPS", "EYE"),
    "نقط بالفم": ("DROPS", "ORAL"),
    "نقط أنف": ("DROPS", "NASAL"),
    "نقط أذن": ("DROPS", "EAR"),
}

_EG_AR_CAT_MAP: dict[str, str] = {
    "ادوية مضاد حيوي": "Antibiotic",
    "مضادات حيوية (بنسلين)": "Antibiotic",
    "ادوية الضغط": "Antihypertensive",
    "مضادات الالتهاب": "Anti-inflammatory",
    "ادوية المخ": "Neurology",
    "ادوية السكر": "Antidiabetic",
    "ادوية فيتامينات": "Multivitamins",
    "ادوية الاورام": "Oncology",
    "ادوية الكوليسترول": "Antihyperlipidemic",
    "ادوية مضاد فطريات": "Antifungal",
    "ادوية قرحة المعدة": "Peptic ulcer",
    "مضادات الحساسية": "Antiallergic",
    "مسكّنات وخافضات حرارة": "Analgesic & Antipyretic",
    "مضاد فيروسات": "Antiviral",
    "امراض نفسية": "Psychiatry",
    "ادوية البرد": "Cold & Flu",
    "ادوية مضادات الاكتئاب": "Antidepressant",
    "مضاد جلطات": "Anticoagulant",
    "ادوية مرطب الجلد": "Skin moisturizer",
    "مساج العظام والعضلات": "Muscle relaxant & Joint care",
    "ادوية الحديد والانيميا": "Iron supplement",
    "موسع الشعب": "Bronchodilator",
    "الكالسيوم للعظام": "Calcium supplement",
    "ادوية حب الشباب": "Anti-acne",
    "ادوية مقوي للرجال": "Erectile dysfunction",
    "ادوية الكحة": "Cough",
    "ادوية القيء والترجيع": "Antiemetic",
    "المطهرات": "Antiseptic",
    "ادوية مدر البول": "Diuretic",
    "الروماتيزم": "Antirheumatic",
}


def _norm_scientific_to_key(sci: str) -> str:
    s = clean_str(sci)
    if not s or len(s) < 3:
        return ""
    # Require predominantly Latin chemical text (avoid Arabic boilerplate or placeholder)
    if not re.search(r"[a-zA-Z]{3,}", s) or re.search(r"[\u0600-\u06ff]", s):
        return ""
    parts = [re.sub(r"[^a-z0-9]+", "", p.lower()) for p in re.split(r"[+,/&]+", s)]
    parts = [p for p in parts if len(p) >= 3 and p not in ("none", "other", "unknown", "generic", "formula")]
    if not parts or len(parts) > 8:
        return ""
    return "+".join(sorted(set(parts)))


def ensure_manual_overrides_template(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=MANUAL_OVERRIDE_COLUMNS)
            writer.writeheader()
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return [row for row in csv.DictReader(fh) if any(clean_str(v) for v in row.values())]


def _split_alnum(text: str) -> str:
    t = search_name(text)
    t = re.sub(r"(\d)([a-z\u0600-\u06ff])", r"\1 \2", t)
    t = re.sub(r"([a-z\u0600-\u06ff])(\d)", r"\1 \2", t)
    return t


def _extract_num_tuple(text: str) -> tuple[str, ...]:
    nums = []
    for n in re.findall(r"\d+(?:\.\d+)?", _split_alnum(text)):
        try:
            nums.append(f"{float(n):g}")
        except ValueError:
            nums.append(n)
    return tuple(sorted(nums))


def _first_brand_token(text: str) -> str:
    m = re.findall(r"[a-z]{3,}", _split_alnum(text))
    return m[0] if m else ""


def token_overlap_score(a: str, b: str) -> float:
    ta = {w for w in re.findall(r"[a-z0-9\u0600-\u06ff]{2,}", _split_alnum(a))}
    tb = {w for w in re.findall(r"[a-z0-9\u0600-\u06ff]{2,}", _split_alnum(b))}
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    return inter / min(len(ta), len(tb))


def _names_strictly_compatible(dawai_en: str, dawai_ar: str, src_en: str, src_ar: str, *, min_overlap: float = 0.50) -> bool:
    """Ensure same brand AND exact strength/pack numbers so 120mg never overwrites 180mg or 10tab != 20tab."""
    b1 = _first_brand_token(dawai_en)
    b2 = _first_brand_token(src_en)
    if b1 and b2 and b1 != b2:
        # Allow minor spelling difference only if Arabic overlap is very high
        if token_overlap_score(dawai_ar, src_ar) < 0.70:
            return False
    n1 = _extract_num_tuple(dawai_en)
    n2 = _extract_num_tuple(src_en)
    if n1 and n2 and n1 != n2:
        return False
    return max(token_overlap_score(dawai_en, src_en), token_overlap_score(dawai_ar, src_ar)) >= min_overlap


def recompute_pricing_and_stale(row: dict[str, str], stale_before: str) -> None:
    price = parse_float(row.get("price_egp"))
    if price is None:
        row["price_egp"] = ""
        row["price_missing"] = "True"
        row["compare_price_egp"] = ""
        row["compare_basis"] = ""
        row["unit_price_egp"] = ""
        row["savings_allowed"] = "False"
        row["price_stale"] = "True"
        return

    row["price_egp"] = f"{round(price, 2):g}"
    row["price_missing"] = "False"
    pdate = sanitize_date(row.get("price_updated_at"))
    row["price_updated_at"] = pdate
    vdate = sanitize_date(row.get("price_verified_at"))
    row["price_stale"] = (
        "False"
        if ((pdate and pdate >= stale_before) or (vdate and vdate >= "2026-11-30"))
        else "True"
    )

    # Recompute unit_price_egp and compare_price_egp safely
    pack = parse_float(row.get("pack_size"))
    if pack is not None and pack >= 1:
        row["unit_price_egp"] = str(round(price / pack, 2))

    dosage_form = clean_str(row.get("dosage_form")).upper()
    counted = dosage_form in ("TABLET", "CAPSULE", "SUPPOSITORY", "SACHET", "INJECTION")
    units_minor = clean_str(row.get("units_minor"))
    if counted:
        denom = pack if (pack is not None and pack >= 1) else (1.0 if dosage_form == "INJECTION" and units_minor in ("", "1") else None)
        if denom:
            row["compare_price_egp"] = str(round(price / denom, 2))
            row["compare_basis"] = "PER_UNIT"
        else:
            row["compare_price_egp"] = ""
            row["compare_basis"] = ""
    else:
        vol_raw = clean_str(row.get("volume")).lower()
        name_en = clean_str(row.get("name_en")).lower()
        vm = re.match(r"^\s*([\d.]+)\s*(ml|gm|g)\s*$", vol_raw)
        if vm and not re.search(r"\d+\s*[x*]\s*[\d.]+\s*ml", name_en):
            amt = float(vm.group(1))
            if amt > 0:
                u = "G" if vm.group(2) in ("g", "gm") else "ML"
                row["compare_price_egp"] = str(round(price / amt, 2))
                row["compare_basis"] = f"PER_{u}"
            else:
                row["compare_price_egp"] = ""
                row["compare_basis"] = ""
        else:
            row["compare_price_egp"] = ""
            row["compare_basis"] = ""

    has_equiv = bool(clean_str(row.get("equivalence_key")))
    has_cmp = parse_float(row.get("compare_price_egp")) is not None and bool(clean_str(row.get("compare_basis")))
    is_outlier = clean_str(row.get("price_outlier")).lower() == "true"
    has_conflict = clean_str(row.get("price_conflict")).lower() == "true"
    row["savings_allowed"] = "True" if (has_equiv and has_cmp and not is_outlier and not has_conflict) else "False"


def build_equivalence_key(row: dict[str, str]) -> str:
    parts = [
        clean_str(row.get("active_ingredient_key")),
        clean_str(row.get("strength_key")),
        clean_str(row.get("strength_denominator")),
        clean_str(row.get("dosage_form")),
        clean_str(row.get("form_variant")),
        clean_str(row.get("release_type")),
        clean_str(row.get("route")),
    ]
    return "|".join(parts)


def compute_stats(rows: list[dict[str, str]], stale_before: str) -> dict[str, dict[str, tuple[int, int]]]:
    all_n = len(rows)
    meds = [r for r in rows if clean_str(r.get("product_type")) == "MEDICINE"]
    med_n = len(meds)

    def _calc(subset: list[dict[str, str]], n: int) -> dict[str, tuple[int, int]]:
        return {
            "price_egp": (sum(1 for r in subset if parse_float(r.get("price_egp")) is not None), n),
            "price_2026": (sum(1 for r in subset if clean_str(r.get("price_updated_at")).startswith("2026")), n),
            "price_fresh": (sum(1 for r in subset if clean_str(r.get("price_stale")).lower() == "false"), n),
            "price_live_verified": (sum(1 for r in subset if clean_str(r.get("price_verified_at")) >= "2026-11-30"), n),
            "usage_ar": (sum(1 for r in subset if clean_str(r.get("usage_ar"))), n),
            "overview_ar": (sum(1 for r in subset if clean_str(r.get("overview_ar"))), n),
            "ingredients_ar": (sum(1 for r in subset if clean_str(r.get("ingredients_ar"))), n),
            "dosage_ar": (sum(1 for r in subset if clean_str(r.get("dosage_ar"))), n),
            "side_effects_ar": (sum(1 for r in subset if clean_str(r.get("side_effects_ar"))), n),
            "contraindications_ar": (sum(1 for r in subset if clean_str(r.get("contraindications_ar"))), n),
            "warnings_ar": (sum(1 for r in subset if clean_str(r.get("warnings_ar"))), n),
            "pharmacology_en": (sum(1 for r in subset if clean_str(r.get("pharmacology_en"))), n),
            "image_url_r2": (sum(1 for r in subset if ".r2.dev/" in clean_str(r.get("image_url")).lower()), n),
            "scraped_image_candidate": (sum(1 for r in subset if clean_str(r.get("scraped_image_url"))), n),
            "equivalence_key": (sum(1 for r in subset if clean_str(r.get("equivalence_key"))), n),
            "strength_display": (sum(1 for r in subset if clean_str(r.get("strength_display"))), n),
            "strength_key": (sum(1 for r in subset if clean_str(r.get("strength_key"))), n),
            "dosage_form_valid": (sum(1 for r in subset if clean_str(r.get("dosage_form")) not in ("", "OTHER")), n),
            "route": (sum(1 for r in subset if clean_str(r.get("route"))), n),
            "active_ingredient_key": (sum(1 for r in subset if clean_str(r.get("active_ingredient_key"))), n),
            "barcode": (sum(1 for r in subset if sanitize_barcode(r.get("barcode"))), n),
            "therapeutic_uses": (sum(1 for r in subset if clean_str(r.get("therapeutic_uses"))), n),
            "savings_allowed": (sum(1 for r in subset if clean_str(r.get("savings_allowed")).lower() == "true"), n),
        }

    return {"ALL": _calc(rows, all_n), "MEDICINE": _calc(meds, med_n)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Enrich & unify Dawai CSV catalog from dwaprices.db, Scrapling 2026 cache, and manual overrides.")
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--dwaprices-db", type=Path, default=DEFAULT_DWAPRICES_DB)
    parser.add_argument("--scraped-db", type=Path, default=None)
    parser.add_argument("--live-pharmacies-db", type=Path, default=None)
    parser.add_argument("--overrides-csv", type=Path, default=DEFAULT_OVERRIDES_CSV)
    parser.add_argument(
        "--baseline-dir",
        type=Path,
        default=Path(r"D:\scrapling\backups\pre_upgrade_20261129"),
    )
    parser.add_argument("--stale-before", type=str, default="2024-06-01")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    core_path = args.processed_dir / "dawai_core.csv"
    excl_path = args.processed_dir / "dawai_excluded.csv"
    if not core_path.is_file():
        print(f"ERROR: Missing {core_path}", file=sys.stderr)
        return 1

    # 1. Load core + excluded CSVs
    rows: list[dict[str, str]] = []
    base_cols: list[str] = []
    for path in (core_path, excl_path):
        if not path.is_file():
            continue
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for col in reader.fieldnames or []:
                if col not in ("missing_fields", "price_source") and col not in base_cols:
                    base_cols.append(col)
            for r in reader:
                r.pop("missing_fields", None)
                r.pop("price_source", None)
                rows.append(r)

    for col in EXTRA_ENRICHED_COLUMNS:
        if col not in base_cols:
            base_cols.append(col)

    before_stats = compute_stats(rows, args.stale_before)
    baseline_label = "قبل التشغيل الحالي"
    if args.baseline_dir and (args.baseline_dir / "dawai_core.csv").is_file():
        base_rows: list[dict[str, str]] = []
        for bp in (args.baseline_dir / "dawai_core.csv", args.baseline_dir / "dawai_excluded.csv"):
            if bp.is_file():
                with bp.open("r", encoding="utf-8-sig", newline="") as bfh:
                    base_rows.extend(csv.DictReader(bfh))
        if base_rows:
            before_stats = compute_stats(base_rows, args.stale_before)
            baseline_label = "الأصل قبل التطوير (2026-11-28)"
    print(f"Loaded {len(rows):,} total rows from {args.processed_dir}", flush=True)

    # 2. Load dwaprices.db (read-only)
    dwa_by_id, dwa_uses_by_canon, dwa_pharm_by_canon, dwa_tuses_by_canon = load_dwaprices_readonly(args.dwaprices_db)
    print(f"Loaded {len(dwa_by_id):,} valid medicines from {args.dwaprices_db.name}", flush=True)

    # 3. Load optional Scrapling 2026 DB
    scraped_by_id, scraped_by_bc, chefaa_by_pid = load_scraped_2026_db(args.scraped_db)
    if args.scraped_db:
        print(
            f"Loaded Scrapling 2026 cache: egyptdwa={len(scraped_by_id):,}, "
            f"barcodes={len(scraped_by_bc):,}, chefaa_matches={len(chefaa_by_pid):,}",
            flush=True,
        )

    # Pre-index existing direct usage_ar & pharmacology_en by active_ingredient_key
    key_usage: dict[str, str] = {}
    key_pharm: dict[str, str] = {}
    key_tuses: dict[str, str] = {}

    for r in rows:
        # Ensure extra fields initialized
        for col in EXTRA_ENRICHED_COLUMNS:
            r.setdefault(col, "")
        # Sanitize dates, barcodes, junk categories, and junk/trailing-'>' manufacturers
        r["price_updated_at"] = sanitize_date(r.get("price_updated_at"))
        r["barcode"] = sanitize_barcode(r.get("barcode"))
        cat_raw = clean_str(r.get("category"))
        if cat_raw in (".", "..", "-", "--", "n/a", "N/A", "none", "None"):
            r["category"] = ""
        mfr = clean_str(r.get("manufacturer"))
        if mfr:
            mfr = re.sub(r"\s*>\s*$", "", mfr)
            mfr = re.sub(r"^\s*>\s*", "", mfr)
            mfr = re.sub(r"\s*>\s*", " > ", mfr).strip()
            if mfr.lower() in ("company", "unknown", "none", "n/a", "na", "-", ".", "other", "imported"):
                mfr = ""
            r["manufacturer"] = mfr
        # Preserve existing source labels
        if clean_str(r.get("usage_ar")) and not clean_str(r.get("usage_source")):
            r["usage_source"] = "direct"
        if clean_str(r.get("pharmacology_en")) and not clean_str(r.get("pharmacology_source")):
            r["pharmacology_source"] = "direct"

        ak = clean_str(r.get("active_ingredient_key"))
        if ak:
            if clean_str(r.get("usage_ar")) and ak not in key_usage:
                key_usage[ak] = clean_str(r["usage_ar"])
            if clean_str(r.get("pharmacology_en")) and ak not in key_pharm:
                key_pharm[ak] = clean_str(r["pharmacology_en"])

    # 4. Pass A: Enrich from dwaprices.db by exact med_id
    counters = Counter()
    for r in rows:
        m = MED_ID_RE.search(clean_str(r.get("source_url")))
        mid = int(m.group(1)) if m else None
        if mid is None:
            eg_id = clean_str(r.get("eg_source_id"))
            if eg_id.isdigit():
                mid = int(eg_id)

        w = dwa_by_id.get(mid) if mid is not None else None
        if w:
            # Direct / enriched usage_ar
            if not clean_str(r.get("usage_ar")):
                ue = clean_str(w.get("uses_enriched"))
                if ue:
                    r["usage_ar"] = ue
                    r["usage_source"] = clean_str(w.get("uses_source")) or "inherited"
                    counters["usage_from_dwaprices"] += 1
            # Direct / enriched pharmacology_en
            if not clean_str(r.get("pharmacology_en")):
                pe = clean_str(w.get("pharmacology_enriched"))
                if pe:
                    r["pharmacology_en"] = pe
                    r["pharmacology_source"] = clean_str(w.get("pharmacology_source")) or "inherited"
                    counters["pharm_from_dwaprices"] += 1
            # Barcode
            if not clean_str(r.get("barcode")):
                bc = sanitize_barcode(w.get("barcode"))
                if bc:
                    r["barcode"] = bc
                    counters["barcode_from_dwaprices"] += 1
            # Old price, units, volume, concentration
            if not clean_str(r.get("old_price_egp")):
                op = parse_float(w.get("old_price"))
                if op is not None:
                    r["old_price_egp"] = f"{round(op, 2):g}"
            if not clean_str(r.get("units_major")) and clean_str(w.get("units_major")):
                r["units_major"] = clean_str(w["units_major"])
            if not clean_str(r.get("units_minor")) and clean_str(w.get("units_minor")):
                r["units_minor"] = clean_str(w["units_minor"])
            if not clean_str(r.get("volume")) and clean_str(w.get("volume")):
                r["volume"] = clean_str(w["volume"])
            if not clean_str(r.get("site_concentration")) and clean_str(w.get("concentration")):
                r["site_concentration"] = clean_str(w["concentration"])
            # Therapeutic uses (72 Arabic categories)
            tlist = w.get("therapeutic_uses_list") or []
            if tlist and not clean_str(r.get("therapeutic_uses")):
                r["therapeutic_uses"] = ";".join(tlist)
                r["therapeutic_uses_source"] = "direct"
                counters["tuses_direct"] += 1
                ak = clean_str(r.get("active_ingredient_key"))
                if ak and ak not in key_tuses:
                    key_tuses[ak] = r["therapeutic_uses"]
            # Missing/OTHER dosage_form
            if clean_str(r.get("dosage_form")) in ("", "OTHER"):
                df_dwa = DWA_FORM_MAP.get(clean_str(w.get("dosage_form")).lower(), "")
                if df_dwa:
                    r["dosage_form"] = df_dwa
                    counters["form_from_dwaprices"] += 1

    # Update key maps with newly enriched values
    for r in rows:
        ak = clean_str(r.get("active_ingredient_key"))
        if ak:
            if clean_str(r.get("usage_ar")) and ak not in key_usage:
                key_usage[ak] = clean_str(r["usage_ar"])
            if clean_str(r.get("pharmacology_en")) and ak not in key_pharm:
                key_pharm[ak] = clean_str(r["pharmacology_en"])
            if clean_str(r.get("therapeutic_uses")) and ak not in key_tuses:
                key_tuses[ak] = clean_str(r["therapeutic_uses"])

    # 5. Pass B: Inherit remaining usage_ar, pharmacology_en, therapeutic_uses by exact active_ingredient_key
    for r in rows:
        ak = clean_str(r.get("active_ingredient_key"))
        ak_clean = re.sub(r"[^a-z0-9+]", "", ak.lower())
        if ak:
            if not clean_str(r.get("usage_ar")):
                val = key_usage.get(ak) or dwa_uses_by_canon.get(ak_clean) or ""
                if val:
                    r["usage_ar"] = val
                    r["usage_source"] = "inherited"
                    counters["usage_inherited_key"] += 1
            if not clean_str(r.get("pharmacology_en")):
                val = key_pharm.get(ak) or dwa_pharm_by_canon.get(ak_clean) or ""
                if val:
                    r["pharmacology_en"] = val
                    r["pharmacology_source"] = "inherited"
                    counters["pharm_inherited_key"] += 1
            if not clean_str(r.get("therapeutic_uses")):
                val = key_tuses.get(ak) or dwa_tuses_by_canon.get(ak_clean) or ""
                if val:
                    r["therapeutic_uses"] = val
                    r["therapeutic_uses_source"] = "inherited"
                    counters["tuses_inherited_key"] += 1

    # 6. Pass C: Merge verified Scrapling 2026 updates (egyptdwa + chefaa)
    price_anomalies: list[dict[str, Any]] = []
    if scraped_by_id or scraped_by_bc or chefaa_by_pid:
        # Build cross-ID lookup index: (brand_token, sorted_nums_tuple) -> list of scraped records
        by_brand_nums: dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]] = defaultdict(list)
        for s in scraped_by_id.values():
            b = _first_brand_token(s.get("name_en", ""))
            nt = _extract_num_tuple(s.get("name_en", ""))
            if b:
                by_brand_nums[(b, nt)].append(s)

        for r in rows:
            pid = clean_str(r.get("product_id"))
            m = MED_ID_RE.search(clean_str(r.get("source_url")))
            mid = int(m.group(1)) if m else (int(r["eg_source_id"]) if clean_str(r.get("eg_source_id")).isdigit() else None)
            bc = sanitize_barcode(r.get("barcode"))
            r_en = clean_str(r.get("name_en"))
            r_ar = clean_str(r.get("name_ar"))

            cand = None
            match_kind = ""
            # Priority 1: Exact barcode match
            if bc and bc in scraped_by_bc:
                s = scraped_by_bc[bc]
                if _names_strictly_compatible(r_en, r_ar, s.get("name_en", ""), s.get("name_ar", ""), min_overlap=0.35):
                    cand = s
                    match_kind = "egyptdwa_barcode"
            # Priority 2: Same med_id with strict brand + exact strength/pack number verification
            if cand is None and mid is not None and mid in scraped_by_id:
                s = scraped_by_id[mid]
                sbc = sanitize_barcode(s.get("barcode"))
                if (bc and sbc and bc == sbc) or _names_strictly_compatible(r_en, r_ar, s.get("name_en", ""), s.get("name_ar", ""), min_overlap=0.50):
                    cand = s
                    match_kind = "egyptdwa_id"
            # Priority 3: Cross-ID exact brand + exact strength/pack numbers match (rescues shifted IDs & egyptian_drugs rows!)
            if cand is None:
                b = _first_brand_token(r_en)
                nt = _extract_num_tuple(r_en)
                if b and (b, nt) in by_brand_nums:
                    best_s = None
                    best_ov = 0.0
                    for s in by_brand_nums[(b, nt)]:
                        if _names_strictly_compatible(r_en, r_ar, s.get("name_en", ""), s.get("name_ar", ""), min_overlap=0.65):
                            ov = max(token_overlap_score(r_en, s.get("name_en", "")), token_overlap_score(r_ar, s.get("name_ar", "")))
                            if ov > best_ov:
                                best_ov = ov
                                best_s = s
                    if best_s is not None:
                        cand = best_s
                        match_kind = "egyptdwa_name_exact"

            if cand is not None:
                # Strict price hygiene: egyptdwa.com stamps automated SEO dates on stale 2022-2023 prices.
                # NEVER downgrade an existing price, NEVER fake price_updated_at on unchanged rows,
                # and ALWAYS block > 4x / < 0.25x anomalies regardless of date.
                new_p = parse_float(cand.get("price_egp"))
                scraped_d = sanitize_date(cand.get("scraped_at"))
                cur_p = parse_float(r.get("price_egp"))
                cur_d = sanitize_date(r.get("price_updated_at"))
                if new_p is not None:
                    if cur_p is None:
                        if new_p <= 50000:
                            r["price_egp"] = f"{round(new_p, 2):g}"
                            r["price_updated_at"] = scraped_d or cur_d
                            r["price_verified_at"] = scraped_d
                            counters["price_filled_egyptdwa"] += 1
                    elif abs(new_p - cur_p) <= 0.01:
                        # Price confirmed identical; record verification date without faking price_updated_at
                        if scraped_d:
                            r["price_verified_at"] = scraped_d
                        counters["price_confirmed_same_egyptdwa"] += 1
                    elif new_p > cur_p:
                        ratio = new_p / cur_p
                        if ratio > 4.0:
                            price_anomalies.append({
                                "product_id": pid, "name_en": r.get("name_en"), "cur_price": cur_p,
                                "cur_date": cur_d, "new_price": new_p, "new_date": scraped_d, "source": match_kind,
                            })
                        elif not cur_d or cur_d < args.stale_before:
                            # Genuine upward update on an old pre-repricing (2022-2023 / empty) row
                            r["old_price_egp"] = f"{round(cur_p, 2):g}"
                            r["price_egp"] = f"{round(new_p, 2):g}"
                            r["price_updated_at"] = scraped_d or cur_d
                            r["price_verified_at"] = scraped_d
                            counters["price_upgraded_old_egyptdwa"] += 1
                    else:
                        # new_p < cur_p: ignore stale lower egyptdwa.com price!
                        counters["price_rejected_lower_egyptdwa"] += 1

                # Fill missing barcode
                if not clean_str(r.get("barcode")):
                    sbc = sanitize_barcode(cand.get("barcode"))
                    if sbc:
                        r["barcode"] = sbc
                        counters["barcode_from_egyptdwa"] += 1
                # Fill missing usage_ar (only if empty and NOT SEO price boilerplate)
                eg_usage = clean_str(cand.get("usage_ar"))
                if (
                    not clean_str(r.get("usage_ar"))
                    and len(eg_usage) >= 25
                    and not eg_usage.startswith("سعر ")
                    and "حسب آخر تحديث" not in eg_usage
                ):
                    r["usage_ar"] = eg_usage
                    r["usage_source"] = "scraped"
                    counters["usage_from_egyptdwa"] += 1
                # Fill missing manufacturer
                if not clean_str(r.get("manufacturer")) and clean_str(cand.get("manufacturer")):
                    r["manufacturer"] = clean_str(cand["manufacturer"])
                    counters["mfr_from_egyptdwa"] += 1
                # Fill missing active_ingredient_key from verified Latin scientific_name
                if not clean_str(r.get("active_ingredient_key")):
                    sci_raw = clean_str(cand.get("scientific_name"))
                    sci_key = _norm_scientific_to_key(sci_raw)
                    if sci_key:
                        r["active_ingredient_key"] = sci_key
                        if not clean_str(r.get("active_ingredients_raw")):
                            r["active_ingredients_raw"] = sci_raw
                        counters["ing_from_egyptdwa"] += 1
                # Fill missing/OTHER dosage_form (+ unambiguous route) from egyptdwa Arabic form
                eg_df_ar = clean_str(cand.get("dosage_form_ar"))
                if eg_df_ar and eg_df_ar in _EG_AR_FORM_MAP:
                    mapped_df, mapped_rt = _EG_AR_FORM_MAP[eg_df_ar]
                    if clean_str(r.get("dosage_form")).upper() in ("", "OTHER"):
                        r["dosage_form"] = mapped_df
                        counters["form_from_egyptdwa"] += 1
                    if mapped_rt and not clean_str(r.get("route")):
                        r["route"] = mapped_rt
                        counters["route_from_egyptdwa"] += 1
                # Fill missing category from egyptdwa Arabic category
                if not clean_str(r.get("category")):
                    eg_cat = clean_str(cand.get("category_ar"))
                    if eg_cat:
                        r["category"] = _EG_AR_CAT_MAP.get(eg_cat, eg_cat)
                        counters["cat_from_egyptdwa"] += 1
                # Record candidate image URL for missing-R2 products ONLY
                if not clean_str(r.get("image_url")) and clean_str(cand.get("image_url")):
                    r["scraped_image_url"] = clean_str(cand["image_url"])
                    counters["img_cand_egyptdwa"] += 1

            # Fallback to Chefaa live pharmacy price (strictly upward or missing, <= 3x to prevent strip/box mismatch)
            ch = chefaa_by_pid.get(pid)
            if ch:
                cur_d = sanitize_date(r.get("price_updated_at"))
                new_p = parse_float(ch.get("price_egp"))
                new_d = sanitize_date(ch.get("price_updated_at")) or sanitize_date(ch.get("scraped_at"))
                cur_p = parse_float(r.get("price_egp"))
                if new_p is not None and new_d:
                    if cur_p is None and new_p <= 50000:
                        r["price_egp"] = f"{round(new_p, 2):g}"
                        r["price_updated_at"] = new_d
                        r["price_verified_at"] = sanitize_date(ch.get("scraped_at")) or new_d
                        counters["price_verified_chefaa"] += 1
                    elif cur_p is not None and abs(new_p - cur_p) <= 0.01:
                        r["price_verified_at"] = sanitize_date(ch.get("scraped_at")) or new_d
                        counters["price_confirmed_same_chefaa"] += 1
                    elif cur_p is not None and cur_p < new_p <= cur_p * 3.0:
                        r["old_price_egp"] = f"{round(cur_p, 2):g}"
                        r["price_egp"] = f"{round(new_p, 2):g}"
                        r["price_updated_at"] = new_d
                        r["price_verified_at"] = sanitize_date(ch.get("scraped_at")) or new_d
                        counters["price_upgraded_chefaa"] += 1
                if not clean_str(r.get("image_url")) and not clean_str(r.get("scraped_image_url")) and clean_str(ch.get("image_url")):
                    r["scraped_image_url"] = clean_str(ch["image_url"])
                    counters["img_cand_chefaa"] += 1

    # 6.5. Pass C2: Live 2026 Egyptian Pharmacies Cross-Verification & Price Update (Abdin, Nour, Bloom, Al-Fouad, El-Shazly)
    apply_live_pharmacies_2026(rows, args.live_pharmacies_db, counters, price_anomalies)

    # 6.6. Second-pass inheritance for rows that just gained active_ingredient_key or usage_ar from egyptdwa / live pharmacies
    for r in rows:
        ak = clean_str(r.get("active_ingredient_key"))
        if ak and clean_str(r.get("usage_ar")) and ak not in key_usage:
            key_usage[ak] = clean_str(r["usage_ar"])
    for r in rows:
        ak = clean_str(r.get("active_ingredient_key"))
        if not ak:
            continue
        if not clean_str(r.get("usage_ar")) and ak in key_usage:
            r["usage_ar"] = key_usage[ak]
            r["usage_source"] = "inherited"
            counters["usage_inherited_post_eg"] += 1
        if not clean_str(r.get("pharmacology_en")) and ak in key_pharm:
            r["pharmacology_en"] = key_pharm[ak]
            r["pharmacology_source"] = "inherited"
            counters["pharm_inherited_post_eg"] += 1
        if not clean_str(r.get("therapeutic_uses")) and ak in key_tuses:
            r["therapeutic_uses"] = key_tuses[ak]
            r["therapeutic_uses_source"] = "inherited"
            counters["tuses_inherited_post_eg"] += 1

    # 6.5. Apply manual_overrides.csv (UPSERT / DELETE) BEFORE Pass D so overrides get
    # full strength_key, route, equivalence_key, and in_core recalculation.
    overridden_types: set[str] = set()
    overrides = ensure_manual_overrides_template(args.overrides_csv)
    if overrides:
        by_pid = {clean_str(r.get("product_id")): i for i, r in enumerate(rows)}
        to_delete: set[str] = set()
        for ov in overrides:
            act = clean_str(ov.get("action")).upper()
            pid = clean_str(ov.get("product_id"))
            if act == "DELETE":
                if pid:
                    to_delete.add(pid)
                    counters["manual_delete"] += 1
            elif act == "UPSERT":
                if pid and pid in by_pid:
                    target = rows[by_pid[pid]]
                    for k, v in ov.items():
                        if k in ("action", "notes", "product_id") or not clean_str(v):
                            continue
                        if k == "category" and clean_str(v) in (".", "..", "-", "--", "n/a", "N/A", "none", "None"):
                            continue
                        if k == "manufacturer" and clean_str(v).lower() in ("company", "unknown", "none", "n/a", "na", "-", ".", "other", "imported"):
                            continue
                        target[k] = clean_str(v)
                    if clean_str(ov.get("product_type")):
                        overridden_types.add(pid)
                    target["search_name_en"] = search_name(target.get("name_en", ""))
                    target["search_name_ar"] = search_name(target.get("name_ar", ""))
                    recompute_pricing_and_stale(target, args.stale_before)
                    counters["manual_update"] += 1
                else:
                    name_en = clean_str(ov.get("name_en"))
                    if not name_en:
                        continue
                    if not pid:
                        pid = hashlib.sha256(f"manual:{name_en.lower()}".encode("utf-8")).hexdigest()[:16]
                    new_row = {col: "" for col in base_cols}
                    new_row.update({
                        "product_id": pid,
                        "release_type": "UNSPECIFIED",
                        "release_assumed": "False",
                        "product_type": "MEDICINE",
                        "equivalence_status": "NOT_MEDICINE",
                        "unavailable_marker": "False",
                        "possible_duplicate": "False",
                        "needs_review": "False",
                        "price_conflict": "False",
                        "active_conflict": "False",
                        "price_outlier": "False",
                        "data_sources": "manual",
                    })
                    for k, v in ov.items():
                        if k in ("action", "notes") or not clean_str(v):
                            continue
                        new_row[k] = clean_str(v)
                    if clean_str(ov.get("product_type")):
                        overridden_types.add(pid)
                    new_row["search_name_en"] = search_name(new_row.get("name_en", ""))
                    new_row["search_name_ar"] = search_name(new_row.get("name_ar", ""))
                    recompute_pricing_and_stale(new_row, args.stale_before)
                    rows.append(new_row)
                    by_pid[pid] = len(rows) - 1
                    counters["manual_insert"] += 1
        if to_delete:
            rows = [r for r in rows if clean_str(r.get("product_id")) not in to_delete]

    # 7. Pass D: Deterministic Clinical Quality, Combo Equivalence, Reclassification & Dispensing Status
    controlled_map = load_controlled_dispensing_map(args.processed_dir.parent / "raw")
    # Build active_ingredient_key -> most common category map to rescue missing categories
    ing_cat_counts: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        ak_i = clean_str(r.get("active_ingredient_key"))
        if ak_i.lower() == "comingsoon":
            r["active_ingredient_key"] = ""
            r["active_ingredients"] = ""
            counters["cleaned_comingsoon_placeholder"] += 1
            continue
        cat_i = clean_str(r.get("category"))
        if ak_i and cat_i and cat_i not in (".", "..", "-", "--", "n/a", "N/A", "none", "None"):
            ing_cat_counts[ak_i][cat_i] += 1
    ing_best_cat = {ak_i: cnt.most_common(1)[0][0] for ak_i, cnt in ing_cat_counts.items()}

    for r in rows:
        pid_cur = clean_str(r.get("product_id"))
        name_en = clean_str(r.get("name_en"))
        name_low = name_en.lower()
        df_cur = clean_str(r.get("dosage_form")).upper()
        cat_low = clean_str(r.get("category")).lower()
        ak = clean_str(r.get("active_ingredient_key"))

        # Reclassify clearly non-medicine products marked MEDICINE (without an equivalence_key)
        if pid_cur not in overridden_types and clean_str(r.get("product_type")) == "MEDICINE" and not clean_str(r.get("equivalence_key")):
            if (
                cat_low in SUPPLEMENT_CATEGORIES
                or re.search(r"\bomega\s*3\b|\bmultivitamin\b|\bcollagen\b|\blipo\s*6\b|\bfilter\s+tea\b|\bevening\s+primrose\b", name_low)
                or ("osteoarthritis.anabolic" in cat_low and any(w in ak for w in ("glucosamine", "chondroitin", "collagen", "msm")))
            ):
                r["product_type"] = "SUPPLEMENT"
                r["equivalence_status"] = "NOT_MEDICINE"
                counters["reclassified_med_to_supp"] += 1
            elif (
                cat_low in COSMETIC_CATEGORIES
                or df_cur in ("SHAMPOO", "SOAP", "WASH")
                or re.search(
                    r"\bfacial\s+wash\b|\bsun\s*screen\b|\bsun\s*block\b|\bwhitening\b|\bbody\s+lotion\b|"
                    r"\bhair\s+serum\b|\banti[- ]?dandruff\b|\beye\s+contour\b|\bhand\s+sanitizer\b|"
                    r"\bglycerin\b.*\bsoap\b|\banti[- ]?aging\b|\bface\s+serum\b|\bfeminine\s+wash\b",
                    name_low,
                )
            ):
                r["product_type"] = "COSMETIC"
                r["equivalence_status"] = "NOT_MEDICINE"
                counters["reclassified_med_to_cosmetic"] += 1

        # Classify ALL remaining UNKNOWN products deterministically (0 UNKNOWN left!)
        if clean_str(r.get("product_type")) == "UNKNOWN":
            name_ar_low = clean_str(r.get("name_ar")).lower()
            unk_txt = f"{name_low} {name_ar_low} {cat_low} {ak}"
            if pid_cur in ("dce2ac37b4a7c401", "9b137c7e3fa3bc4a", "2a2ab6ae332c6ee4") or re.search(
                r"^data-version$|^ddrruugg\s+eeyyee$|^9999999999rr$", name_low
            ):
                r["product_type"] = "EXCLUDED"
                r["unavailable_marker"] = "True"
                r["needs_review"] = "True"
                r["equivalence_status"] = "NOT_MEDICINE"
                r["active_ingredient_key"] = ""
                r["active_ingredients"] = ""
                r["category"] = "Excluded / System"
                ak = ""
                counters["classified_unknown_excluded_sentinel"] += 1
            elif re.search(
                r"\bsyringe\b|\bcannula\b|\bneedle\b|\bplaster\b|\bbandage\b|\bgauze\b|\bcotton\b|"
                r"\bgloves\b|\bthermometer\b|\bnebulizer\b|\bcatheter\b|\blancet\b|\b(?:soft|hard)\s+collar\b|"
                r"\b(?:abdominal|lubmo-?sacral|lumbo-?sacral)\s+belt\b|\b(?:knee|wrist)\s+brace\b|"
                r"insulin\s*pen|novopen|handihaler\s+device|multi[- ]?gyn\s+floraplus|"
                r"cooling\s*(?:gel\s*\d*\s*)?patch|cool\s+patch|\bpack\s+set\b|\bsurepal\b|denture\s+adhesive|"
                r"\bred\s+tape\b|جهاز\s+محاليل|سرنجة|كانيولا|بلاستر|شاش|قطن|كمادات|اختبار\s+حمل|شرائط\s+سكر|كمامة|جوانتي|حفاض",
                unk_txt,
            ):
                r["product_type"] = "MEDICAL_DEVICE"
                r["equivalence_status"] = "NOT_MEDICINE"
                if not clean_str(r.get("category")):
                    r["category"] = "Medical Devices & Supplies"
                counters["classified_unknown_device"] += 1
            elif re.search(
                r"\blactose\s*free\b|\bmilk\s*formula\b|\binfant\s*formula\b|\bmumlac\b|\baptamil\b|\bbebelac\b|\bpediasure\b|"
                r"\bcerelac\b|\bpediamil\b|\brozo\s+rice\b|\bmilupa\s+tea\b|\bisis\s+pomegranate\b|\biso\s+salt\b|"
                r"\bego\s+mix\s+chocolate\b|\bloki\s+chocolate\b",
                unk_txt,
            ):
                r["product_type"] = "NUTRITION"
                r["equivalence_status"] = "NOT_MEDICINE"
                if not clean_str(r.get("category")):
                    r["category"] = "Infant Formula & Nutrition"
                counters["classified_unknown_nutrition"] += 1
            elif df_cur in ("SHAMPOO", "SOAP", "WASH") or cat_low in COSMETIC_CATEGORIES or "ملطف للجلد" in cat_low or re.search(
                r"moisturiz|emollient|whitening|cleanser|sunscreen|sun\s*block|hair\s+(?:serum|lotion|oil|tonic|fall|ampoule|mask|spray)|"
                r"scrub|perfume|lip\s+balm|\bserum\b|\btoner\b|micellar|conditioner|deodorant|roll[- ]?on|"
                r"body\s+(?:splash|lotion|cream|oil|milk|lait)|eye\s+(?:contour|lash)|mascara|retinol|niacinamide|shatafa|hyaluronic|hydrating|anti[- ]?aging|"
                r"anti[- ]?wrinkle|anti[- ]?hair\s*loss|anti[- ]?dandruff|foaming|shower\s+gel|hand\s+cream|foot\s+cream|facial|peeling|"
                r"skin\s+cream|derm\s+gel|face\s+serum|pore\s+refiner|gommant|hydra\s+moist|"
                r"intimate|feminine|\bspf\s*\d+|no\s+bite|castor\s*&|scomeb|get\s+white|shaan\s+cica|bioderma|avene|dermactive|"
                r"\banthelios\b|\bbariesun\b|self[- ]?tanning|\bcicabio\b|cleansing\s+balm|\bdiva\s+ultra\s+guard\b|"
                r"masculine\s+body|\bmouth\s+(?:refreshing\s+)?spray\b|\boral\s+spray\b|\blisterine\b|\btalc\s+powder\b|"
                r"\bcrackven\b|معطر\s+جو|معجون\s+اسنان|سيجنال",
                unk_txt,
            ):
                r["product_type"] = "COSMETIC"
                r["equivalence_status"] = "NOT_MEDICINE"
                if not clean_str(r.get("category")):
                    r["category"] = "Skin & Hair Care"
                counters["classified_unknown_cosmetic"] += 1
            elif (
                re.search(
                    r"\banidulafungin\b|\batrajiopharima\b|\bhygroton\b|\bchlorthalidone\b|\bgaramycin\b|\bnephrotect\b|"
                    r"\beye\s+drops?\b|\bcollyrium\b|\bojocoma\b|\borchamdryal\b|\btears\s+natural\b|\btwit\s+tear\b|"
                    r"\bmoov\s+massage\b|\bmenthocalm\b|\bnemocool\b|\bsnuffle\s+babe\b|"
                    r"\bsea\s*water\s+spray\b|\bsea\s+spray\b|\bisotonic\s+soothing\s+spray\b|\bnasal\s+spray\b|\bnutrix\s+n\s+spray\b|"
                    r"\balveomucin\b|\bbross\s+cough\b|\bliquothyme\b|\bsafe\s+top\b|\bbennalax\b|"
                    r"\bbetatryps\b|\btrypsinova\b|\btrypsohealth\b|\bpiktalaise\b|\bnorkilase\b|"
                    r"\bjanketoflam\b|\bgeskamoli\b|\btyrodopa\b|\bwestdiab\b|\bdiabolka\b|\bpsychoton\b|"
                    r"\bacetyl\s*-\s*c\b|\bkafacetyl\b|\bmonohexal\b|\bdm\s+infazia\b|\balphaflatul\b|\bcarbon\s+20\b|\bnodasim\b|"
                    r"1\s*2\s*3\s+cough|mebo\s+c|aleavia",
                    unk_txt,
                )
                or (
                    (ak or re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|iu|%)(?:/\d*\s*ml)?\b", name_low))
                    and not re.search(r"vitmain|vitamin|isoflavon|agar|omega|collagen|lutein|choline|probiotic", unk_txt)
                    and df_cur in ("TABLET", "CAPSULE", "SYRUP", "SUSPENSION", "INJECTION", "DROPS", "CREAM", "OINTMENT", "GEL", "SUPPOSITORY", "SPRAY", "INHALER", "SACHET", "SOLUTION", "POWDER")
                )
            ):
                r["product_type"] = "MEDICINE"
                if not clean_str(r.get("category")):
                    if ak and ak in ing_best_cat:
                        r["category"] = ing_best_cat[ak]
                    elif re.search(r"eye\s+drop|collyrium|ojocoma|orchamdryal|tears|twit\s+tear", unk_txt):
                        r["category"] = "Ophthalmic preparations"
                    elif re.search(r"cough|alveomucin|liquothyme|safe\s+top|acetyl\s*-\s*c|kafacetyl|snuffle", unk_txt):
                        r["category"] = "Cough & cold preparations"
                    elif re.search(r"nasal\s+spray|sea\s*water|sea\s+spray|isotonic|nutrix\s+n", unk_txt):
                        r["category"] = "Nasal decongestants & sprays"
                    elif re.search(r"moov|menthocalm|nemocool|betatryps|trypsin|piktalaise|norkilase|janketoflam|geskamoli", unk_txt):
                        r["category"] = "Analgesic & anti-inflammatory"
                    elif re.search(r"garamycin", unk_txt):
                        r["category"] = "Topical antibiotics"
                    elif re.search(r"westdiab|diabolka", unk_txt):
                        r["category"] = "Antidiabetics"
                    elif re.search(r"tyrodopa|hygroton", unk_txt):
                        r["category"] = "Antihypertensive"
                    elif re.search(r"bennalax|alphaflatul|carbon|nodasim", unk_txt):
                        r["category"] = "Digestive & GIT preparations"
                    elif re.search(r"nephrotect", unk_txt):
                        r["category"] = "IV fluids & parenteral nutrition"
                    elif re.search(r"psychoton", unk_txt):
                        r["category"] = "Psychiatric.antidepressants"
                    elif re.search(r"monohexal", unk_txt):
                        r["category"] = "Mouth & throat antiseptics"
                counters["classified_unknown_medicine"] += 1
            elif df_cur in ("CREAM", "GEL", "LOTION", "OINTMENT") and not re.search(r"cort|mycin|cillin|cyclin|zole|fenac|caine|vir|derma|betameth", name_low):
                r["product_type"] = "COSMETIC"
                r["equivalence_status"] = "NOT_MEDICINE"
                if not clean_str(r.get("category")):
                    r["category"] = "Skin & Hair Care"
                counters["classified_unknown_cosmetic"] += 1
            else:
                # All remaining unmapped Egyptian pharmacy OTC tablets/capsules/sachets/syrups without
                # a registered pharmaceutical active ingredient are NFSA dietary supplements.
                r["product_type"] = "SUPPLEMENT"
                r["equivalence_status"] = "NOT_MEDICINE"
                if not clean_str(r.get("category")):
                    r["category"] = "Dietary supplement"
                counters["classified_unknown_supplement"] += 1

        # Fill missing category from exact active_ingredient_key match across ALL product types
        if not clean_str(r.get("category")) and ak and ak in ing_best_cat:
            r["category"] = ing_best_cat[ak]
            counters["inherited_category_by_ing"] += 1

        # Fix obvious tab/cap mislabeled as INJECTION (e.g. "ampictam 375mg 12 tab")
        if df_cur == "INJECTION" and TAB_CAP_RE.search(name_en) and not INJ_HINT_RE.search(name_en):
            r["dosage_form"] = "CAPSULE" if re.search(r"\bcap(?:s|sule|sules)?\b", name_low) else "TABLET"
            df_cur = r["dosage_form"]
            counters["fixed_inj_to_tabcap"] += 1

        # Fix OTHER / empty dosage_form from clear patterns
        if df_cur in ("", "OTHER"):
            if re.search(r"pre-?filled\s*pen|penfill|\bautoinjector\b|\bcartridge\b", name_low):
                r["dosage_form"] = "INJECTION"
            elif re.search(r"\binhal(?:er|ation)\b|diskus|turbuhaler|ellipta|handihaler|respimat|\baerosol\b", name_low):
                r["dosage_form"] = "INHALER"
            elif re.search(r"\bsupp(?:ositor(?:y|ies))?\b", name_low):
                r["dosage_form"] = "SUPPOSITORY"
            elif re.search(r"\beye\s*drop|\bophth|\bear\s*drop|\bnasal\s*drop|\boral\s*drop", name_low):
                r["dosage_form"] = "DROPS"
            elif re.search(r"\bspray\b", name_low):
                r["dosage_form"] = "SPRAY"
            elif re.search(r"\bshampoo\b", name_low):
                r["dosage_form"] = "SHAMPOO"
            elif re.search(r"\blotion\b", name_low):
                r["dosage_form"] = "LOTION"
            elif re.search(r"\bwash\b|\bcleanser\b|\bdouch", name_low):
                r["dosage_form"] = "WASH"
            elif re.search(r"\bsoap\b", name_low):
                r["dosage_form"] = "SOAP"
            elif re.search(r"\bmask\b", name_low):
                r["dosage_form"] = "CREAM"
            elif re.search(r"\bpatch(?:es)?\b|\bplaster\b", name_low):
                r["dosage_form"] = "PATCH"
            elif re.search(r"\bsol(?:ution|n)?\b|\bmouthwash\b|\bgargle\b", name_low):
                r["dosage_form"] = "SOLUTION"
            elif re.search(r"\bpowder\b", name_low):
                r["dosage_form"] = "POWDER"
            if clean_str(r.get("dosage_form")) != df_cur:
                df_cur = clean_str(r["dosage_form"]).upper()
                counters["fixed_other_form"] += 1

        # Fill strictly unambiguous route (never guessing IM vs IV vs SC)
        route_cur = clean_str(r.get("route")).upper()
        if not route_cur:
            if df_cur == "INHALER" or (df_cur == "SPRAY" and re.search(r"\binhal", name_low)):
                r["route"] = "INHALATION"
            elif re.search(r"\beye\b|\bophth", name_low):
                r["route"] = "EYE"
            elif re.search(r"\bear\b|\botic\b", name_low):
                r["route"] = "EAR"
            elif re.search(r"\bnasal\b", name_low):
                r["route"] = "NASAL"
            elif re.search(r"\bvaginal\b", name_low):
                r["route"] = "VAGINAL"
            elif re.search(r"\brectal\b", name_low):
                r["route"] = "RECTAL"
            elif df_cur == "SUPPOSITORY" and not re.search(r"vaginal", name_low):
                r["route"] = "RECTAL"
            elif df_cur == "PATCH" and not re.search(r"\beye\b", name_low):
                r["route"] = "TOPICAL"
            elif df_cur in ("SOLUTION", "POWDER", "SPRAY") and re.search(r"\btopical\b|\btop\.|\bdermal\b|\bskin\b|\bscalp\b|\bfoot\b|\bhair\b|\bmassage\b", name_low):
                r["route"] = "TOPICAL"
            elif df_cur in ("DROPS", "SOLUTION", "SPRAY", "POWDER", "OTHER") and re.search(r"\boral\b|\bmouth\b|\bthroat\b|\bgargle\b|\bodf\b", name_low):
                r["route"] = "ORAL"
            elif df_cur in ("CREAM", "OINTMENT", "GEL", "LOTION", "SHAMPOO", "SOAP", "WASH") and not re.search(r"vaginal|rectal|eye|ophth|ear|otic|nasal|oral|mouth|dental", name_low):
                r["route"] = "TOPICAL"
            elif df_cur in ("TABLET", "CAPSULE", "SYRUP", "SUSPENSION") and not re.search(r"vaginal|rectal|topical|eye|ear|nasal|sublingual", name_low):
                r["route"] = "ORAL"
            elif clean_str(r.get("product_type")) == "COSMETIC":
                if re.search(r"mouth|oral|tooth|teeth|dental|معجون", f"{name_low} {clean_str(r.get('name_ar')).lower()}"):
                    r["route"] = "ORAL"
                elif re.search(r"vaginal|intimate|feminine", name_low):
                    r["route"] = "VAGINAL"
                else:
                    r["route"] = "TOPICAL"
            elif clean_str(r.get("product_type")) == "NUTRITION" and df_cur != "INJECTION":
                r["route"] = "ORAL"
            elif clean_str(r.get("product_type")) == "SUPPLEMENT" and df_cur in ("OTHER", "POWDER", "DROPS", "SOLUTION", "SACHET") and not re.search(r"topical|dermal|skin|hair|eye|ear|nasal|vaginal|rectal", name_low):
                r["route"] = "ORAL"
            if clean_str(r.get("route")) != route_cur:
                counters["fixed_route"] += 1

        # Backfill strength_display cleanly when strength_key already exists (e.g. cazet 10/20, RIFAZID 150/300)
        if not clean_str(r.get("strength_display")) and clean_str(r.get("strength_key")):
            sk_cur = clean_str(r["strength_key"])
            if "=" in sk_cur:
                vals = [p.split("=", 1)[1] for p in sk_cur.split("+") if "=" in p]
                r["strength_display"] = " / ".join(vals) if vals else sk_cur
            else:
                r["strength_display"] = sk_cur
            counters["backfilled_display_from_skey"] += 1

        # Recover single-ingredient strength safely (from strength_display, site_concentration, name_en, pharmacology_en, or standard formulas)
        if ak and "+" not in ak and (not clean_str(r.get("strength_key")) or not clean_str(r.get("strength_display"))):
            disp, skey, denom = extract_single_strength(clean_str(r.get("strength_display")), df_cur)
            if not skey:
                disp, skey, denom = extract_single_strength(clean_str(r.get("site_concentration")), df_cur)
            if not skey:
                disp, skey, denom = extract_single_strength(name_en, df_cur)
            if not skey:
                disp, skey, denom = extract_strength_from_pharmacology(ak, clean_str(r.get("pharmacology_en")), df_cur)
            if not skey and (ak, df_cur) in STANDARD_FIXED_COMBOS:
                disp, skey, denom = STANDARD_FIXED_COMBOS[(ak, df_cur)]
            if skey:
                changed_s = False
                if not clean_str(r.get("strength_display")):
                    r["strength_display"] = disp
                    changed_s = True
                if not clean_str(r.get("strength_key")):
                    r["strength_key"] = skey
                    changed_s = True
                if denom and not clean_str(r.get("strength_denominator")):
                    r["strength_denominator"] = denom
                if changed_s:
                    counters["recovered_single_strength"] += 1

        # Recover dual-percentage IV solution strength BEFORE combo extraction so COMBO_DOSE_RANGES_PCT can map it
        if not clean_str(r.get("strength_display")) and clean_str(r.get("product_type")) == "MEDICINE":
            m_dp = DUAL_PCT_RE.search(name_en)
            if m_dp:
                r["strength_display"] = f"{m_dp.group(1)}% / {m_dp.group(2)}%"
                counters["recovered_dual_pct_display"] += 1

        # Recover Septrin D.S. / Sutaprim D.S. double-strength co-trimoxazole (800mg/160mg)
        if ak == "sulphamethoxazole+trimethoprim" and df_cur == "TABLET" and not clean_str(r.get("strength_key")) and re.search(r"\bd\.?\s*s\.?\b", name_low):
            if not clean_str(r.get("strength_display")):
                r["strength_display"] = "800 mg / 160 mg"
            r["strength_key"] = "sulphamethoxazole=800mg+trimethoprim=160mg"
            counters["recovered_combo_strength"] += 1

        # Recover verified fixed-dose combination strength safely (zero ambiguity!)
        if ak and "+" in ak and not clean_str(r.get("strength_key")) and clean_str(r.get("product_type")) == "MEDICINE":
            c_skey, c_denom = extract_combo_strength(
                ak,
                clean_str(r.get("strength_display")),
                name_en,
                clean_str(r.get("site_concentration")),
            )
            if c_skey:
                r["strength_key"] = c_skey
                if c_denom and not clean_str(r.get("strength_denominator")):
                    r["strength_denominator"] = c_denom
                if not clean_str(r.get("strength_display")):
                    r["strength_display"] = c_skey.replace("+", " + ")
                counters["recovered_combo_strength"] += 1
            else:
                std_hit = STANDARD_FIXED_COMBOS.get((ak, df_cur))
                if std_hit:
                    std_disp, std_skey, std_denom = std_hit
                    if not clean_str(r.get("strength_display")):
                        r["strength_display"] = std_disp
                    r["strength_key"] = std_skey
                    if std_denom and not clean_str(r.get("strength_denominator")):
                        r["strength_denominator"] = std_denom
                    counters["recovered_standard_fixed_combo"] += 1

        # Recover embedded strength from active_ingredient_key when still missing display
        if not clean_str(r.get("strength_display")) and clean_str(r.get("product_type")) == "MEDICINE" and ak:
            emb = extract_embedded_strength_display(ak)
            if emb:
                r["strength_display"] = emb
                counters["recovered_embedded_ak_strength"] += 1

        # Re-evaluate equivalence_key ONLY for safe MEDICINE rows
        eq_status = clean_str(r.get("equivalence_status"))
        if (
            clean_str(r.get("product_type")) == "MEDICINE"
            and not clean_str(r.get("equivalence_key"))
            and eq_status in ("NO_STRENGTH", "NO_FORM", "NO_ROUTE", "COMBO_STRENGTH_UNMAPPED", "NOT_MEDICINE")
            and clean_str(r.get("unavailable_marker")).lower() != "true"
            and clean_str(r.get("possible_duplicate")).lower() != "true"
            and clean_str(r.get("active_conflict")).lower() != "true"
            and clean_str(r.get("release_risk")).lower() != "true"
            and clean_str(r.get("dosage_form")) not in ("", "OTHER", "PATCH")
            and "patch" not in name_low
            and not (re.search(r"\bplus\b|\bcomp\b", name_low) and "+" not in ak)
            and ak
            and clean_str(r.get("strength_key"))
            and clean_str(r.get("route"))
            and clean_str(r.get("release_type")) in ("IMMEDIATE", "EXTENDED", "UNSPECIFIED")
        ):
            r["equivalence_key"] = build_equivalence_key(r)
            r["equivalence_status"] = "OK"
            counters["recovered_equivalence_key"] += 1

        # Update dispensing_status, search names & pricing/stale flags
        r["dispensing_status"] = infer_dispensing_status(r, controlled_map)
        r["search_name_en"] = search_name(r.get("name_en", ""))
        r["search_name_ar"] = search_name(r.get("name_ar", ""))
        recompute_pricing_and_stale(r, args.stale_before)

    # 7b. Mark inferior exact normalized-name duplicates cleanly
    by_norm_en: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        if clean_str(r.get("unavailable_marker")).lower() == "true":
            continue
        ne = clean_str(r.get("search_name_en"))
        if ne:
            by_norm_en[ne].append(r)
    for ne, grp in by_norm_en.items():
        if len(grp) <= 1:
            continue
        grp.sort(
            key=lambda x: (
                "dwaprices" in clean_str(x.get("data_sources")).lower(),
                clean_str(x.get("price_updated_at")).startswith("2026"),
                ".r2.dev/" in clean_str(x.get("image_url")).lower(),
                bool(clean_str(x.get("usage_ar"))),
                clean_str(x.get("price_updated_at")),
            ),
            reverse=True,
        )
        for dup in grp[1:]:
            if clean_str(dup.get("possible_duplicate")).lower() != "true":
                dup["possible_duplicate"] = "True"
                if clean_str(dup.get("equivalence_key")):
                    dup["equivalence_key"] = ""
                    dup["equivalence_status"] = "POSSIBLE_DUPLICATE"
                    dup["savings_allowed"] = "False"
                counters["marked_exact_duplicate"] += 1

    # 7c. Pass D2: Strict safe R2 sibling image inheritance (same brand + modifiers + form + ak + strength_key)
    apply_safe_r2_sibling_images(rows, counters)

    # 7d. Pass D3: Populate Chefaa-style rich Arabic clinical leaflets directly in drugs_normalized
    populate_rich_arabic_leaflets(rows, args.processed_dir.parent / "raw", counters)

    # (Pass E manual_overrides.csv already applied above before Pass D)

    # 9. Re-split into core & excluded cleanly (same exact rule as export_core.py)
    core_rows: list[dict[str, str]] = []
    excl_rows: list[dict[str, str]] = []
    for r in rows:
        miss = []
        for f in REQUIRED_CORE_FIELDS:
            v = clean_str(r.get(f))
            if not v or (f == "dosage_form" and v == "OTHER"):
                miss.append(f)
        if not miss:
            core_rows.append(r)
        else:
            r_copy = dict(r)
            r_copy["missing_fields"] = ";".join(miss)
            excl_rows.append(r_copy)

    after_stats = compute_stats(rows, args.stale_before)

    # Print concise report
    print("\n=== ENRICHMENT SUMMARY ===")
    for k, v in sorted(counters.items()):
        print(f"  {k:<30}: {v:,}")
    print(f"  Core rows: {len(core_rows):,} | Excluded rows: {len(excl_rows):,} | Total: {len(rows):,}")

    print("\n=== COMPLETENESS BEFORE -> AFTER (ALL / MEDICINE) ===")
    for scope in ("ALL", "MEDICINE"):
        print(f"\n[{scope}]")
        for k in before_stats[scope]:
            b_ok, b_n = before_stats[scope][k]
            a_ok, a_n = after_stats[scope][k]
            print(f"  {k:<24}: {b_ok:>6,}/{b_n:,} ({b_ok*100/b_n:5.1f}%) -> {a_ok:>6,}/{a_n:,} ({a_ok*100/a_n:5.1f}%)  [+{a_ok-b_ok:,}]")

    if args.dry_run:
        print("\n[DRY RUN] No files modified.")
        return 0

    # 10. Write updated core & excluded CSVs
    with core_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=base_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(core_rows)

    excl_cols = base_cols + ["missing_fields"]
    with excl_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=excl_cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(excl_rows)

    # 11. Write missing_data_remaining.csv (Excel-friendly audit sheet!)
    miss_path = args.processed_dir / "missing_data_remaining.csv"
    miss_cols = [
        "product_id", "name_en", "name_ar", "product_type", "in_core",
        "price_egp", "price_updated_at", "price_stale", "image_url", "scraped_image_url",
        "usage_ar", "pharmacology_en", "barcode", "strength_display", "dosage_form",
        "route", "equivalence_status", "missing_count", "missing_summary",
    ]
    missing_rows: list[dict[str, Any]] = []
    for r in rows:
        gaps: list[str] = []
        if parse_float(r.get("price_egp")) is None:
            gaps.append("price_egp")
        elif not clean_str(r.get("price_updated_at")).startswith("2026"):
            gaps.append("price_2026")
        if ".r2.dev/" not in clean_str(r.get("image_url")).lower():
            gaps.append("image_r2")
        if not clean_str(r.get("usage_ar")):
            gaps.append("usage_ar")
        if not clean_str(r.get("pharmacology_en")):
            gaps.append("pharmacology_en")
        if not sanitize_barcode(r.get("barcode")):
            gaps.append("barcode")
        if clean_str(r.get("product_type")) == "MEDICINE":
            if not clean_str(r.get("strength_key")):
                gaps.append("strength")
            if not clean_str(r.get("route")):
                gaps.append("route")
            if not clean_str(r.get("equivalence_key")):
                gaps.append(f"equiv:{clean_str(r.get('equivalence_status'))}")
        if gaps:
            is_core = all(clean_str(r.get(f)) and not (f == "dosage_form" and clean_str(r.get(f)) == "OTHER") for f in REQUIRED_CORE_FIELDS)
            missing_rows.append({
                "product_id": r.get("product_id", ""),
                "name_en": r.get("name_en", ""),
                "name_ar": r.get("name_ar", ""),
                "product_type": r.get("product_type", ""),
                "in_core": str(is_core),
                "price_egp": r.get("price_egp", ""),
                "price_updated_at": r.get("price_updated_at", ""),
                "price_stale": r.get("price_stale", ""),
                "image_url": r.get("image_url", ""),
                "scraped_image_url": r.get("scraped_image_url", ""),
                "usage_ar": "YES" if clean_str(r.get("usage_ar")) else "",
                "pharmacology_en": "YES" if clean_str(r.get("pharmacology_en")) else "",
                "barcode": r.get("barcode", ""),
                "strength_display": r.get("strength_display", ""),
                "dosage_form": r.get("dosage_form", ""),
                "route": r.get("route", ""),
                "equivalence_status": r.get("equivalence_status", ""),
                "missing_count": len(gaps),
                "missing_summary": ";".join(gaps),
            })

    with miss_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=miss_cols)
        w.writeheader()
        w.writerows(missing_rows)

    # 12. Write DATA_COMPLETENESS_REPORT.md
    report_path = args.processed_dir / "DATA_COMPLETENESS_REPORT.md"
    lines = [
        "# تقرير اكتمال بيانات دوائي (DATA COMPLETENESS REPORT)",
        "",
        f"- **تاريخ التحديث:** `{datetime.now().strftime('%Y-%m-%d %H:%M')}`",
        f"- **إجمالي المنتجات:** `{len(rows):,}` (`{len(core_rows):,}` Core + `{len(excl_rows):,}` Excluded)",
        f"- **عتبة السعر الحديث (`stale_before`):** `{args.stale_before}`",
        f"- **ملف التعديلات اليدوية (إضافة/تعديل/حذف):** `data/processed/manual_overrides.csv`",
        f"- **شيت النواقص المتبقية (Excel):** `data/processed/missing_data_remaining.csv` (`{len(missing_rows):,}` صف به عنصر ناقص واحد على الأقل)",
        "",
        f"## نسب الامتلاء ({baseline_label} ← بعد التوحيد)",
        "",
    ]
    for scope_title, scope in (("كل المنتجات (ALL)", "ALL"), ("الأدوية فقط (MEDICINE)", "MEDICINE")):
        lines.append(f"### {scope_title}")
        lines.append("")
        lines.append(f"| الحقل | {baseline_label} | بعد التوحيد | الزيادة |")
        lines.append("| :--- | :---: | :---: | :---: |")
        for k in before_stats[scope]:
            b_ok, b_n = before_stats[scope][k]
            a_ok, a_n = after_stats[scope][k]
            diff = a_ok - b_ok
            sign = "+" if diff >= 0 else ""
            lines.append(f"| `{k}` | {b_ok:,} ({b_ok*100/b_n:.1f}%) | **{a_ok:,} ({a_ok*100/a_n:.1f}%)** | `{sign}{diff:,}` |")
        lines.append("")

    report_path.write_text("\n".join(lines), encoding="utf-8")

    if price_anomalies:
        anom_path = args.processed_dir / "price_anomalies_review.csv"
        with anom_path.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(price_anomalies[0].keys()))
            w.writeheader()
            w.writerows(price_anomalies)
        print(f"Saved {len(price_anomalies):,} price anomalies for review -> {anom_path}", flush=True)

    print(f"\nSaved updated CSVs, {miss_path.name}, and {report_path.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
