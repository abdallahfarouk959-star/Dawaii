# Dawai Incoming Data Drop Zone

Drop new raw or processed data snapshots here when refreshing the local database.
Everything in this folder (except this `README.md`) is git-ignored and must **never** be committed.

## Supported Input (Format A)

Place the following UTF-8 (with or without BOM) CSV files in this directory:

- `dawai_core.csv` *(required)* — core normalized catalog rows.
- `dawai_excluded.csv` *(optional)* — excluded catalog rows (`in_core=False`).

> [!NOTE]
> The current approved dataset (`origin/dev`, commit `5b605d6`) already lives in `data/processed/`.
> Use `data/incoming/` only for future data refreshes. Format B (`dwaprices.db`) is intentionally refused until a field mapping is approved.

## Optional Safety CSVs

Place reviewed safety CSV files in a subfolder such as `data/incoming/safety/`:

- `nti_substances.csv`
- `do_not_crush.csv` (or `ismp_do_not_crush.csv`)

Required columns:
`match_ingredient_key`, `message_ar`, `message_en`, `source`, `verification_status`

Optional columns:
`match_release_type`, `match_dosage_form`, `severity`, `reviewed_at`

Allowed enum values:
- `severity`: `INFO`, `CAUTION`
- `verification_status`: `PRELIMINARY`, `PHARMACIST_REVIEWED`
- `match_release_type` *(optional)*: `IMMEDIATE`, `EXTENDED`, `UNSPECIFIED`

## Rebuild Command

Run from `backend/` with the virtual environment activated:

```powershell
python -m scripts.normalize_db --input ..\data\incoming --out ..\data\dawai.db --version YYYY-MM-DD
```

Pass `--safety-dir ..\data\incoming\safety` when safety CSVs are present.
