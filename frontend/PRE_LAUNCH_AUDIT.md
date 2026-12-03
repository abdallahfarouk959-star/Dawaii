# Dawaii pre-launch audit

Audit date: December 1, 2026 (Africa/Cairo).

Scope: `frontend/`, the public Vercel application, and the Azure FastAPI health endpoint. The supplied requirements are mapped into 27 applicable checks and the four explicitly excluded checks below. A separate numbered checklist was not supplied.

**Release assessment:** the fixes are implemented and verified in the local production build. The public Vercel release still serves its earlier bundle and needs a deployment before these fixes can be considered live. No production deployment was performed during this audit.

**Live service limitation:** the actual Cairo nearby-pharmacy request returned HTTP 503 `PHARMACIES_UNAVAILABLE` during the audit. The frontend's Arabic error/retry handling is verified, but current pharmacy-result availability requires the upstream/backend service to recover. The health endpoint remained healthy; health 200 does not establish that every downstream provider is available. Live `/chat` returns its expected 501, for which the limited frontend fallback is implemented and tested.

Status definitions: **PASS** means verified without a substantive repair for that check; **FIXED** means repaired and verified locally, with production publication still required; **N/A** means the feature or service is outside Dawaii's stack. A local FIXED status does not certify the existing public deployment.

## 31-point checklist

| # | Check | Status | Evidence and result |
|---|---|---|---|
| 1 | App routes, deep links, and unknown pages | FIXED | Added `/interactions` and an Arabic wildcard 404 page. Route rendering and lazy-chunk errors have a recovery boundary that resets on navigation. Existing SPA rewrites remain intact. The live release still renders the new and unknown routes without a page heading. |
| 2 | Navigation, footer, card links, buttons, and fragments | FIXED | Shared footer exposes all features on every route. Added interactions navigation, verified card navigation, and centralized fragment scrolling. Privacy, contact, and cross-route how-it-works fragments pass browser checks. No dead application links were found. |
| 3 | Drug Search submission, loading, empty state, and retry | FIXED | URL query-length validation, cancellation, announced loading, and clean retry behavior. Browser fixtures exercise successful submission, loading, no results, HTTP 404/501/503, network failure, and an actual request timeout. |
| 4 | Barcode lookup | PASS | Numeric search submission navigates to the selected medicine. The dedicated barcode API URL is encoded and covered by the API regression suite. |
| 5 | Alternatives | FIXED | Empty alternatives now show a message even if the backend omits its empty-result note. Loading is announced. Browser fixtures exercise empty results and HTTP 404/501/503 with retry. |
| 6 | Drug Interactions Checker | FIXED | Added reachable search/add/remove/check UI for two to ten distinct medicines, displaying strength/form, severity, source, and verification status. No-recorded-interaction wording explicitly avoids declaring the combination safe. Browser tests cover success, empty results, duplicate/max selection, cancellation, HTTP 404/501/503, network failure, timeout, and retry. |
| 7 | Nearby Pharmacies | FIXED | Verified manual search, denied geolocation recovery, area loading, empty results, API failures, and retry. Directions URLs are generated from coordinates. Zoom, popup, action, filter, and checkbox-label targets are at least 40px. Live Cairo results currently return 503 `PHARMACIES_UNAVAILABLE`; the UI fix does not restore the upstream provider. |
| 8 | Scan Rx uploader | FIXED | Image format/size/empty-file validation, bounded filename layout, preview failure handling, cancel/retry, loading and Arabic API errors. Only synthetic fixtures were used; no patient prescription was uploaded for testing. |
| 9 | Chat fallback and failure recovery | FIXED | Explicit limited-mode notice for 501/503/offline fallback, medical disclaimer, cancellation and stale-request guards, restored input after errors, IME-safe submission, and accessible widget controls. |
| 10 | Arabic RTL HTTP/network/timeout errors | FIXED | Central Arabic messages for 404/422/429/501/503 and network failure; portable AbortController timeout covers both fetch and response JSON. Caller cancellation remains distinct from a transport error. No raw network exception is displayed. |
| 11 | Live Azure API health | PASS | HTTPS GET `/api/v1/health` returned 200, `success=true`, `status=ok`, `database=true`, and 30,401 drugs. Dataset version/update date: November 30, 2026. |
| 12 | API environment variables and slash handling | FIXED | Preserved `VITE_API_BASE_URL` precedence over `VITE_API_BASEURL`, trims whitespace/trailing slashes, and replaced the source loopback default with Azure HTTPS. Tested primary/legacy/both/blank/missing values. Final production bundle contains no numeric loopback API endpoint. |
| 13 | All-page mobile width, 360–430px | FIXED | Production browser measurements at 360, 390, and 430px show no document/body horizontal scrolling across ten page cases, including real drug details, interactions, and the Arabic 404 page. No global overflow-hiding workaround was added. |
| 14 | Matching rules and Latin text within RTL | FIXED | Static selectable mobile/reduced-motion rules grid, constrained matching-field values, isolated Latin medicine names/codes, and wrapping long names. All seven safety rules and all four explanation chapters pass browser checks at all three widths. |
| 15 | Touch targets, keyboard access, and reduced motion | FIXED | Minimum 40px controls; 44px menu/chapter actions; checkbox targets measured using associated clickable labels. Menu Escape/focus restoration, widget focus management, desktop marquee pause, and mobile/reduced-motion behavior verified. |
| 16 | Narrow-screen inputs | FIXED | Inputs/textareas/selects are constrained to their container, text inputs have a minimum 40px height, and mobile input text is 16px. Search, interaction selection, upload filenames, and mixed-language content stay within the viewport. |
| 17 | Oversized image assets | PASS | No image over 500 KB in `public/` or `src/assets/`; `src/assets/` is absent. New social PNG is 28,276 bytes, 1200×630; SVG favicon is 384 bytes. |
| 18 | Remote medicine images | PASS | Shared medicine image slot already uses lazy loading and an onError pill placeholder; preserved these and added async decoding. Missing/broken images do not remove the medicine's text content. |
| 19 | Debug logging and normal-page console | PASS | No `console.log` in application source. Thirty production-page browser cases have no uncaught runtime or ordinary network errors with the API-access test configuration described below. Intentional fault-injection HTTP diagnostics are distinguished from JavaScript crashes. |
| 20 | TypeScript, Vite build, and chunk sizes | PASS | Azure-configured `npm run build` exits 0 with no TypeScript/Vite errors or chunk warnings. Largest JS chunk: 221.84 kB raw / 69.03 kB gzip. Route chunks remain lazy-loaded. |
| 21 | Source/bundle secrets and loopback API leakage | FIXED | Removed the source numeric loopback API default. Final source and bundle scans find no common credential/private-key signatures, debug logs, or numeric loopback/API fallback. The two `http://localhost` React Router URL-parsing constants are not API endpoints or network fallbacks. Dependency audit: zero known vulnerabilities. |
| 22 | HTTPS, CORS, and response hardening | FIXED | Live frontend/API both return HTTPS 200 with HSTS, and Azure allows the real Vercel origin. Added Vercel `nosniff`, frame denial, referrer and permissions policies; these new headers need deployment. Local test-origin CORS is intentionally not allowed by production Azure. |
| 23 | Arabic document language, title, description | PASS | Source and built HTML contain `lang="ar"`, `dir="rtl"`, requested title `دوائي — مقارنة دوائية واضحة`, and Arabic description. |
| 24 | Valid favicon | FIXED | Added linked public SVG favicon and verified its copy in the production output. The current live release has no favicon link and its `/favicon.ico` path returns the SPA HTML shell. |
| 25 | Open Graph, Twitter, canonical and crawler assets | FIXED | Added all requested OG fields, Twitter large-image card/title/description/image, locale, image dimensions/alt, canonical, real PNG, robots.txt and sitemap.xml. The live release still lacks social metadata and serves HTML at the crawler-file paths. |
| 26 | Arabic medical disclaimer | FIXED | Shared footer and `/about` clearly say information is educational and does not replace a physician or pharmacist. Interaction and fallback results retain feature-specific safety language. |
| 27 | Prescription privacy, team attribution, and contact | FIXED | Shared footer and `/about#privacy` state extraction-only handling and no image storage/sale. Backend in-memory image-processing implementation was inspected. `/about#contact` attributes Dawaii / AO Nexus and links to the actual project issue tracker, verified HTTPS 200. |
| 28 | Stripe payments | N/A | Dawaii has no payments or Stripe integration. |
| 29 | Supabase RLS | N/A | Dawaii uses Azure FastAPI, not Supabase. |
| 30 | User signup/login | N/A | Dawaii has no user accounts or authentication flow. |
| 31 | Netlify Analytics | N/A | Frontend hosting is Vercel; backend is Azure FastAPI. |

Totals: **20 FIXED, 7 PASS, 4 N/A**.

## Verification evidence

- `npm run build`: successful final production build, TypeScript plus Vite, with `VITE_API_BASE_URL=https://dawai-api.azurewebsites.net/api/v1` explicitly set.
- `npm run audit:api`: 18 passing API/environment/error regressions.
- `npm run audit:static`: 11 passing source, metadata, asset, security-pattern, route, and production-bundle checks.
- `npm audit --json --fetch-retries=0 --fetch-timeout=10000`: zero known vulnerabilities, including development dependencies.
- `git diff --check`: clean.
- `audit/interaction-regression-results.json`: 15 passing interaction and fragment-navigation browser regressions using synthetic intercepted API responses.
- `audit/landing-regression-results.json`: six passing cases, three widths × normal/reduced motion, checking the menu, seven safety rules, four chapters, bounds, bidi tokens, and console.
- `audit/flow-regression-results.json`: 25 passing browser submission, loading, empty, error, retry, upload, barcode, pharmacy and chat cases using synthetic intercepted responses. The evidence file records each result.
- `audit/live-browser-results.json`: 30 existing public-release browser cases, preserving the observed pre-deployment findings.
- `audit/local-browser-results.json`: 30 browser cases against the built local candidate and real Azure API.
- `audit/live-http-security-results.json`: live health, HTTPS, CORS, contact link, metadata/asset findings and reference to the final superseding build scan.
- `audit/final-security-results.json`: final source/bundle pattern scan, build entry/hash, public asset sizes, and reviewed router URL constants.

The live and synthetic browser tests use normal browser security. For the local production preview's real-Azure pass only, a dedicated temporary browser profile used `--disable-web-security`, because Azure correctly denies arbitrary local preview origins. That evidence explicitly records `preview_cors_bypass=true`; it establishes frontend rendering and error behavior, not an assertion that local-origin CORS works. Vercel-to-Azure CORS was independently verified with normal security. No security setting was changed in the application or deployment.

The 360px full-page landing screenshot was visually inspected as well as measured. Chrome was used; physical iOS/Safari testing and Lighthouse/Core Web Vitals scoring were not performed, and no scores are claimed. Credential checks cover common signatures and are not a mathematical guarantee against every possible secret.

Leaflet's two `href="#"` zoom anchors are functioning native map controls with click handlers and 40px targets; they are not dead application navigation links. Unknown SPA routes show an Arabic 404 UI while the hosting rewrite still returns HTTP 200, which is the existing client-routed deployment model.

## Production publication and repeatable checks

The audited public release and local candidate have different script hashes. Observed public entry: `/assets/index-wLBElIcw.js`. Verified final local entry: `/assets/index-BjWULjbO.js`. Do not describe the new interactions page, metadata, footer, accessibility repairs, or response hardening as already deployed.

The existing ignored `.env.local` was preserved and points at a development API. For a production build, explicitly configure the real Azure value in Vercel or the invoking shell. Vite embeds environment values at build time. For PowerShell:

```powershell
cd frontend
$env:VITE_API_BASE_URL = 'https://dawai-api.azurewebsites.net/api/v1'
npm.cmd run build
npm.cmd run audit:api
npm.cmd run audit:static
```

After deploying this candidate, repeat the normal-security live browser audit, verify that `/interactions` and an unknown route render their intended pages, and verify that favicon, social image, robots.txt, sitemap.xml, updated footer notices, and the added response headers are served as actual production assets/content. Then recheck Azure health and Vercel-origin requests, and restore/retest the nearby-pharmacy provider before advertising live pharmacy results as available. Publication/reverification and the live pharmacy-provider issue remain launch items.
