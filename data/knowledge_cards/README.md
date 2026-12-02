# Knowledge cards

The production collection contains **121 pharmacist-reviewed cards** for **121 active ingredients**: the initial batch of 58 and the expansion of 63 formally approved by Ahmed Mostafa on 2026-12-02, as attested by the user. The dated expansion approval is recorded in `data/safety/knowledge_expansion_approval_20261202.json`; the original research manifest remains historical evidence.

The cards contain four sections: uses, common side effects, who should ask a pharmacist first, and general instructions. No numeric dose, frequency, duration, age threshold, or measurement unit is indexed. Seven completely empty sections were filled with general safety wording that does not prescribe treatment.

The production index is built only from cards with `status: PHARMACIST_REVIEWED`, a reviewer identity/date, and valid sources. Unreviewed cards remain excluded by `app/rag/cards.py`; `scripts.build_index` fails on policy violations. The clinical bodies of the expansion cards are unchanged by approval. They retain `NAME_ONLY_INFORMATION` and `symptom_recommendation_allowed: false`; antibiotics and prescription medicines are information only when requested by name. Knowledge-card approval does not itself establish Egyptian OTC status or permit symptom recommendations.

The catalog search covers the full database independently. Product-level OTC recommendations require an exact reviewed product and link; approximate catalog matches are kept out of the runtime recommendation path.
