/**
 * Layer & Owner
 *   Layer: Frontend public API contract representations.
 *   Owner: Frontend; Backend/API co-reviews all wire semantics.
 *
 * Responsibility
 *   Specify the future TypeScript representation of backend requests, products,
 *   safety, evidence, results, envelopes, and errors without runtime behavior.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: Approved public schema definitions and shared reviewed fixtures.
 *   Outputs: Planned request/response and component-facing contract definitions
 *   for C03-C09; no actual TypeScript declarations exist in this scaffold.
 *   References: ARCHITECTURE.md C03-C09; backend/app/schemas.py.
 *
 * Architectural & Layering Rules
 *   MUST preserve snake_case fields, exact decimal strings, stable enums,
 *   explicit nulls, evidence references, and snapshot/request identifiers.
 *   MUST distinguish ranking score, OCR confidence, and safety assessment.
 *   MUST reflect review_required and typed errors without optimistic defaults.
 *   MUST NOT fetch data, store state, render UI, expose backend credentials,
 *   recreate ORM details, or add client-inferred clinical facts.
 *
 * TODO Checklist
 *   1. Freeze field/enum/nullability fixtures jointly with Backend/API.
 *   2. Describe product, ingredient, safety, and evidence representations.
 *   3. Describe search, alternatives, scan, chat, and error representations.
 *   4. Define component-facing props from these contracts during implementation.
 *   5. Verify parity and evidence completeness against the backend fixtures.
 */
