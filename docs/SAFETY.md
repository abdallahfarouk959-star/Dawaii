# Safety policy and release gates

## Scope
Information assistant for the Egyptian drug market. No diagnosis, no dosing, no drug-drug
interaction checking, no advice on starting, stopping or changing treatment. Children, pregnancy and
breastfeeding are handed off to a pharmacist. Symptom guidance (OTC options only) exists only for
symptoms whose questions and rules were reviewed.

## Layers (all must hold)
1. Input gate (`chat/guardrails.py`): crisis, emergency, dosing, special populations, interactions,
   stopping treatment, diagnosis -> fixed text. Heuristic: every pattern has tests.
2. Router + engines: deterministic, unit-tested.
3. Triage state machine: red flags first, gates, per-ingredient rules, fail closed.
4. Verifier: no ungrounded number or name leaves the system.
5. Fixed texts only; disclaimer on every drug answer.

## Review process
- Every question, red flag, rule, symptom, safety flag and knowledge card has a named reviewer and date.
- Source order: EDA lists/leaflets first, international labels second. If sources disagree, say
  "ask the pharmacist".
- Any change to reviewed content needs a new review and a new test.

## Release gates (all blocking)
- [ ] Named pharmacist signed off every shipped rule, question, red flag and flag text
- [ ] `data/safety/*.csv` and the OTC whitelist filled from the EDA lists (docs/DATA_SOURCES.md)
- [ ] OTC draft (268 rows, 65 flagged) verified against the PDF by a named pharmacist; links to dataset products reviewed
- [ ] Do Not Crush ingredient decisions made (which become ingredient-level flags; taste-coating category excluded or INFO)
- [ ] Knowledge cards written and signed off; `python -m scripts.build_index` passes; golden set recall checked
- [ ] Golden set (300-500 reviewed questions) and red-team set pass; red-flag recall about 100%
- [ ] Lawyer reviewed: Law 151/2020 (health data, cross-border), EDA classification, whether OTC
      suggestions are allowed
- [ ] Dataset license resolved (the data lists dwaprices.com in `source_url`; check its terms)
- [ ] Price policy implemented in the UI (always show the price date, never show savings on stale prices)
- [ ] `ALLOW_UNREVIEWED_RULES=false` in production; kill switch and "report a wrong answer" exist
- [ ] Emergency number verified (`EMERGENCY_NUMBER`)

## Incidents
Disable the chat endpoint or the symptom mode (empty the triage KB), keep the request id, review the
affected content, add a regression test, re-review before re-enabling.
