# Knowledge cards

One short, pharmacist-reviewed card per active ingredient (start with the ~200 most common).
The chatbot's RAG indexes these cards, not raw leaflets and not LLM translations.

Rules (enforced by `python -m scripts.build_index`, which fails the build on any violation):
1. Copy `_template.md`, one file per ingredient: `<active_ingredient_key>.md`.
2. Only four headings exist: What it is used for / Common side effects / Who should ask a
   pharmacist first / General instructions (Arabic equivalents are accepted, see `app/rag/policy.py`).
3. No dosing, pregnancy, breastfeeding, children, interactions or overdose sections: they are rejected.
4. No dose-like text anywhere (numbers with units, "twice daily", "every 8 hours", ...). One violation
   rejects the whole card.
5. `reviewed_by` + `reviewed_at` are required. Unreviewed cards are skipped.
6. Sources, in order of trust: EDA leaflets/SPC, then international labels. If sources disagree,
   leave the point out.
