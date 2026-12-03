# Data sources (official, Egyptian first)

EDA publishes these lists on https://edaegypt.gov.eg (Publications > Periodic Lists > Central
Administration for Pharmaceutical Care). Download them with `scripts/download-eda-lists.ps1`
(files go to `data/raw/eda/`, git-ignored). Extract drafts with `python -m scripts.extract_eda_lists`
(`pip install -r requirements-data.txt`). **Every extracted row is PRELIMINARY until a named
pharmacist signs it off against the PDF.**

| List | What we use it for | Extraction result (Nov 2026 files) |
|---|---|---|
| Non-prescription (OTC) medicines list, June 2026 | the only products the symptom mode may mention; adult gate; age/weight/duration limits | 268 product rows, 29 pages. 65 rows need review. 187 rows link to products in the dataset (243 products) |
| Do Not Crush medication list 2026 (issued 15 April 2026) | `DO_NOT_CRUSH` flags | 182 ingredient rows in 9 categories. 1,226 candidate products |
| High-alert medications list, Oct 2025 | extra caution flags | community section: 31 named drugs + 9 class headings, verified against the PDF text |
| Crash cart / emergency list 2025 | input for the red-flag list (authored by clinicians), not a chatbot source | not extracted |
| National Essential Medicines list 2025 | decides which ingredients get knowledge cards first | scanned PDF with no text layer: needs OCR, deferred |

## OTC list: what the data looks like
Product-level table: Trade Name | Active | Dosage form | Strength | Approved Indication. The approval
carries the age group ("adults >= 18", "adults and children 12 years and over", "children >= 6
months...") so OTC status belongs to a product, not an ingredient.
- adults approved: 244 | pediatric only: 18 | age group unclear: 6
- review reasons: complex active text 43, Arabic indication 9, no strength 6, no ingredient (herbal) 2,
  sex-restricted 3, multiple age ranges 1, row split without borders 4, duplicate 1
- 81 OTC rows have no product in the dataset: brand or strength is not in `dawai_core`/`dawai_excluded`
  (or is named differently). They cannot be recommended until the dataset has them.

## Do Not Crush list: what the data looks like
Ingredient | dosage form | cause/comment, grouped by EDA category: irritants 16, modified-release 89,
enteric coated 11, dissolvable 22, hazardous 26, precise dosing 3, taste coating 8, liquid-filled 5,
special technology 2. The dataset's `dosage_form` has no enteric/delayed value, so the draft links use
name/form markers (xr, sr, enteric, sublingual, soft gel...). That can MISS products whose name does not
say so (most proton-pump inhibitors are enteric by nature): the pharmacist decides which ingredients
become ingredient-level flags. Suggested default: do not flag the "taste coating" category.

## Gaps
- No NTI list among EDA's periodic lists. The Do Not Crush list names warfarin and levothyroxine as
  narrow-therapeutic-index examples, and the high-alert list overlaps (warfarin, phenytoin, carbamazepine,
  lamotrigine, valproic acid, tacrolimus, cyclosporine...), but "high alert" is not "NTI". The NTI notice
  still needs a source plus pharmacist review.
- Drug leaflets (Arabic PIL / English SPC) come from the EDA drug database, per product, and are not
  bulk-downloadable from these pages; knowledge cards are written from them, not copied.
