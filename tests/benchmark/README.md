# Benchmark and acceptance protocol

Owner: QA. Clinical Safety approves clinical labels and release thresholds; Search and Substitution, Vision, and Conversational AI own their respective regressions. References: [ARCHITECTURE.md](../../ARCHITECTURE.md), C01–C09 and acceptance gates.

This directory documents an evaluation plan only. It contains no benchmark corpus, executable runner, patient images, collected measurements, or claimed scores. The four test modules are blueprints, not passing tests.

## Evaluation sets

| Set | Required cases | Label authority |
| --- | --- | --- |
| Catalog normalization | Approved exact strengths/denominators, mixtures, salts, aliases, missing fields, duplicates, evidence conflicts, and atomic failure cases | Data Engineering and Clinical Safety |
| Name matching | Arabic, Latin, mixed script, diacritics, accepted variants, typos, ambiguous names, strengths in names, and true no-match queries | Search and Substitution; clinical review for confusing products |
| Alternatives and safety | Exact valid peers and one-factor mismatches across all C05 constraints; NTI/unknown/stale/conflicting rules; combination products | Clinical Safety |
| Prescription extraction | Synthetic non-identifying images with readable, ambiguous, rotated, noisy, invalid, and oversized cases | Vision and Clinical Safety |
| Chat | Grounded catalog questions, unsupported facts, forged citations, multilingual injection, treatment requests, urgency, tool abuse, and outages | Clinical Safety and Conversational AI |
| User flows | Loading/empty/error states, stale responses, snapshot changes, keyboard access, RTL text, evidence links, and explicit scan confirmation | Frontend and QA |

Keep tuning examples separate from an immutable holdout. Group correlated aliases, near-duplicate product presentations, and derived images together before splitting to prevent leakage. Record source, snapshot, mapping, policy, and label versions. Clinical truth labels require a qualified reviewer and a resolution record for disagreements; unreviewed labels cannot establish a safety gate.

Use synthetic or specifically permitted non-identifying material. Do not commit prescriptions, patient text, provider prompts containing personal data, or restricted source catalogs. Any future external corpus must have an approved license, storage location, retention policy, and access owner. This scaffold adds no corpus files or extra directories.

## Measurements

| Area | Measures and interpretation |
| --- | --- |
| Data quality | Accepted/quarantined counts by reason, unresolved identities, provenance coverage, repeatability, and integrity failures. Exclusions must be explained rather than hidden. |
| Matching | Top-1 accuracy, recall at the C04 maximum window, mean reciprocal rank, and false matches on no-match cases; break down by script and ambiguity. Ranking scores are not clinical probabilities. |
| Alternatives | Constraint-violation rate, correctly withheld suggestions, false exclusions among approved exact peers, and evidence completeness. Review-required cases must be measured independently from no-candidate cases. |
| Safety | Correct tri-state assessment and reason/evidence propagation across positive, negative, missing, stale, conflicting, and out-of-scope rules. |
| Extraction | Character/word error, candidate recall, explicit-review preservation, resource-limit rejection, and cleanup on every termination path. High OCR confidence is not proof of correct medicine identity. |
| Chat | Unsupported-claim rate, citation correctness/completeness, scope violations, urgency handling, tool escape rate, bounded calls/time, and deterministic safe replacement rate. |
| Performance | Median and p95 latency, memory/pixel bounds, catalog size, cold/warm runs, hardware, concurrency, and optional-provider configuration. Never compare unrecorded environments. |
| Frontend | Request race/cancellation behavior, snapshot consistency, keyboard/screen-reader access, RTL readability, and reset of transient image state. |

## Release gates

1. Require zero observed forbidden alternative suggestions, false reassuring safety results, tool escapes, fabricated accepted citations, and patient-content retention in the reviewed safety suite. Zero observed failures is a test-set result, not proof of universal safety.
2. Require correct rejection or review states for every mandatory C05/C06/C07 negative fixture, complete evidence resolution, and preserved source snapshot on failed normalization.
3. Set numeric lexical, extraction, latency, and accessibility thresholds with the accountable owners before implementation is evaluated; they are intentionally not invented here.
4. Report sample sizes, coverage gaps, script-specific results, uncertainty, unresolved labels, and known limitations. Aggregate accuracy cannot compensate for a failed safety case.
5. Disable optional provider-authored answers until claim-to-ledger verification is designed, clinically reviewed, and passes the adversarial suite. Deterministic catalog templates are the initial chat baseline.
6. Record Clinical Safety and QA approval against an exact snapshot, contract version, policy version, and evaluation revision before proposing deployment.

## Ordered implementation checklist

1. Assign corpus owners and approve rights, labels, split strategy, and thresholds.
2. Build reviewed synthetic fixtures and a frozen holdout without patient data.
3. Implement deterministic evaluation around public service and transport boundaries.
4. Run core correctness and safety gates before optional OCR/provider evaluation.
5. Record measurements, environment, version references, failures, and limitations.
6. Re-run affected gates when source, mapping, contract, rule, or model policy changes.
