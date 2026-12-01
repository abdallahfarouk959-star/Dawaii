# Reviewed triage screening data

This directory contains the pharmacist-reviewed screening and emergency-routing metadata attested by Ahmed Mostafa on 2026-12-01. The runtime mode is `PRODUCTION_READY_SAFE_HANDOFF_ONLY`: red flags, gates, and one-question-per-turn screening metadata are reviewed, while symptom candidates and product-level OTC bindings remain empty. The service therefore hands off instead of recommending a medicine from this dataset.

| File | Contents |
| --- | --- |
| `question_bank.yaml` | 39 reviewed questions, including the adult gate and special-population gates. |
| `red_flags.yaml` | 22 reviewed emergency flags. |
| `rules.yaml` | 38 reviewed screening rules and 13 symptom descriptors; `rules: []` and empty `candidates` keep product recommendations disabled. |
| `nhs_source_evidence.json` | 17 NHS source records plus the reviewer attestation. |
| `../safety/triage_review_pack.csv` | 112 reviewed rows with reviewer identity and date. |

The FSM keeps the order red flags, gates, screening questions, and facts, and returns one question per turn. Unknown or unsafe answers route to a pharmacist or emergency care. A saved health profile is not accepted by the current API contract; adding that feature requires a separately approved backend/frontend contract.

No antibiotic, controlled medicine, prescription medicine, injection, dose, frequency, or measurement is recommended by this dataset.
