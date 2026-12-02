# Dawai (دوائي) — Mobile Application Technical & Implementation Plan

> **Purpose:** Complete, self-contained engineering blueprint for building the **Dawai (دوائي)** mobile application (iOS & Android) in a dedicated Git branch, integrating with the existing live Dawai FastAPI backend on Azure, **Supabase** (Auth + User Medication Cabinet), and **Google Calendar API** (automated recurring medication reminders).
>
> **Audience:** Any human engineer or AI coding agent picking up this task cleanly from scratch or continuing mid-implementation.

---

## 1. Branching, Workspace & Scope Rules

1. **Dedicated Branch:** Create and work exclusively on branch `feat/mobile-app` branched from `dev`:
   ```bash
   git checkout dev
   git pull origin dev
   git checkout -b feat/mobile-app
   ```
2. **Workspace Location:** All mobile code lives inside `mobile/` at the repository root (`d:\dev\Dawaii\mobile`), keeping `backend/` and `frontend/` untouched on this branch.
3. **Zero Regressions on Existing Apps:**
   - Do **not** modify `backend/` or `frontend/` unless a backend endpoint change is explicitly approved.
   - Never read, log, or commit `.env` files or secrets (only commit `mobile/.env.example`).
4. **Offline AI Features Note:** As of `2026-12-02`, `/api/v1/chat` returns `501 NOT_IMPLEMENTED` and `/api/v1/rx/extract` may return `503 VISION_UNAVAILABLE` when the external vision worker tunnel is offline. The mobile app must handle `503` gracefully with a clean Arabic message and never crash.

---

## 2. UI/UX Design Intake (Google Stitch Export)

Before implementing screens, ingest the exported Google Stitch assets (expected in a local folder provided by the owner, e.g. `d:\dev\dawai-stitch\`):
- **Preferred Export:** HTML + Tailwind CSS code files per screen + PNG visual references.
- **Mapping Rule:** Preserve exact spacing, card radii (`18px–20px`), color tokens, RTL alignment, and visual hierarchy from the Stitch screens while translating Tailwind web classes to **NativeWind (React Native Tailwind)**.

### 2.1 Brand Design System (WCAG AA Compliant)

| Token | Light Mode | Dark Mode | Usage |
|---|---|---|---|
| `bg-base` | `#F6F7F6` | `#1A2E23` | App background |
| `bg-card` | `#FFFFFF` | `#223A2D` | Elevated cards |
| `bg-tint` | `#EAF1E9` | `#294436` | Subtle highlights, pills, summary strips |
| `border-subtle` | `#DCE5DD` | `#325241` | 1px card borders |
| `brand-pine` | `#2F4D3C` | `#F6F7F6` | Primary buttons, active tab, logo wordmark |
| `brand-forest` | `#3F624F` | `#B7CEBE` | Secondary labels (WCAG AA `>= 4.5:1`) |
| `brand-sage` | `#8CA893` | `#8CA893` | Logo serpent, subtle glows, accents |
| `text-primary` | `#16281E` | `#F6F7F6` | Headings & primary body |
| `text-muted` | `#4A6657` | `#B7CEBE` | Subtitles & metadata |
| `status-success` | `#2E7D52` | `#4ADE80` | Grade A match, savings badge, dose taken |
| `status-warning` | `#C97A16` | `#FBBF24` | Caution flags, NTI, stale price notice |
| `status-danger` | `#C93B3B` | `#F87171` | Contraindicated interaction, Do Not Crush |

### 2.2 Typography & RTL Rules
- **Arabic UI Font:** `Cairo` (`400 Regular`, `600 SemiBold`, `700 Bold`, `900 Black` for logo wordmark).
- **Latin / Numeric Font:** `Inter` (`400`, `600`, `700`) for English drug names, strengths (`500 mg`), and EGP prices.
- **Strict RTL:** Enforce RTL via `I18nManager.forceRTL(true)` at bootstrap. Wrap English drug names, active ingredients, and `pharmacology_en` in explicit `writingDirection: 'ltr'` containers.
- **Touch Targets:** Minimum `48x48dp` interactive targets across all buttons, filters, checkboxes, and bottom tabs.

### 2.3 Animated Splash Screen Geometry (Bowl of Hygieia + "دوائي")
Reproduce the brand's exact SVG reveal animation using `react-native-svg` + `react-native-reanimated` (viewBox normalized from original `1920x1080` coordinates):
- **Stem:** `M1078 402H1106V612H1078Z` (Deep Pine `#2F4D3C` / Light `#F6F7F6` in dark mode)
- **Cup:** `M962 298H1220C1214 358 1165 400 1106 402H1078C1018 400 968 358 962 298Z`
- **Base:** `M1015 645C1040 622 1068 614 1092 614C1122 614 1150 624 1167 645Z`
- **Serpent:** `M1058 610C1075 610 1100 608 1120 600C1148 585 1138 564 1110 556C1075 548 1038 540 1030 510C1022 478 1050 452 1100 435C1150 418 1195 395 1208 362C1214 345 1214 335 1210 305C1205 268 1170 234 1120 230C1085 228 1050 240 1026 262` (strokeWidth `30`, Sage `#8CA893`, rounded caps)
- **Sequence (~2.2s for snappy mobile UX):** Radial sage pulse → cup/stem/base stroke-to-fill → serpent coils upward → emblem slides right while `"دوائي"` reveals RTL → fade into Auth or Home.

---

## 3. Tech Stack & Architecture

- **Framework:** **React Native + Expo (SDK 52+, TypeScript)** with **Expo Router** (file-based routing).
- **Styling:** **NativeWind v4** (Tailwind CSS for React Native) + Light/Dark theme provider persisted in `AsyncStorage`.
- **State & Data Fetching:** **TanStack Query (React Query)** for caching Dawai API responses + **Zustand** for lightweight UI/session state.
- **Auth & User Data:** **`@supabase/supabase-js`** with **`expo-secure-store`** session adapter (never store tokens in plain AsyncStorage).
- **Google OAuth & Calendar:** `expo-auth-session` / `expo-web-browser` via Supabase Google OAuth provider requesting `https://www.googleapis.com/auth/calendar.events` + direct Google Calendar REST API v3 calls.
- **Offline Backup Reminders:** **`expo-notifications`** (scheduled local recurring notifications whenever a medication is saved, even if Google Calendar is not connected).
- **Camera & Barcode:** **`expo-camera`** (EAN-13 / GTIN-14 / GS1 DataMatrix barcode scanning + Rx photo capture) + **`expo-image-picker`** (gallery upload).
- **Maps & Geolocation:** **`expo-location`** + OpenStreetMap Leaflet inside `react-native-webview` (zero Google Maps billing required, mirrors web app) OR `react-native-maps`, with deep links to Google Maps (`navigation_url` returned by API).
- **Icons & Animations:** `lucide-react-native`, `react-native-svg`, `react-native-reanimated`, `react-native-gesture-handler`, `react-native-safe-area-context`.

### 3.1 Proposed Folder Structure (`mobile/`)

```text
mobile/
├── app/                          # Expo Router screens
│   ├── _layout.tsx               # Root provider (RTL, Fonts, QueryClient, Auth, Theme)
│   ├── index.tsx                 # Animated Splash -> redirects to (auth) or (tabs)
│   ├── (auth)/
│   │   ├── welcome.tsx           # Google Sign-In, Email/Password, "Continue as Guest"
│   │   └── register.tsx          # Email/Password registration
│   ├── (tabs)/
│   │   ├── _layout.tsx           # 5-tab RTL bottom bar
│   │   ├── home.tsx              # Greeting, Search pill, Next Dose card, Quick Actions
│   │   ├── search.tsx            # Instant search, filters, pagination, barcode button
│   │   ├── medications.tsx       # "أدويتي": 7-day strip, interaction alert, daily timeline
│   │   ├── pharmacies.tsx        # Map + list, 24/7 & delivery filters, area search
│   │   └── profile.tsx           # Account, Google Calendar sync status, allergies, theme
│   ├── drugs/
│   │   ├── [id].tsx              # Drug details, price, safety flags, 6-section Arabic leaflet
│   │   └── [id]/alternatives.tsx # Grade A / B / C / D alternatives + savings comparison
│   ├── scan-barcode.tsx          # Full-screen EAN/GS1 barcode scanner modal
│   ├── scan-rx.tsx               # Prescription camera/gallery upload + results
│   ├── categories/
│   │   ├── index.tsx             # 16 medical categories grid
│   │   └── [slug].tsx            # Paginated drugs in category
│   ├── interactions.tsx          # Manual + auto drug-to-drug interaction checker
│   └── add-medication.tsx        # Add/edit medication + Google Calendar & local reminder modal
├── src/
│   ├── api/
│   │   ├── dawaiClient.ts        # Typed HTTP client for Azure Dawai API
│   │   ├── types.ts              # Mirrored from frontend/src/types/api.ts + backend/app/schemas.py
│   │   └── queries.ts            # TanStack Query hooks
│   ├── services/
│   │   ├── supabase.ts           # Supabase client with expo-secure-store adapter
│   │   ├── auth.ts               # Google OAuth (with Calendar scope), Email Auth, Guest mode
│   │   ├── medications.ts        # CRUD for user_medications & dose_logs
│   │   ├── googleCalendar.ts     # Google Calendar v3 event create/update/delete (RRULE)
│   │   └── notifications.ts      # expo-notifications local reminder scheduler
│   ├── components/               # Reusable UI (DrugCard, SafetyBanner, LeafletAccordion, etc.)
│   ├── theme/                    # Color tokens, Light/Dark context
│   └── utils/
│       └── drugDisplay.ts        # Full Arabic FORM_AR (all 20+ forms), price & date formatters
├── assets/                       # Logo PNG/SVG, Cairo & Inter fonts
├── supabase/
│   └── migrations/
│       └── 001_mobile_user_meds.sql
├── app.json
├── package.json
├── tailwind.config.js
├── tsconfig.json
└── .env.example
```

---

## 4. Backend API Integration Contract (Live Azure)

- **Base URL:** `https://dawai-api.azurewebsites.net/api/v1` (configured via `EXPO_PUBLIC_DAWAI_API_URL`)
- **Image CDN Host:** `https://pub-843223ddc562452ba36cfb7886363622.r2.dev` (27,584 WebP box images)
- **Standard Envelope:**
  - Success: `{ "success": true, "data": ... }`
  - Error: `{ "success": false, "error": { "code": string, "message": string, "details": [...] } }`

| Feature | Endpoint | Notes |
|---|---|---|
| Health | `GET /health` | `drug_count: 30401`, `data_version`, `status: "ok"` |
| Search (with Paging) | `GET /drugs/search?q=&limit=20&page=1&dosage_form=&max_price=&in_core_only=&hide_unavailable=` | Supports `page` (`1..20`), `limit` (`1..25`), `did_you_mean`, barcode queries |
| Barcode Lookup | `GET /drugs/by-barcode/{barcode}` | Supports EAN-13, GTIN-14, and GS1 DataMatrix `(01)...` |
| Drug Details | `GET /drugs/{id}` | Includes `price_egp`, `price_stale`, `price_updated_at`, `pack_size_display`, `price_status_ar`, and **6 Arabic clinical leaflet fields**: `overview_ar`, `ingredients_ar`, `dosage_ar`, `side_effects_ar`, `contraindications_ar`, `warnings_ar` |
| Safe Alternatives | `GET /drugs/{id}/alternatives` | Returns `safety_flags`, `equivalents` (Grade A), `related_options` (Grade B/C), `therapeutic_alternatives` (Grade D), `equivalents_note`, `insufficient_reason`, `disclaimer` |
| Drug Interactions | `GET /interactions/check?drug_ids=1,2,3` | Accepts 2..10 drug IDs; returns `has_contraindicated`, `interactions` (`CONTRAINDICATED` / `MAJOR`), `disclaimer` |
| Categories | `GET /categories` & `GET /categories/{slug}/drugs?page=1&limit=20&core_only=true` | 16 normalized categories with `total_pages` |
| Nearby Pharmacies | `GET /pharmacies/nearby?lat=&lon=&radius=3000&limit=30&only_24_hours=false&only_delivery=false` | Merges OSM + local Aswan seed; supports `districts` & `warnings` |
| Area Search | `GET /pharmacies/areas?q=` | Egypt-only Arabic geocoding |
| Rx Extraction | `POST /rx/extract` (`multipart/form-data`, field `image`) | Handle `503 VISION_UNAVAILABLE` and `415`/`413` gracefully |

---

## 5. Shared Supabase Database Schema & Real-Time Web/Mobile Sync

To keep **Web and Mobile in real-time sync** (adding a medication on Web notifies Mobile, and marking a dose taken on Mobile updates Web immediately), the mobile app connects directly to the shared RLS-protected patient tables (with additive columns applied in `mobile/supabase/migrations/001_mobile_user_meds.sql`):

1. **`public.patient_profiles`** (PK: `id` = `auth.users.id`, RLS: `id = auth.uid()`):
   - `full_name`, `age`, `gender`, `is_pregnant_or_lactating`, `chronic_conditions` (`text[]`), `allergies` (`text[]`), `reminder_lead_minutes` (`int`, default `10`), `google_calendar_enabled` (`boolean`), `google_calendar_id` (`text`, default `'primary'`).
2. **`public.patient_medications`** (`user_id` -> `auth.users.id`, RLS: `user_id = auth.uid()`):
   - `product_id` (`bigint`, maps to catalog `drug_id`), `drug_name` (`text not null`), `drug_name_en`, `active_ingredient` (`text`), `dosage`, `schedule_times` (`text[]`, `"HH:MM"`), `calendar_synced` (`boolean`), `google_event_ids` (`text[]`), `start_date`, `end_date`, `notes`, `is_active`, `strength_display`, `dosage_form`, `image_url`, `times_per_day`, `meal_relation`, `is_chronic`, `local_notification_ids` (`text[]`).
3. **`public.medication_logs`** (`user_id` -> `auth.users.id`, `medication_id` -> `patient_medications.id`):
   - `scheduled_date` (`date`, `YYYY-MM-DD` Africa/Cairo), `scheduled_time` (`text`, `"HH:MM"`), `UNIQUE(medication_id, scheduled_date, scheduled_time)`, `status` (`'taken' | 'skipped' | 'pending' | 'snoozed'`), `acted_at` (`timestamptz`).
- **Supabase Redirect URLs:** `dawai://auth/callback` and `exp://**`.
- **Realtime:** `MedicationsContext.tsx` subscribes to `postgres_changes` on `patient_medications`, `medication_logs`, and `patient_profiles` filtered to the authenticated user.

---

## 6. Google Calendar Sync Architecture

1. **OAuth Configuration (Google Cloud Console + Supabase Auth):**
   - Enable **Google Calendar API** in Google Cloud Console.
   - Configure OAuth Client IDs (Web client for Supabase + Android/iOS redirect scheme `dawai://auth/callback`).
   - In Supabase Dashboard → Authentication → Providers → Google, connect the Client ID/Secret.
   - When calling `supabase.auth.signInWithOAuth({ provider: 'google', options: { scopes: 'https://www.googleapis.com/auth/calendar.events', queryParams: { access_type: 'offline', prompt: 'consent' } } })`, store `session.provider_token` securely in `expo-secure-store`.
2. **Event Creation (`src/services/googleCalendar.ts`):**
   - For each scheduled time in `dose_times` (e.g. `09:00`, `21:00`), create a Google Calendar event via `POST https://www.googleapis.com/calendar/v3/calendars/primary/events`:
     - `summary`: `💊 موعد دواء: {drug_name_ar || drug_name_en}`
     - `description`: `{strength_display} · {dose_instruction} ({meal_relation_ar})\nتنبيه عبر تطبيق دوائي`
     - `start` / `end`: `15`-minute block in `Africa/Cairo` timezone
     - `recurrence`: `["RRULE:FREQ=DAILY"]` (for chronic) or `["RRULE:FREQ=DAILY;UNTIL=YYYYMMDDT235959Z"]` (for fixed duration)
     - `reminders`: `{ "useDefault": false, "overrides": [{ "method": "popup", "minutes": reminder_lead_minutes }] }`
   - Save returned `event.id` list into `user_medications.google_calendar_event_ids`.
3. **Update / Delete Sync:**
   - Editing or archiving a medication deletes old `google_calendar_event_ids` (`DELETE /events/{id}`) and recreates updated events.
4. **Offline & Non-Google Fallback:**
   - Always schedule matching local notifications via `expo-notifications` so users get reliable on-device alerts even without internet or without Google Calendar linked.
   - If `provider_token` expires (`401`), prompt a clean one-tap `"إعادة ربط تقويم جوجل"` banner instead of failing silently.

---

## 7. Mandatory Clinical Safety Guardrails

1. **Never** provide medical diagnosis, symptom-to-drug prescriptions, or personal dosage calculations.
2. **Always** display the Arabic medical disclaimer on Drug Details, Alternatives, and Interactions screens:
   > *"المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، وتأكد من السعر في الصيدلية."*
3. **Prominent Safety Flags:** Render `NTI`, `DO_NOT_CRUSH`, `CONTROLLED`, and `PREGNANCY_RISK` badges clearly using high-contrast Amber/Coral cards.
4. **Automatic Cabinet Interaction Check:** Whenever `user_medications` has `>= 2` active drugs with non-null `drug_id`, automatically call `GET /api/v1/interactions/check?drug_ids=...` and display a top Coral alert card on the `"أدويتي"` screen if any `CONTRAINDICATED` or `MAJOR` interaction is detected.
5. **Allergy Cross-Check:** If the user added allergies in `user_medical_profiles`, highlight a warning banner on `DrugDetails` if any `active_ingredients` matches.

---

## 8. Phased Implementation Roadmap

### Phase 0 — Branch, Scaffold & Design Tokens
- Create `feat/mobile-app` from `dev`.
- Initialize Expo TypeScript app in `mobile/` with Expo Router, NativeWind v4, `Cairo` + `Inter` fonts, RTL bootstrap, Light/Dark theme context, and `.env.example`.
- **Gate:** `npx tsc --noEmit` passes and blank themed RTL app boots in Expo Go.

### Phase 1 — Animated Splash & Supabase Auth
- Build animated Bowl of Hygieia + `"دوائي"` splash screen (`app/index.tsx`).
- Configure Supabase client with `expo-secure-store`.
- Implement Welcome/Sign-In (`Google` + `Email/Password` + `Guest` mode) and Registration screens matching Stitch export.
- **Gate:** Sign in with Email, Google OAuth, and Guest mode all route cleanly to `(tabs)/home`.

### Phase 2 — Live Dawai Catalog (Home, Search, Barcode, Categories)
- Implement `dawaiClient.ts`, `types.ts`, and `drugDisplay.ts` (all Arabic dosage forms).
- Build Home dashboard, Search screen (filters + `page` pagination + `did_you_mean`), Barcode Scanner (`expo-camera` → `/drugs/by-barcode/{code}`), and 16 Categories browser.
- **Gate:** Live search (`panadol`, `augmentin`, Arabic queries, barcode scan) loads real Azure data with R2 WebP images and zero text overlap at `390x844`.

### Phase 3 — Drug Details, 6-Section Arabic Leaflet & Alternatives
- Build `drugs/[id].tsx` with zoomable box image, price freshness badge, safety flag banners, 6-section Arabic leaflet accordions, collapsible `pharmacology_en`, and `"أضف لأدويتي"` CTA.
- Build `drugs/[id]/alternatives.tsx` with Grade A / B-C / D tabs, savings badges, and pharmacist/doctor guidance banners.
- **Gate:** Verified against `Augmentin ES-600`, `Panadol Joint 665mg ER`, `Concor Plus`, and `Warfarin` (NTI flag).

### Phase 4 — "أدويتي" Cabinet, Auto Interaction Check & Google Calendar Sync
- Apply `001_mobile_user_meds.sql` in Supabase.
- Build `medications.tsx` (7-day strip, auto `/interactions/check` alert card, Morning/Afternoon/Evening timeline, check-off `dose_logs`).
- Build `add-medication.tsx` modal + `googleCalendar.ts` (create/update/delete recurring events) + `notifications.ts` local backup reminders.
- Wire `"الجرعة القادمة"` (Next Dose) live card on Home screen.
- **Gate:** Adding a medication creates a Supabase row, schedules a local notification, creates a recurring Google Calendar event, and triggers an interaction alert when e.g. Warfarin + Ibuprofen are both added.

### Phase 5 — Nearby Pharmacies, Rx Scanner & Profile
- Build `pharmacies.tsx` (GPS + area search + 24/7 & delivery filters + map/list toggle + Google Maps directions).
- Build `scan-rx.tsx` (camera/gallery → `POST /rx/extract` with clean `503` fallback + "Add all to My Meds" / "Check interactions").
- Build `profile.tsx` (account info, Google Calendar reconnect/status, allergies editor, Dark Mode toggle, sign out).
- **Gate:** All 5 tabs + modals work end-to-end on Android/iOS.

### Phase 6 — Polish, QA & Presentation Build
- Run `npx tsc --noEmit` and audit WCAG AA contrast in both Light and Dark themes.
- Verify offline/error states (`503`, `429`, no internet).
- Build shareable Android preview APK via EAS (`eas build -p android --profile preview`) for presentation testing.

---

## 9. Required Environment Variables (`mobile/.env.example`)

```env
EXPO_PUBLIC_DAWAI_API_URL=https://dawai-api.azurewebsites.net/api/v1
EXPO_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
EXPO_PUBLIC_SUPABASE_ANON_KEY=YOUR_SUPABASE_ANON_KEY
EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID=YOUR_GOOGLE_WEB_CLIENT_ID
EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID=YOUR_GOOGLE_ANDROID_CLIENT_ID
EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID=YOUR_GOOGLE_IOS_CLIENT_ID
```

---

## 10. Handoff Checklist for Next Agent

When starting or resuming work on `feat/mobile-app`:
1. Confirm you are on branch `feat/mobile-app` (never push experimental mobile code directly to `dev`).
2. Check if the user has placed the Google Stitch export folder locally (e.g. `d:\dev\dawai-stitch\`) and inspect all exported HTML/PNG screens before coding UI.
3. Verify Supabase credentials and Google OAuth Client IDs are provided in `mobile/.env` (gitignored) before testing Auth/Calendar flows.
4. Keep `docs/MOBILE_APP_PLAN.md` updated with checkmarks as each phase completes.
