# Raw dataset intake

Owner: Data Engineering, with Clinical Safety approval for all medication mappings and safety rules. Contract reference: [ARCHITECTURE.md](../../ARCHITECTURE.md), C01–C03 and C05.

The three CSVs in this directory are intentionally zero-byte placeholders. They have no headers or records and must not be interpreted as valid or reviewed data. No dataset, redistribution permission, or institutional endorsement is supplied by this scaffold.

| File | Intended content | Planning estimate |
| --- | --- | --- |
| `eg_drugs.csv` | Egyptian marketed-product catalog from a permitted source | Determined by the approved source; no assumed completeness. |
| `nti_substances.csv` | Clinically reviewed narrow therapeutic index substance rules | Approximately 15 substances; estimate only, never an acceptance threshold. |
| `ismp_do_not_crush.csv` | Licensed and reviewed do-not-crush rules with product/form/release scope | Approximately 30 rules; estimate only. The filename does not confer permission to copy ISMP material or imply endorsement. |

## Proposed semantic fields

Actual source column names, encoding, and delimiters are unknown. Audit must discover them, map them explicitly, and reject unresolved required semantics. The following are intake requirements, not existing CSV headers.

| Input | Required semantic content |
| --- | --- |
| Drug catalog | Stable source product key; at least one original display name; ingredients and strengths as supplied; dosage form, route, and release where known; original pack text; source/version/license metadata. Manufacturer and Arabic/Latin aliases are preserved when supplied. Missing clinical fields remain unknown and can prevent alternatives. |
| NTI rules | Stable rule key; canonical substance identity and aliases; reviewed NTI assertion; exact applicability scope; source citation/version; review and validity dates; qualified reviewer reference; coverage definition. |
| Do-not-crush rules | Stable rule key; applicable product or ingredient identity; form, route, and release constraints; reviewed restriction assertion and rationale; source citation/version; review and validity dates; qualified reviewer reference; coverage definition. |

Source metadata may be a reviewed intake record supplied to the offline workflow rather than duplicated per row. It must still be carried into every normalized record's provenance. Do not invent license terms, review dates, negative safety assertions, or absent product facts to fill gaps.

## Intake procedure

1. Confirm usage and redistribution rights and identify the accountable source and clinical reviewers.
2. Record source name, retrieval date, update/version information, license, expected coverage, and original file hashes before modifying content.
3. Inspect encoding, separators, quoting, header mappings, missing values, and source-specific strength representations. Prefer approved UTF-8 inputs; never silently replace undecodable text.
4. Review ingredient aliases, salt distinctions, unit conversions, form/route/release vocabularies, and collision-prone Arabic lookup normalization.
5. Audit duplicate identities, combination strengths, missing units/denominators, impossible values, conflicting safety assertions, expired evidence, and unscoped rules.
6. Resolve blocking findings or explicitly review quarantined records and the resulting coverage before publishing a snapshot. Preserve original source expressions and rejected-record reasons without patient content.
7. Build only from the audited input hashes and mapping versions. Publish the normalized snapshot atomically after integrity and safety coverage checks.

## Rules for handling these files

- Do not add patient records, prescriptions, real uploaded images, names, phone numbers, or conversation histories.
- Keep raw files unchanged after intake; future transformations belong in `scripts/normalize_db.py` and must be reproducible from a reviewed mapping version.
- These exact placeholder paths are intentionally trackable. Before replacing them with real data, determine whether licensing permits version control and distribution. Restricted raw sources must be provisioned locally with an explicit repository-policy update.
- An absent row does not mean a substance is non-NTI or a product may be crushed. Negative results require reviewed scope and coverage.
- Generated snapshot and audit outputs belong outside `raw/`, using the artifact paths in the architecture. The scaffold creates none of them.
