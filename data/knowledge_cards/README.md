# Knowledge cards

The current reviewed batch contains **58 pharmacist-reviewed cards** for **58 active ingredients**. The reviewer attestation is Ahmed Mostafa, dated 2026-12-01. The review pack retains the original source text, policy holds, corrected reviewed text, and public NHS/BNF/EDA reference links.

The cards contain four sections: uses, common side effects, who should ask a pharmacist first, and general instructions. No numeric dose, frequency, duration, age threshold, or measurement unit is indexed. Seven completely empty sections were filled with general safety wording that does not prescribe treatment.

The production index is built only from cards with `status: PHARMACIST_REVIEWED`, a reviewer identity/date, and valid sources. Unreviewed cards remain excluded by `app/rag/cards.py`; `scripts.build_index` fails on policy violations. The current index is a reviewed-content index and does not replace pharmacist advice or enable symptom-product recommendations.

The catalog search covers the full database independently. Product-level OTC recommendations require an exact reviewed product and link; approximate catalog matches are kept out of the runtime recommendation path.
