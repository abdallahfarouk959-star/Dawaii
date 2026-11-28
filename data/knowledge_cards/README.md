# Knowledge cards

One short, pharmacist-reviewed card per active ingredient (start with the ~200 most common).
The chatbot's RAG indexes these cards, not raw leaflets or LLM translations.

Format: copy `_template.md`, one file per ingredient: `<active_ingredient_key>.md`.
A card is indexed only if `reviewed_by` and `reviewed_at` are filled.
Sources, in order of trust: EDA leaflets/SPC (Arabic/English) -> international labels (RxNorm /
openFDA / MedlinePlus). If sources disagree, leave the point out and write "ask the pharmacist".
