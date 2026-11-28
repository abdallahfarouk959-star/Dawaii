# Data sources (official, Egyptian first)

EDA publishes these lists on https://edaegypt.gov.eg (Publications > Periodic Lists > Central
Administration for Pharmaceutical Care). Download them with `scripts/download-eda-lists.ps1`
(files go to `data/raw/eda/`, which is git-ignored).

| List | What we use it for |
|---|---|
| Non-prescription (OTC) medicines list, June 2026 | the only products the symptom mode may mention; minimum age per product |
| Do Not Crush medication list 2026 | `DO_NOT_CRUSH` safety flags (`data/safety/do_not_crush.csv`) |
| High-alert medications list, Oct 2025 | extra caution flags; also a source when building the NTI list |
| National Essential Medicines list 2025 | reference for knowledge cards (which ingredients to cover first) |
| Crash cart / emergency medication list 2025 | not used by the chatbot |

## What the OTC list looks like (read from the June 2026 PDF)
Columns: Trade Name | Active | Dosage form | Strength | Approved Indication. Rows are product level
(the same ingredient appears many times with different forms/strengths), many cells wrap over several
lines, the active column often carries salt text ("... equivalent to ..."), some indications are only
"As in insert leaflet in adults and children over 12 years of age", and a few rows have Arabic text
mixed into the columns. The approved age is part of the OTC approval, so it becomes a gate.

Consequences: extract with a table parser (pdfplumber) into a DRAFT CSV with per-row confidence, have a
pharmacist verify it against the PDF, then load it as a product-level whitelist. Never hand-type it.

## Gaps
- No NTI list appears among EDA's periodic lists. The NTI notice needs another source plus pharmacist review.
- Drug leaflets (Arabic PIL / English SPC) come from the EDA drug database, per product, and are not
  bulk-downloadable from these pages; knowledge cards are written from them, not copied.
