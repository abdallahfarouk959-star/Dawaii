# Dawai Backend API Contract (v0.3 / PRD v0.2 + DECISIONS v0.3)

**Audience:** Frontend integration (`frontend/src/types/api.ts` and `frontend/src/services/dawaiApi.ts`, owned by Abdallah) and QA.
**Base URL:** `/api/v1`
**Content-Type:** `application/json`
**Authentication:** None (stateless, anonymous public API).

All JSON examples below were captured verbatim from FastAPI `TestClient` against the backend fixture database (`backend/tests/conftest.py`).

---

## 1. Envelopes and Transport Rules

- **Success envelope:** `{"success": true, "data": ...}` — never contains a `meta` property.
- **Error envelope:** `{"success": false, "error": {"code": "...", "message": "...", "details": [...]}}` — applies to **every** error, including validation errors (`422`), unknown routes (`404`), wrong HTTP methods (`405`), oversized bodies (`413`), rate limits (`429`), reserved endpoints (`501`), degraded catalog (`503`), and unexpected errors (`500`).
- **Missing vs zero:** missing prices are always `null`, never `0`. Unknown fields are `null`, never `""` or `false`.
- **Request ID:** send optional `X-Request-ID` matching `^[A-Za-z0-9_-]{8,64}$`; invalid or omitted values are replaced with a generated hex ID. Always returned in the `X-Request-ID` response header (exposed via CORS `Access-Control-Expose-Headers`).
- **CORS:** explicit origin allowlist (`DAWAI_CORS_ORIGINS`), `allow_credentials=false`, methods `GET, POST`, headers `Content-Type, X-Request-ID`, exposed `X-Request-ID`. Even `413`, `429`, and `500` responses include `Access-Control-Allow-Origin` for allowed origins.
- **Body size limits:** `16 KiB` for all routes; `8 MiB` exclusively for `POST /api/v1/rx/extract`.
- **Rate limits (sliding 60 s window, per client IP):**
  - Default endpoints: `120/min` (`DAWAI_RATE_LIMIT_PER_MINUTE`)
  - `GET /api/v1/health`: `60/min`
  - `POST /api/v1/rx/extract` and `POST /api/v1/chat`: `10/min` (`DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE`)
  - Exceeded → `429 RATE_LIMITED` with `Retry-After` header (seconds).
- **Drug image URLs:** `image_url` is included on `DrugSummary` (so it appears on search cards, drug details, and alternative cards). By default (`DAWAI_EXPOSE_IMAGE_URLS=true`), HTTPS URLs (no credentials, length ≤ 500) matching an exact hostname in `DAWAI_ALLOWED_IMAGE_HOSTS` (default: `pub-843223ddc562452ba36cfb7886363622.r2.dev`, our Cloudflare R2 bucket hosting 23,015 drug images) are returned; all others return `null`. Set `DAWAI_EXPOSE_IMAGE_URLS=false` to hide all `image_url` fields (`null`).

### Frontend Alignment Notes (vs `landing` mock client)

| Item | Old `landing` client assumption | Authoritative Backend Contract |
| --- | --- | --- |
| Success envelope | `{request_id, api_version, snapshot_id, data, evidence[]}` | `{success: true, data}` |
| Error envelope | `{request_id, api_version, errors[]}` | `{success: false, error: {code, message, details[]}}` |
| Search path | `GET /api/v1/search` | `GET /api/v1/drugs/search?q=&limit=` |
| Search payload | `{hits[{product, score 0-1, match_method}], total, limit, offset, has_more}` | `{query, normalized_query, did_you_mean, total, items[DrugSummary + match_score 0-100 + matched_on]}` |
| Drug ID | `product_id: string` | `id: int` (JS-safe 52-bit integer, `1 <= id < 2**53`) |
| Safety flags | `nti_status / do_not_crush_status` | `safety_flags: SafetyFlagOut[]` (verbatim DB texts) |
| Alternatives | `{assessment, reason_codes, candidates[]}` | `{drug, safety_flags, equivalents, related_options, therapeutic_alternatives, equivalents_note, insufficient_reason, disclaimer}` |
| Rx upload | `POST /api/v1/scan-rx` | `POST /api/v1/rx/extract` (currently `501 NOT_IMPLEMENTED`) |
| Enum casing | lower-case (`tablet`, `immediate`) | UPPER-CASE (`TABLET`, `IMMEDIATE`, `EXTENDED`, `UNSPECIFIED`) |

---

## 2. Enums and Stable Error Codes

### Enums (`Literal` types in `backend/app/schemas.py`)

| Field | Allowed Values |
| --- | --- |
| `HealthData.status` | `"ok"` \| `"degraded"` |
| `DrugSummary.release_type` | `"IMMEDIATE"` \| `"EXTENDED"` \| `"UNSPECIFIED"` |
| `SearchItem.matched_on` | `"name_en"` \| `"name_ar"` \| `"active_ingredient"` |
| `AlternativeItem.match_grade` | `"A"` \| `"B"` \| `"C"` \| `"D"` |
| `AlternativeItem.compare_basis` | `"PER_UNIT"` \| `"PER_ML"` \| `"PER_G"` \| `null` |
| `AlternativeItem.price_note` | `"STALE_PRICE"` \| `"PRICE_MISSING"` \| `"BASIS_MISMATCH"` \| `null` |
| `AlternativesResponse.equivalents_note` | `"INSUFFICIENT_DATA"` \| `"NONE_FOUND"` \| `null` |
| `SafetyFlagOut.type` | `"NTI"` \| `"DO_NOT_CRUSH"` \| `"CONTROLLED"` \| `"PREGNANCY_RISK"` |
| `SafetyFlagOut.severity` | `"INFO"` \| `"CAUTION"` |
| `InteractionItem.severity` | `"CONTRAINDICATED"` \| `"MAJOR"` |
| `SafetyFlagOut.verification_status` / `Evidence.verification_status` | `"PRELIMINARY"` \| `"PHARMACIST_REVIEWED"` |

### Stable Error Codes

| HTTP Status | Error Code | When Returned |
| --- | --- | --- |
| `400` | `BAD_REQUEST` | Malformed request or invalid `Content-Length` header |
| `404` | `DRUG_NOT_FOUND` | Unknown `drug_id` or integer outside `1 <= id < 2**53` |
| `404` | `CATEGORY_NOT_FOUND` | Unknown patient category slug |
| `404` | `NOT_FOUND` | Unknown route |
| `405` | `METHOD_NOT_ALLOWED` | Disallowed HTTP method on a valid route |
| `413` | `FILE_TOO_LARGE` | Request body exceeds `16 KiB` (or `8 MiB` on `/rx/extract`) |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | Reserved for future `/rx/extract` media validation |
| `422` | `QUERY_TOO_SHORT` | Search `q` has fewer than 2 characters after NFKC + unsafe-char stripping |
| `422` | `VALIDATION_ERROR` | Missing/invalid params, `q` > 100 chars, `limit` outside `1..25`, non-int `drug_id`, invalid chat request or conversation state |
| `429` | `RATE_LIMITED` | Sliding-window rate limit exceeded (`Retry-After` header included) |
| `500` | `INTERNAL_ERROR` | Unexpected server error (generic message, never leaks internals) |
| `501` | `NOT_IMPLEMENTED` | Reserved endpoint (`POST /rx/extract`) |
| `503` | `SERVICE_UNAVAILABLE` | Database unavailable, schema mismatch in development degraded mode, or required chat/catalog dependencies not ready |
| `503` | `PHARMACIES_UNAVAILABLE` | Every Overpass mirror failed, or the pharmacy proxy is temporarily saturated |
| `503` | `GEOCODING_UNAVAILABLE` | The configured area-search provider is unavailable, rate limited, or returned an invalid response |

---

## 3. Endpoints (Verbatim `TestClient` Examples)

### 3.1 `GET /api/v1/health`

Liveness and dataset metadata. Never exposes file paths, connection URLs, SHA hashes, or exception text.

**Request:** `GET /api/v1/health`

**Response (`200 OK`):**
```json
{
  "success": true,
  "data": {
    "status": "ok",
    "database": true,
    "drug_count": 12,
    "data_version": "test",
    "data_source": "test-data",
    "data_updated_at": "2026-06-01"
  }
}
```

When degraded (development with missing DB or `schema_version` mismatch), returns `200 OK` with `status: "degraded"`, `database: false`, `drug_count: 0`, and `null` metadata fields.

---

### 3.2 `GET /api/v1/drugs/search`

Arabic/English normalized and typo-tolerant search.

- Query params:
  - `q` (required string): NFKC-normalized; control (`\x00-\x1f`, `\x7f`), zero-width, and bidi characters stripped; trimmed; must have `2 <= length <= 100`.
  - `limit` (optional int, default `10`, range `1..25`).
  - `dosage_form` (optional string, e.g. `TABLET`, `SYRUP`, `CAPSULE`).
  - `max_price` (optional float > 0): filters out items without a price or priced above `max_price`.
  - `exclude_ingredient` (optional string, `2..100` chars): allergy-safe filter excluding matching active ingredients.
  - `in_core_only` (optional bool, default `false`): return only core catalog medicines.
  - `hide_unavailable` (optional bool, default `false`): exclude products flagged as unavailable/discontinued.

**Request:** `GET /api/v1/drugs/search?q=BrandA&limit=10`

**Response (`200 OK`):**
```json
{
  "success": true,
  "data": {
    "query": "BrandA",
    "normalized_query": "branda",
    "did_you_mean": null,
    "total": 7,
    "items": [
      {
        "id": 1,
        "name_en": "BrandA 500",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": 32.0,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "image_url": null,
        "match_score": 100.0,
        "matched_on": "name_en"
      },
      {
        "id": 2,
        "name_en": "BrandB 500",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": 24.5,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "image_url": null,
        "match_score": 83.3,
        "matched_on": "name_en"
      },
      {
        "id": 3,
        "name_en": "BrandC 500",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": null,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "image_url": null,
        "match_score": 83.3,
        "matched_on": "name_en"
      }
    ]
  }
}
```
*(In the fixture DB, `total` is `7` with items `1, 2, 3, 4, 5, 7, 6`; truncated above after item `3` for brevity.)*

**Query too short (`GET /api/v1/drugs/search?q=a` → `422 Unprocessable Entity`):**
```json
{
  "success": false,
  "error": {
    "code": "QUERY_TOO_SHORT",
    "message": "Query must be at least 2 characters.",
    "details": [
      {
        "field": "q",
        "message": "Minimum length is 2."
      }
    ]
  }
}
```

**Query too long (`GET /api/v1/drugs/search?q=<101 chars>` → `422 Unprocessable Entity`):**
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid fields.",
    "details": [
      {
        "field": "q",
        "message": "Maximum length is 100 characters."
      }
    ]
  }
}
```

---

### 3.3 `GET /api/v1/drugs/{drug_id}`

Fetch single drug details. Path parameter `drug_id` must satisfy `1 <= drug_id < 2**53`.

**Request:** `GET /api/v1/drugs/1`

**Response (`200 OK`; `image_url` is `null` in the fixture DB, or the verified R2 HTTPS URL on real drugs when `DAWAI_EXPOSE_IMAGE_URLS=true`):**
```json
{
  "success": true,
  "data": {
    "id": 1,
    "name_en": "BrandA 500",
    "name_ar": null,
    "active_ingredients": ["paracetamol"],
    "strength_display": "500 mg",
    "dosage_form": "TABLET",
    "release_type": "IMMEDIATE",
    "price_egp": 32.0,
    "price_updated_at": "2026-11-01",
    "price_stale": false,
    "manufacturer": "Example Pharma",
    "in_core": true,
    "category": "analgesic",
    "category_name_ar": "المسكنات والصداع وخافضات الحرارة",
    "pharmacology_en": null,
    "usage_ar": null,
    "unavailable": false,
    "image_url": null
  }
}
```

**Unknown or out-of-range ID (`GET /api/v1/drugs/9999` → `404 Not Found`):**
```json
{
  "success": false,
  "error": {
    "code": "DRUG_NOT_FOUND",
    "message": "Drug not found.",
    "details": []
  }
}
```

---

Drug details also include `category_name_ar: string | null` (the normalized patient category
label, or `null` when the source category is absent) and `pharmacology_en: string | null`
(the original database text). The existing `category` field preserves the source category.
These fields also appear in `AlternativesResponse.drug`.

The UI splits `usage_ar` on `|`, removes invisible formatting and leading list markers,
and renders the remaining text as RTL bullets. When no content remains, it displays
the recorded category, form, strength, ingredients, and any available pharmacology text,
with the note: **الوصف التفصيلي قيد المراجعة الصيدلانية**.
This summary adds no inferred indication, diagnosis, or dosage.

### 3.4 `GET /api/v1/drugs/{drug_id}/alternatives`

Returns drug details, safety flags, Grade A equivalents (`equivalents`, cap 30), Grade B/C options (`related_options`, caps 10/10), Grade D therapeutic alternatives (`therapeutic_alternatives`, cap 20), `equivalents_note` (`INSUFFICIENT_DATA` vs `NONE_FOUND` vs `null`), `insufficient_reason`, and the fixed `disclaimer`. Savings (`price_difference_egp`, `price_difference_pct`, `is_cheaper`) are computed per `compare_basis` **only** when both prices are present, fresh (`price_stale=false`), `savings_allowed=true`, and share the same `compare_basis`.

**Request:** `GET /api/v1/drugs/1/alternatives`

**Response (`200 OK`):**
```json
{
  "success": true,
  "data": {
    "drug": {
      "id": 1,
      "name_en": "BrandA 500",
      "name_ar": null,
      "active_ingredients": ["paracetamol"],
      "strength_display": "500 mg",
      "dosage_form": "TABLET",
      "release_type": "IMMEDIATE",
      "price_egp": 32.0,
      "price_updated_at": "2026-11-01",
      "price_stale": false,
      "manufacturer": "Example Pharma",
      "in_core": true,
      "category": "analgesic",
      "category_name_ar": "المسكنات والصداع وخافضات الحرارة",
      "pharmacology_en": null,
      "usage_ar": null,
      "unavailable": false,
      "image_url": null
    },
    "safety_flags": [],
    "equivalents": [
      {
        "id": 7,
        "name_en": "BrandG stale",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": 10.0,
        "price_updated_at": "2026-11-01",
        "price_stale": true,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "match_grade": "A",
        "compare_basis": "PER_UNIT",
        "compare_price_egp": 1.0,
        "price_difference_egp": null,
        "price_difference_pct": null,
        "is_cheaper": null,
        "price_note": "STALE_PRICE",
        "safety_flags": [],
        "evidence": {
          "data_source": "test-data",
          "data_updated_at": "2026-11-01",
          "verification_status": "PRELIMINARY",
          "bioequivalence": "NOT_VERIFIED",
          "matched_fields": {
            "active_ingredient": true,
            "strength": true,
            "dosage_form": true,
            "release_type": true,
            "route": true
          }
        }
      },
      {
        "id": 2,
        "name_en": "BrandB 500",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": 24.5,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "match_grade": "A",
        "compare_basis": "PER_UNIT",
        "compare_price_egp": 2.45,
        "price_difference_egp": -0.75,
        "price_difference_pct": -23.4,
        "is_cheaper": true,
        "price_note": null,
        "safety_flags": [],
        "evidence": {
          "data_source": "test-data",
          "data_updated_at": "2026-11-01",
          "verification_status": "PRELIMINARY",
          "bioequivalence": "NOT_VERIFIED",
          "matched_fields": {
            "active_ingredient": true,
            "strength": true,
            "dosage_form": true,
            "release_type": true,
            "route": true
          }
        }
      },
      {
        "id": 3,
        "name_en": "BrandC 500",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": null,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "match_grade": "A",
        "compare_basis": "PER_UNIT",
        "compare_price_egp": null,
        "price_difference_egp": null,
        "price_difference_pct": null,
        "is_cheaper": null,
        "price_note": "PRICE_MISSING",
        "safety_flags": [],
        "evidence": {
          "data_source": "test-data",
          "data_updated_at": "2026-11-01",
          "verification_status": "PRELIMINARY",
          "bioequivalence": "NOT_VERIFIED",
          "matched_fields": {
            "active_ingredient": true,
            "strength": true,
            "dosage_form": true,
            "release_type": true,
            "route": true
          }
        }
      }
    ],
    "related_options": [
      {
        "id": 4,
        "name_en": "BrandD 1000",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "1000 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": 32.0,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "match_grade": "B",
        "compare_basis": "PER_UNIT",
        "compare_price_egp": 3.2,
        "price_difference_egp": 0.0,
        "price_difference_pct": 0.0,
        "is_cheaper": false,
        "price_note": null,
        "safety_flags": [],
        "evidence": {
          "data_source": "test-data",
          "data_updated_at": "2026-11-01",
          "verification_status": "PRELIMINARY",
          "bioequivalence": "NOT_VERIFIED",
          "matched_fields": {
            "active_ingredient": true,
            "strength": false,
            "dosage_form": true,
            "release_type": true,
            "route": true
          }
        }
      },
      {
        "id": 5,
        "name_en": "BrandE 500 XR",
        "name_ar": null,
        "active_ingredients": ["paracetamol"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "EXTENDED",
        "price_egp": 32.0,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "match_grade": "C",
        "compare_basis": "PER_UNIT",
        "compare_price_egp": 3.2,
        "price_difference_egp": 0.0,
        "price_difference_pct": 0.0,
        "is_cheaper": false,
        "price_note": null,
        "safety_flags": [
          {
            "type": "DO_NOT_CRUSH",
            "severity": "CAUTION",
            "message_ar": "لا تسحق",
            "message_en": "Do not crush",
            "source": "test",
            "verification_status": "PRELIMINARY"
          }
        ],
        "evidence": {
          "data_source": "test-data",
          "data_updated_at": "2026-11-01",
          "verification_status": "PRELIMINARY",
          "bioequivalence": "NOT_VERIFIED",
          "matched_fields": {
            "active_ingredient": true,
            "strength": true,
            "dosage_form": true,
            "release_type": false,
            "route": true
          }
        }
      }
    ],
    "therapeutic_alternatives": [
      {
        "id": 8,
        "name_en": "Ibuprofen 400",
        "name_ar": null,
        "active_ingredients": ["ibuprofen"],
        "strength_display": "500 mg",
        "dosage_form": "TABLET",
        "release_type": "IMMEDIATE",
        "price_egp": 32.0,
        "price_updated_at": "2026-11-01",
        "price_stale": false,
        "manufacturer": "Example Pharma",
        "in_core": true,
        "match_grade": "D",
        "compare_basis": "PER_UNIT",
        "compare_price_egp": 3.2,
        "price_difference_egp": 0.0,
        "price_difference_pct": 0.0,
        "is_cheaper": false,
        "price_note": null,
        "safety_flags": [],
        "evidence": {
          "data_source": "test-data",
          "data_updated_at": "2026-11-01",
          "verification_status": "PRELIMINARY",
          "bioequivalence": "NOT_VERIFIED",
          "matched_fields": {
            "active_ingredient": false,
            "strength": false,
            "dosage_form": true,
            "release_type": true,
            "route": true
          }
        }
      }
    ],
    "equivalents_note": null,
    "insufficient_reason": null,
    "disclaimer": {
      "message_ar": "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، وتأكد من السعر في الصيدلية.",
      "message_en": "This information is for guidance only. Consult your pharmacist or doctor before changing any medicine, and confirm the price at the pharmacy."
    }
  }
}
```

**Insufficient data (`GET /api/v1/drugs/9/alternatives` → `200 OK`):**
```json
{
  "success": true,
  "data": {
    "drug": {
      "id": 9,
      "name_en": "Unparsed Strength",
      "name_ar": null,
      "active_ingredients": ["paracetamol"],
      "strength_display": null,
      "dosage_form": "TABLET",
      "release_type": "IMMEDIATE",
      "price_egp": 32.0,
      "price_updated_at": "2026-11-01",
      "price_stale": false,
      "manufacturer": "Example Pharma",
      "in_core": true,
      "category": "analgesic",
      "category_name_ar": "المسكنات والصداع وخافضات الحرارة",
      "pharmacology_en": null,
      "usage_ar": null,
      "unavailable": false,
      "image_url": null
    },
    "safety_flags": [],
    "equivalents": [],
    "related_options": [],
    "therapeutic_alternatives": [],
    "equivalents_note": "INSUFFICIENT_DATA",
    "insufficient_reason": "STRENGTH_UNPARSED",
    "disclaimer": {
      "message_ar": "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، وتأكد من السعر في الصيدلية.",
      "message_en": "This information is for guidance only. Consult your pharmacist or doctor before changing any medicine, and confirm the price at the pharmacy."
    }
  }
}
```

**None found (`GET /api/v1/drugs/10/alternatives` → `200 OK`):**
```json
{
  "success": true,
  "data": {
    "drug": {
      "id": 10,
      "name_en": "Lonely 250",
      "name_ar": null,
      "active_ingredients": ["lonelydrug"],
      "strength_display": "500 mg",
      "dosage_form": "TABLET",
      "release_type": "IMMEDIATE",
      "price_egp": 32.0,
      "price_updated_at": "2026-11-01",
      "price_stale": false,
      "manufacturer": "Example Pharma",
      "in_core": true,
      "category": "other",
      "category_name_ar": "الأورام والتخصصات الدقيقة",
      "pharmacology_en": null,
      "usage_ar": null,
      "unavailable": false,
      "image_url": null
    },
    "safety_flags": [],
    "equivalents": [],
    "related_options": [],
    "therapeutic_alternatives": [],
    "equivalents_note": "NONE_FOUND",
    "insufficient_reason": null,
    "disclaimer": {
      "message_ar": "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، وتأكد من السعر في الصيدلية.",
      "message_en": "This information is for guidance only. Consult your pharmacist or doctor before changing any medicine, and confirm the price at the pharmacy."
    }
  }
}
```

---

### 3.4.1 `GET /api/v1/categories`

Returns `{ "success": true, "data": DrugCategory[] }` with all 16 categories in the
order below, including categories with zero records. Each category contains:

| Field | Type |
| --- | --- |
| `slug` | string |
| `name_ar` | string |
| `name_en` | string |
| `description_ar` | string |
| `icon_key` | string |
| `core_count` | integer; records with `in_core=true` |
| `total_count` | integer; all catalog records in this category |

| Slug | Arabic name | Icon key |
| --- | --- | --- |
| `pain-fever` | المسكنات والصداع وخافضات الحرارة | `pain` |
| `cold-flu-cough` | البرد والإنفلونزا والكحة | `respiratory` |
| `antibiotics` | المضادات الحيوية ومضادات العدوى | `infection` |
| `digestive-stomach` | الجهاز الهضمي والمعدة والقولون | `digestive` |
| `allergy-sinus` | الحساسية والجيوب الأنفية | `allergy` |
| `vitamins-supplements` | الفيتامينات والمكملات الغذائية | `supplements` |
| `heart-blood-pressure` | القلب والضغط والدهون والسيولة | `heart` |
| `diabetes-endocrine` | السكري والغدد والهرمونات | `diabetes` |
| `bones-joints-muscles` | العظام والمفاصل والعضلات | `bones` |
| `neurology-psychiatry` | المخ والأعصاب والصحة النفسية | `neurology` |
| `dermatology-skin` | الجلدية والعناية بالبشرة | `skin` |
| `hair-care` | العناية بالشعر وتساقطه | `hair` |
| `eye-ear-nasal` | العيون والأذن والأنف | `senses` |
| `pediatrics-infant` | الأطفال وألبان الرضع | `children` |
| `womens-health` | صحة المرأة | `womens-health` |
| `oncology-specialty` | الأورام والتخصصات الدقيقة | `specialty` |

Normalization is deterministic and uses only the source `category`, with no inference
from the drug name or ingredients. Case and separators (including dots and hyphens)
are normalized. Keywords match whole terms and common class/plural variants, including
`couch`, `couph`, `myltivitamin`, `dietry`, and `antihyperlipidemic.statins`.
The earliest matching term in the source label wins; ties use the table order.
For example, `hair care.topical` maps to `hair-care`,
`ophthalmic.antibiotic` to `eye-ear-nasal`, and
`peptic ulcer.proton pump inhibitor` to `digestive-stomach`.
Unknown, blank, and null source categories map to `oncology-specialty`;
membership in this group does not imply that a product treats cancer.
Each record belongs to exactly one category, so totals do not overlap.
Counts include supplements, cosmetics, nutrition, and other catalog products.
`in_core` indicates catalog membership, not independent regulatory verification.

### 3.4.2 `GET /api/v1/categories/{slug}/drugs`

Query parameters:

| Parameter | Default | Accepted values |
| --- | --- | --- |
| `page` | `1` | integer, `1..10000` |
| `limit` | `20` | integer, `1..100` |
| `core_only` | `true` | boolean |

Success envelope data is a `CategoryDrugPage`:

```json
{
  "success": true,
  "data": {
    "slug": "hair-care",
    "page": 1,
    "limit": 20,
    "core_only": true,
    "total": 0,
    "total_pages": 0,
    "items": []
  }
}
```

The example shows an empty category; counts depend on the dataset. `items` contains
standard `DrugSummary` objects with numeric IDs, nullable prices, and the same image URL
filtering as search. Sorting is by lowercase English name, then numeric ID. `total`
reflects the selected `core_only` filter; `total_pages = ceil(total / limit)`.
An empty category has zero pages. A valid page beyond the final page returns an empty
list while preserving totals. Invalid parameters return `422 VALIDATION_ERROR`;
an unknown slug returns `404 CATEGORY_NOT_FOUND`; an unavailable catalog returns
`503 SERVICE_UNAVAILABLE`. Counts and browsing use the same normalization service.

The frontend route is `/categories`. Selection is stored in its URL query parameters
`category`, `page`, and `core_only`; changing the category or core filter resets page to 1.

### 3.4.3 `GET /api/v1/pharmacies/nearby`

Anonymous, API-key-free nearby-pharmacy lookup merging bundled Aswan records with
OpenStreetMap Overpass. The backend owns the local dataset in
`backend/app/data/aswan_pharmacies.json`; the frontend does not bundle pharmacy seed records.
This endpoint is independent of catalog database readiness and uses the normal gateway
rate limit and success/error envelopes. Pharmacy locations do not imply drug availability,
an open-now guarantee, or verified pharmacy contact information.

| Parameter | Default | Behavior |
| --- | --- | --- |
| `lat` | required | Finite float, `-90..90`; invalid values return `422 VALIDATION_ERROR` |
| `lon` | required | Finite float, `-180..180`; invalid values return `422 VALIDATION_ERROR` |
| `radius` | `3000` | Integer meters, clamped to `500..10000` |
| `limit` | `30` | Integer, clamped to `1..60` |
| `only_24_hours` | `false` | When true, include only records explicitly marked as 24-hour pharmacies |
| `only_delivery` | `false` | When true, exclude records explicitly marked as not offering delivery; unknown availability remains visible |

Malformed numeric or boolean values return `422 VALIDATION_ERROR`; out-of-range integer radius
and limit values are clamped rather than rejected.

Success data is `NearbyPharmaciesResponse`:

| Field | Type / meaning |
| --- | --- |
| `lat`, `lon` | floats; the original request coordinates |
| `radius` | integer; the effective clamped radius in meters |
| `total` | integer; unique merged pharmacies within the radius after service filters and before applying `limit` |
| `items` | `Pharmacy[]`, sorted by exact `distance_m`, then stable ID |
| `districts` | `PharmacyDistrict[]`; all bundled Aswan district names and centroid coordinates, independent of radius, filters, and result limit |
| `warnings` | string array; safe user-facing notices, including when only local results are available after an Overpass failure |

Each `PharmacyDistrict` contains `district: string`, `lat: number`, and `lon: number`.
These coordinates are averages of the bundled pharmacy coordinates in that district;
they are navigation presets, not administrative boundary definitions.

Each `Pharmacy` contains:

| Field | Type / meaning |
| --- | --- |
| `id` | string; stable local identifier such as `local:aswan-1`, or OSM type/ID such as `node/123` or `way/456` |
| `name` | string; preserved bundled name, or OSM `name:ar`, then `name`, then `name:en`, then `صيدلية (بدون اسم مسجل)` |
| `name_en` | string or null; `name:en` when different from the primary name |
| `lat`, `lon` | finite floats; bundled coordinates, node coordinates, or the center reported for a way |
| `distance_m` | float; straight-line Haversine distance in meters from the original request coordinates |
| `address` | string or null; preserved bundled address, or distinct OSM `addr:street`, `addr:district`, `addr:city` values joined with Arabic commas |
| `phone` | string or null; bundled phone, or OSM `phone` falling back to `contact:phone`; duplicate OSM records can fill a missing bundled phone |
| `opening_hours` | string or null; recorded local or OSM hours, without inferring current open/closed status |
| `is_24_7` | boolean; true for an explicit local 24-hour flag or OSM hours containing `24/7`; false is not an open/closed assertion |
| `navigation_url` | string; `https://www.google.com/maps/dir/?api=1&destination={lat},{lon}` |
| `district` | string or null; bundled district or OSM `addr:district`, falling back to `addr:suburb` |
| `has_delivery` | boolean or null; recorded delivery availability, with null representing unknown |

Nearby records with matching or conservatively similar normalized names are deduplicated
within 50 meters. Different names and geographically separate branches remain distinct.
Bundled records retain their stable ID, coordinates, and known metadata; duplicate OSM
records can fill missing metadata. Names are used only for record matching, not for
inferring services. Unknown delivery information is never converted to a negative value.

Both `node["amenity"="pharmacy"]` and `way["amenity"="pharmacy"]` are queried,
using `out center tags;`. The proxy tries these mirrors in order:

1. `https://overpass-api.de/api/interpreter`
2. `https://overpass.kumi.systems/api/interpreter`
3. `https://maps.mail.ru/osm/tools/overpass/api/interpreter`

Each mirror has an eight-second request deadline. Timeouts, network errors, unsuccessful
HTTP responses (including `429` and `5xx`), invalid JSON, and Overpass runtime remarks
fall through to the next mirror. If all mirrors fail but bundled records exist within
the requested radius, the response remains successful, with local results and a fixed
Arabic warning. Filters may legitimately reduce those local results to an empty list.
When there is no local coverage within the requested radius, the response is `503`
with code `PHARMACIES_UNAVAILABLE`; upstream details are not exposed.
Clients should allow at least 30 seconds for this endpoint's ordered fallback sequence.

Normalized Overpass candidates, including successful empty results, are cached for 1800 seconds
under `(round(lat, 3), round(lon, 3), radius)` in a bounded 128-entry LRU cache. The
upstream query uses that rounded center plus a 100-meter radius buffer, so reuse within
the grid does not drop pharmacies near the requested circle's edge. Every response
merges the bundled data, recomputes Haversine distances, filters to the original radius,
deduplicates, applies service filters, sorts, and only then applies `limit`.
Filters and limits do not become part of the cached candidate set.
A small-limit request therefore cannot truncate later cached results,
and neighboring requests do not inherit the first caller's distances. Concurrent
requests for the same grid/radius share one upstream lookup. Failed lookups are not cached.

The frontend renders this response directly and converts meters to display kilometers.
It does not merge local seeds, retain results from other reference points, or apply
service filters after the result limit. Its maximum search radius is 10 kilometers.

This cache and request coalescing are process-local. Public upstream services are free
and require no API key, but provide no uptime or unlimited-capacity guarantee. Keep
OpenStreetMap attribution visible and contact the pharmacy to confirm medicine stock.
The application access logger records route paths without query strings; deployment
and reverse-proxy logs should likewise avoid retaining precise location parameters.

### 3.4.4 `GET /api/v1/pharmacies/areas`

Submit-only Egyptian city/area search through a cached Nominatim proxy. The frontend
must call this endpoint only after an explicit search submission, never as autocomplete
or on each keystroke. Static city presets and GPS do not need geocoding requests.

| Parameter | Behavior |
| --- | --- |
| `q` | Required string; 2..120 characters after whitespace/invisible-character normalization |

Success is `{ "success": true, "data": PharmacyArea[] }`. Each `PharmacyArea` has
`id: string`, `display_name: string`, `lat: number`, and `lon: number`. At most five
valid, distinct results are returned; an unsuccessful search returns an empty array.
The upstream request sets `format=json`, `countrycodes=eg`, `accept-language=ar`,
`limit=5`, and `addressdetails=1`; results carrying a foreign country code or invalid
coordinates are discarded.

Area results, including empty arrays, are cached for 1800 seconds using the normalized,
case-insensitive query in a separate bounded 128-entry cache. A shared application
service serializes upstream geocoding and spaces request starts at least one second
apart across all users. The identifying User-Agent defaults to
`Dawaii/0.3 (nearby-pharmacies)`; set `DAWAI_OSM_USER_AGENT` to an identifying ASCII
application string with real operator contact information when appropriate. No
invented contact details or API keys are required. The HTTPS provider can be switched
without code changes through `DAWAI_NOMINATIM_SEARCH_URL` (default
`https://nominatim.openstreetmap.org/search`).

`422 VALIDATION_ERROR` indicates an invalid query. Provider timeouts, HTTP errors,
and malformed responses return `503 GEOCODING_UNAVAILABLE` with a fixed Arabic
message and are not cached. Follow the public service's acceptable-use policy at
`https://operations.osmfoundation.org/policies/nominatim/`: explicit searches only,
cache results, identify the application, and keep total application traffic at or
below one request per second. Deploy one shared geocoding proxy instance, or use a
shared limiter/cache across workers; independent multi-worker in-memory limiters
cannot enforce the public service's application-wide quota. For larger traffic,
switch the provider or self-host Nominatim. Do not send medicine names or patient
health data to area search.

### 3.4.3 `GET /api/v1/drugs/by-barcode/{barcode}`

Look up a drug directly by its EAN-13 / GTIN-14 barcode or full **GS1 DataMatrix / QR** string printed on Egyptian medicine boxes (automatically extracts the 13-digit GTIN from `(01)` + GTIN-14 payloads). Returns `Envelope[DrugDetail]` (`200 OK`), `404 DRUG_NOT_FOUND` if not indexed, or `422 VALIDATION_ERROR` for malformed inputs.

`DrugDetail` (returned by `/drugs/{id}`, `/drugs/by-barcode/{barcode}`, and `/drugs/{id}/alternatives`) also includes optional Schema v2 metadata fields: `barcode`, `old_price_egp`, `pack_size`, `pack_size_display`, `unit_price_egp`, `volume`, `usage_source`, `pharmacology_source`, `price_status_ar`, `therapeutic_uses`, `dispensing_status` (`CONTROLLED`, `HOSPITAL_ONLY`, `RX`, `OTC`, or `null`), and Arabic leaflet sections (`overview_ar`, `ingredients_ar`, `dosage_ar`, `side_effects_ar`, `contraindications_ar`, `warnings_ar`).

### 3.4.4 `GET /api/v1/interactions/check`

Check curated major and contraindicated pairwise drug-drug interactions across **2 to 10** drugs in one call.

- Query params: `drug_ids` (required string) — 2 to 10 unique comma-separated positive integer drug IDs (e.g. `?drug_ids=101,202`).
- Returns `Envelope[InteractionCheckResponse]` containing `drug_ids`, `checked_drugs: DrugSummary[]`, `total_interactions`, `has_contraindicated`, `interactions: InteractionItem[]` (sorted `CONTRAINDICATED` before `MAJOR`), and `disclaimer`.
- Returns `422 VALIDATION_ERROR` if fewer than 2 or more than 10 unique valid IDs are provided, and `404 DRUG_NOT_FOUND` if any requested drug ID does not exist.

### 3.5 `POST /api/v1/rx/extract` (Reserved)

Returns `501 NOT_IMPLEMENTED` immediately without parsing any body. Requests larger than `8 MiB` are rejected first by ASGI body-size middleware with `413 FILE_TOO_LARGE`.

**Request:** `POST /api/v1/rx/extract`

**Response (`501 Not Implemented`):**
```json
{
  "success": false,
  "error": {
    "code": "NOT_IMPLEMENTED",
    "message": "Prescription reading is not available yet.",
    "details": []
  }
}
```

---

### 3.6 `POST /api/v1/chat`

One stateless chat turn. The server uses deterministic guardrails and catalog tools; RAG answers use reviewed knowledge cards when available. An optional OpenAI-compatible provider may arrange approved fact IDs; it cannot author new clinical text, change a decision, or receive the raw question, profile, triage answers, or transcript. Any provider failure falls back locally. The server does not persist conversation transcripts or client-held state.

**Request fields:**

| Field | Type and validation |
| --- | --- |
| `message` | Required string; leading/trailing whitespace is stripped, then length must be `1..500` characters. Whitespace-only messages are invalid. |
| `state` | Optional `ChatState` object or `null`; omit it or send `null` for a new turn. |
| `state.symptom_id` | Optional string or `null`; on turns admitted by the input guardrail, a non-null value must identify a symptom in the loaded reviewed triage KB. |
| `state.answers` | String-valued object, default `{}`. On admitted turns, keys must identify known questions/red flags and values must be `"yes"`, `"no"`, or `"unknown"`; other IDs/values are rejected. |
| `recommended_drug_ids` | Optional array, default `[]`, of at most 20 strict integer catalog IDs (`1..9007199254740991`). Follow-up identity hints only; these never authorize recommendations or reuse screening answers. |
| `last_mentioned_drug_ids` | Optional array, default `[]`, of at most 20 strict integer catalog IDs. The client sends IDs returned after an explicit drug-name turn so a later pronoun can resolve that name; identity only, never permission to recommend or reuse screening answers. |
| `health_profile` | Optional `HealthProfile` or `null`. Send only after explicit confirmation for this conversation. |
| `health_profile.adult_confirmed` | `"yes"`, `"no"`, or `"unknown"` (default). Self-reported confirmation of the adult scope; not an authorization. |
| `health_profile.allergies` | Same enum; presence of a known medicine/component allergy. No free-text names. |
| `health_profile.chronic_conditions` | Same enum; presence of a chronic condition. No free-text diagnoses. |
| `health_profile.regular_medicines` | Same enum; presence of regular medicines. No medicine list. |

Unknown fields are rejected in both the request and `state`; there is no `history`, `conversation_id`, or client-supplied system/tool message field. The client keeps returned state, records each selected answer under the corresponding question ID, and sends the updated state with the next turn. An `"unknown"` answer never establishes eligibility.

The client sends triage `state` only while `next_question` is present. After an
outcome it clears that state and retains only the returned product IDs in
`recommended_drug_ids` for follow-up identity resolution. After the user names a
drug explicitly, the client separately retains the returned IDs in
`last_mentioned_drug_ids`; a later pronoun can use that context. An ambiguous
pronoun without such context requests an explicit drug name. A new symptom
starts with empty answers, even if an older client replays completed triage state.

Unknown profile fields and non-enum values are also rejected. Confirmed profile
facts apply only to compatible reviewed global gates for this request and are
never copied into returned `state.answers`. Unknown stored facts leave the
question unanswered; a risky/unknown explicit answer cannot be made safer by a
profile. Removing the profile from the next request reopens gates that were
supplied only ephemerally. Profile facts never fill red flags or pregnancy
questions. The response schema is unchanged.

**Request example:** `POST /api/v1/chat`

```json
{
  "message": "كام حباية؟",
  "state": null
}
```

**Response (`200 OK`, fixed dose-request refusal):**

```json
{
  "success": true,
  "data": {
    "intent": "REFUSE",
    "answer": "مقدرش أحدد جرعات. الجرعة بتتحدد حسب حالتك وسنك ووزنك، فاسأل الصيدلي أو الدكتور وراجع النشرة الداخلية للدوا.",
    "drug_ids": [],
    "refused": true,
    "refusal_reason": "DOSE",
    "next_question": null,
    "state": null,
    "sources": [],
    "disclaimer": {
      "message_ar": "المعلومات دي للإرشاد فقط. استشير الصيدلي أو الدكتور قبل تغيير أي دواء، وتأكد من السعر في الصيدلية.",
      "message_en": "This information is for guidance only. Consult your pharmacist or doctor before changing any medicine, and confirm the price at the pharmacy."
    }
  }
}
```

Refusals and emergency/crisis handoffs are successful chat outcomes (`200`), with `refused: true` and a reason; they are not transport errors. After structural request validation, the input guardrail runs before semantic state checks, so an urgent/refused turn can return its fixed response without inspecting symptom/question IDs or answer values.

**Response fields (`ChatResponse`):**

| Field | Type and meaning |
| --- | --- |
| `intent` | String describing the outcome, such as `DRUG_INFO`, `ALTERNATIVES`, `SEARCH`, `SYMPTOM_GUIDE`, `REFUSE`, `EMERGENCY`, or `CRISIS`. |
| `answer` | Answer/refusal text, or `null` while asking the next triage question. |
| `drug_ids` | Array of catalog integer IDs associated with the reply; empty when no catalog products are returned. |
| `refused` | Boolean; defaults to `false`. |
| `refusal_reason` | Reason string or `null`. |
| `next_question` | `null` or `{id: string, text_ar: string, options: [{value: string, label_ar: string}]}`. Triage answer option values are `yes`, `no`, and `unknown`. |
| `state` | Updated client-held `{symptom_id: string \| null, answers: object}` or `null`. |
| `sources` | Array of reviewed RAG source references `{name: string, reviewed_by: string, reviewed_at: string}`; empty when no card evidence is used. |
| `disclaimer` | Fixed `{message_ar: string, message_en: string}` object, included in every chat response. |

**Validation, availability, and gateway behavior:**

- Missing or malformed bodies, non-string/empty/overlong messages, extra fields, and structurally invalid state return the standard `422 VALIDATION_ERROR` envelope. Unknown symptom/question IDs and unsupported answer values return `422` on turns admitted by the input guardrail. A bodyless request is no longer a reserved `501` response.
- Missing required chat/catalog dependencies return `503 SERVICE_UNAVAILABLE`. An empty reviewed triage KB is a valid configuration: symptom guidance returns a fixed unavailable refusal. An absent/disabled optional RAG index does not disable catalog chat; unavailable card evidence produces a safe fallback.
- The default `16 KiB` body limit applies (`413 FILE_TOO_LARGE`). The expensive-endpoint rate limit is `10/min` per client IP by default; exceeding it returns `429 RATE_LIMITED` with `Retry-After`.

---

### 3.7 Common Gateway Error Envelopes

**Unknown route (`GET /api/v1/unknown` → `404 Not Found`):**
```json
{
  "success": false,
  "error": {
    "code": "NOT_FOUND",
    "message": "The requested resource was not found.",
    "details": []
  }
}
```

**Wrong HTTP method (`DELETE /api/v1/health` → `405 Method Not Allowed`):**
```json
{
  "success": false,
  "error": {
    "code": "METHOD_NOT_ALLOWED",
    "message": "This HTTP method is not allowed.",
    "details": []
  }
}
```

**Body over limit (`413 Payload Too Large`):**
```json
{
  "success": false,
  "error": {
    "code": "FILE_TOO_LARGE",
    "message": "Request body is too large.",
    "details": []
  }
}
```

**Rate limit exceeded (`429 Too Many Requests`, includes `Retry-After` header):**
```json
{
  "success": false,
  "error": {
    "code": "RATE_LIMITED",
    "message": "Too many requests. Please slow down.",
    "details": []
  }
}
```
