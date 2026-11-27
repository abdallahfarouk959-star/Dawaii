/**
 * Layer & Owner
 *   Layer: Reusable catalog alternative assessment presentation.
 *   Owner: Frontend; Clinical Safety approves review and warning wording.
 *
 * Responsibility
 *   Specify the display of a backend-produced candidate assessment with clear
 *   evidence, exclusions/review reasons, and catalog detail navigation.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: C05 result, parent-owned loading/error state, resolved evidence,
 *   and parent callbacks for retry and candidate detail navigation.
 *   Outputs: Accessible candidates_available, review_required, or no_candidates
 *   presentation plus explicit navigation/retry intent.
 *   References: ARCHITECTURE.md C03, C05, C09; DrugCard.tsx, EvidenceCard.tsx.
 *
 * Architectural & Layering Rules
 *   MUST honor the backend assessment and ordering without local filtering
 *   that could remove warnings or imply a blocked candidate is eligible.
 *   MUST preserve source safety, candidate warnings, reason codes, pack
 *   differences, evidence, and NTI/unknown review requirements.
 *   MUST describe catalog candidates without advising a medication switch;
 *   do-not-crush warnings never imply permission for another alteration.
 *   MUST NOT compute substitutions, fetch data, relax constraints, collapse
 *   review into no results, or offer a patient-specific treatment action.
 *
 * TODO Checklist
 *   1. Define all assessment, loading, empty, error, and retry props.
 *   2. Review candidate/review wording with Clinical Safety.
 *   3. Compose cards and evidence while preserving returned ordering.
 *   4. Verify NTI, unknowns, do-not-crush warnings, and no-candidate states.
 */
