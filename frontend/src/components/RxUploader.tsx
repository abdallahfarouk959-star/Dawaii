/**
 * Layer & Owner
 *   Layer: Reusable transient image selection and preview presentation.
 *   Owner: Frontend; Vision reviews supported image constraints.
 *
 * Responsibility
 *   Specify accessible single-image selection, temporary preview, early file
 *   feedback, and explicit upload/reset intent for prescription review.
 *
 * Inputs / Outputs & Contract Reference
 *   Inputs: Parent-owned selection/upload status, validation feedback, and
 *   selection, upload, cancel, and reset callbacks.
 *   Outputs: A transient selected file and explicit user actions; no network
 *   request, persisted prescription, or automatically confirmed product.
 *   References: ARCHITECTURE.md C06, C09; ScanRxPage.tsx.
 *
 * Architectural & Layering Rules
 *   MUST explain the JPEG/PNG and 10 MiB intake bounds and perform early UX
 *   checks while leaving authoritative decoding/pixel checks to the server.
 *   MUST keep preview resources transient, revoke replaced/unmounted previews,
 *   provide keyboard alternatives, and let the user remove an image.
 *   MUST NOT upload automatically, retain files in browser storage/analytics,
 *   claim client validation guarantees safety, perform OCR, or select medicine.
 *
 * TODO Checklist
 *   1. Define file/action props and reviewed privacy/confirmation wording.
 *   2. Design selection, preview, invalid-file, busy, cancel, and reset states.
 *   3. Add accessible controls and transient preview cleanup semantics.
 *   4. Verify reselection, navigation cleanup, early limits, and keyboard use.
 */
