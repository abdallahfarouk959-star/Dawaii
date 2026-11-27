/**
 * Layer & Owner
 *   Layer: Reusable catalog product summary presentation.
 *   Owner: Frontend; Clinical Safety reviews safety wording.
 *
 * Responsibility
 *   Specify source-backed product identity, composition, presentation, and
 *   safety summary with an explicit selection/details action.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: A C03 product summary, optional C04 match context, resolved evidence
 *   context, and a parent selection/navigation callback.
 *   Outputs: Accessible fact presentation and explicit selected product ID.
 *   References: ARCHITECTURE.md C03, C04, C09; frontend/src/types/api.ts.
 *
 * Architectural & Layering Rules
 *   MUST preserve original display names, all combination components, exact
 *   strength units/denominators, form, route, release, and unknown fields.
 *   MUST show safety warnings independently of color and distinguish ranking
 *   score from medication certainty if match context is displayed.
 *   MUST keep Arabic labels and Latin numeric/unit sequences readable.
 *   MUST NOT fetch details, select a weak match automatically, infer price or
 *   availability, compute equivalence, or hide review-required information.
 *
 * TODO Checklist
 *   1. Agree on summary props, evidence context, and selection behavior.
 *   2. Define identity/composition layout and explicit missing-data wording.
 *   3. Present reviewed safety badges, warnings, and optional match context.
 *   4. Verify mixtures, long names, mixed direction, and accessible actions.
 */
