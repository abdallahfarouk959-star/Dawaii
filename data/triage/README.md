# Reviewed production triage and OTC recommendations

`FULL_PRODUCTION_OTC_ENABLED` records the formal pharmacist and final clinical approval supplied by the user, Ahmed Mostafa, on `2026-12-02`. All thirteen symptom pathways now have exact reviewed OTC product contexts. Educational card approval alone never authorizes symptom recommendations.

| File | Contents |
| --- | --- |
| `question_bank.yaml` | 44 reviewed questions, including adult, pregnancy/lactation, chronic conditions/medicines, allergy and indication-specific exclusions. |
| `red_flags.yaml` | 22 reviewed emergency flags. |
| `rules.yaml` | 43 screening rules, thirteen symptom pathways, twelve ingredient rules and 33 exact product contexts. |
| `nhs_source_evidence.json` | 17 NHS source records plus the reviewer attestation. |
| `../safety/triage_review_pack.csv` | 167 approved rows, including each recommendation rule and product context. |
| `../safety/otc_production_activation_20261202.json` | Nineteen selected source products and 22 fingerprint-bound catalog corrections, with original identities and review provenance. |

The FSM checks red flags before confirming adulthood and contraindications. Unknown or unsafe answers route to a pharmacist or emergency care. Grouped red flags and a locally saved health profile reduce repeated questions; every red flag is assessed again for each new episode. Headache takes nine rounds without a profile and six with a complete safe profile.

Only an exact reviewed source product, strong reviewed catalog link, reviewed symptom/form/route/release/duration context, current fingerprint and independent OTC ingredient/route allowance can yield a product. Existing catalog quality, duplicate, unavailable, release-risk and prescription checks remain enforced. Ibuprofen is limited to muscle/joint paths behind an additional NSAID risk-history check; headache and fever use paracetamol. Simethicone requires a gas/bloating pattern. Systemic antihistamines for eye symptoms require accompanying nasal allergy. Dry and productive cough have opposing phlegm exclusions. Duration fields are eligibility metadata and never dosing instructions.

Antibiotics, prescription medicines and injections cannot enter symptom recommendations. Systemic diclofenac is excluded. Topical diclofenac remains blocked by unresolved source/catalog salt, product-type and review conflicts. Unsupported products, leaflet-only restrictions and pediatric-only products remain excluded.

The local `data/dawai.db` is ignored by Git. After unpacking the packaged catalog, reproduce the activation using the root virtual environment:

```powershell
.\.venv\Scripts\python.exe -B scripts/dwaprices/unpack_data.py --force
Push-Location backend
..\.venv\Scripts\python.exe -B -m scripts.activate_reviewed_otc --apply
..\.venv\Scripts\python.exe -B -m scripts.validate_triage
Pop-Location
.\.venv\Scripts\python.exe -B backend/scripts/audit_otc_readiness.py
```

The activation stages and verifies all thirteen live routes before publishing, preserves an original catalog backup, and accepts only the exact reviewed before/after fingerprints. It is repeatable on an activated catalog. Omitting `--apply` validates a temporary copy without replacing the catalog. Windows open readers use SQLite's atomic backup write transaction when file replacement is unavailable. Runtime API connections remain read-only.
