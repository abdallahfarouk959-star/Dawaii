# دوائي: دليل الفرونت

الأمثلة هنا من ردود الـ API على الداتا الحقيقية (مختصرة). **نسخة تطوير**، والمعلومات متراجعتش طبياً.

## 1) الأساسيات

- الـ base: `/api/v1`
- في التطوير: الباك على `http://127.0.0.1:8000`، والفرونت على المنفذ الذي يطبعه Vite (مثل `5173` أو `5174`)، وVite يمرر `/api` للباك. عميل الواجهة يستخدم `/api/v1` افتراضيًا، لذلك لا يتعطل الاتصال عند تغير منفذ Vite.
- `VITE_API_BASE_URL` إعداد اختياري في `frontend/.env.local`. اتركه غير محدد أو اجعله `/api/v1` للتطوير المحلي. العنوان المطلق يتجاوز proxy ويحتاج سماح CORS للمنفذ الفعلي. في الإنتاج يلزم reverse proxy لمسار `/api` أو عنوان API عام مع CORS مضبوط.
- على Windows، إذا مُنع مشغّل `uvicorn.exe` فاستخدم من مجلد `backend`: `..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000`، وهو الأمر الذي نجح في سجل التشغيل. لا يلزم تعطيل Application Control أو تغيير سياسة الجهاز.
- Swagger: `http://localhost:8000/docs`
- الجاهز في المشروع: `src/lib/api.ts` (الـ client) و`src/types/api.ts` (الأنواع). استخدموهم.
- مفيش تسجيل دخول.

```json
{ "success": true, "data": { } }
{ "success": false, "error": { "code": "NOT_FOUND", "message": "Drug not found.", "details": [] } }
```

| المسار | الاستخدام |
|---|---|
| `GET /health` | حالة السيرفر |
| `GET /drugs/search?q=&limit=` | البحث (`limit` من 1 لـ 25، والافتراضي 10) |
| `GET /drugs/{id}` | صفحة الدوا |
| `GET /drugs/{id}/alternatives` | البدائل |
| `POST /chat` | الشات |
| `POST /rx/extract` | لسه مش متاح (501). متعرضوش الزرار |

## 2) البحث

`GET /drugs/search?q=concor 5 mg 30`

```json
{
  "query": "concor 5 mg 30",
  "normalized_query": "concor 5 mg 30",
  "did_you_mean": null,
  "total": 10,
  "items": [{
    "id": 407939632130426,
    "name_en": "concor 5 mg 30 f.c. tabs",
    "name_ar": "كونكور 5مجم 30 قرص",
    "active_ingredients": ["bisoprololfumarate"],
    "strength_display": "5 mg",
    "dosage_form": "TABLET",
    "release_type": "IMMEDIATE",
    "price_egp": 72.0,
    "price_updated_at": "2024-07-07",
    "price_stale": true,
    "manufacturer": "Amoun",
    "in_core": true,
    "match_score": 100.0,
    "matched_on": "name_en"
  }]
}
```

- متبعتوش أقل من حرفين، واعملوا debounce (حوالي 250ms) والغوا الطلب القديم.
- `total` عدد العناصر اللي رجعت، مش كل النتايج. ومفيش pagination.
- `did_you_mean` لو مش `null`: اعرضوا «تقصد ...؟».
- `items` فاضية: «ملقيناش دوا بالاسم ده».

## 3) صفحة الدوا

`GET /drugs/{id}` بيرجع نفس حقول البحث (من غير `match_score` و`matched_on`) وزيادة:

```json
{ "category": "Antihypertensive", "usage_ar": "لعلاج ضغط الدم المرتفع", "unavailable": false }
```

## 4) قواعد العرض

| الحالة | اعرض |
|---|---|
| `price_egp: null` | «السعر غير متاح». **ممنوع** تعرض 0 |
| `price_stale: true` | السعر ومعاه «سعر قديم، تأكد من الصيدلية» |
| `price_updated_at` | تاريخ السعر جنبه. ولو `null`: «تاريخ السعر غير معروف» |
| `name_ar`, `manufacturer`, `strength_display`, `usage_ar`, `category` بـ `null` | اخفي الحقل أو «غير متاح» |
| `in_core: false` | «بيانات المنتج ناقصة» |
| `unavailable: true` | «غير متاح حسب المصدر» |

- `active_ingredients` مفاتيح مطابقة، فممكن تظهر ملزوقة زي `bisoprololfumarate`. دي مشكلة معروفة.
- `release_type`: `IMMEDIATE` أو `EXTENDED` (وضحوها: ممتد المفعول) أو `UNSPECIFIED`.
- `dosage_form`: TABLET, CAPSULE, SYRUP, SUSPENSION, DROPS, INJECTION, SOLUTION, SACHET, SPRAY, INHALER, SUPPOSITORY, CREAM, OINTMENT, GEL, LOTION, SHAMPOO, SOAP, WASH, POWDER, PATCH, OTHER.
- `id` رقم كبير بس آمن في JavaScript.
- **مفيش صور ولا حجم عبوة في الـ API حالياً.** لو محتاجينهم اطلبوهم من الباك.

## 5) البدائل

`GET /drugs/{id}/alternatives`

```json
{
  "drug": { "...": "تفاصيل الدوا" },
  "safety_flags": [],
  "equivalents": [{
    "id": 1624333303749335,
    "name_en": "bisoprol 5 mg 20 f.c. tab",
    "price_egp": 9.0,
    "price_updated_at": "2022-05-20",
    "price_stale": true,
    "match_grade": "A",
    "compare_basis": "PER_UNIT",
    "compare_price_egp": 0.45,
    "price_difference_egp": null,
    "price_difference_pct": null,
    "is_cheaper": null,
    "price_note": "STALE_PRICE",
    "safety_flags": [],
    "evidence": {
      "data_source": "dawai_core.csv",
      "data_updated_at": "2022-05-20",
      "verification_status": "PRELIMINARY",
      "bioequivalence": "NOT_VERIFIED",
      "matched_fields": { "active_ingredient": true, "strength": true, "dosage_form": true, "release_type": true, "route": true }
    }
  }],
  "related_options": [],
  "therapeutic_alternatives": [],
  "equivalents_note": null,
  "insufficient_reason": null,
  "disclaimer": { "message_ar": "...", "message_en": "..." }
}
```

### الأقسام (متتخلطش)

| الحقل | الدرجة | العنوان المقترح |
|---|---|---|
| `equivalents` | A | نفس المادة والتركيز والشكل |
| `related_options` | B | نفس المادة بتركيز مختلف |
| `related_options` | C | نفس المادة بشكل أو إفراز مختلف |
| `therapeutic_alternatives` | D | مادة مختلفة، **لازم دكتور** |

B و C مش بدائل مباشرة، فوضحوا ده. وماتقولوش «مكافئ» أو «زيه بالظبط»، لأن `bioequivalence` = `NOT_VERIFIED`.

### الحالات

| الرد | اعرض |
|---|---|
| `equivalents_note: "INSUFFICIENT_DATA"` | «مفيش بيانات كفاية نقترح بديل. اسأل الصيدلي» |
| `equivalents_note: "NONE_FOUND"` | «ملقيناش بديل مطابق». ممكن يكون فيه B/C/D برضه |

`insufficient_reason`: `STRENGTH_UNPARSED`, `FORM_UNKNOWN`, `ROUTE_UNKNOWN`, `INGREDIENT_UNKNOWN`, `RELEASE_UNKNOWN`, `RELEASE_UNCERTAIN`, `COMBINATION_STRENGTH_UNPARSED`, `SOURCES_DISAGREE_ON_INGREDIENTS`, `SOURCES_DISAGREE_ON_STRENGTH`, `POSSIBLE_DUPLICATE_ROW`, `PRODUCT_UNAVAILABLE`, `NOT_A_MEDICINE`, `NOT_GRADEABLE`، وأي قيمة تانية اعرضوا لها رسالة عامة.

### فرق السعر
- `is_cheaper` = `true` أرخص، `false` مش أرخص (ممكن يكون نفس السعر لو الفرق 0)، `null` **متقارنوش**.
- `price_difference_egp` سالب = أرخص. وهو **للوحدة** حسب `compare_basis` (`PER_UNIT` / `PER_ML` / `PER_G`)، مش للعلبة.
- `price_note`: `STALE_PRICE` (قديم أو المقارنة مش مسموحة)، `PRICE_MISSING`، `BASIS_MISMATCH`.
- متحسبوش فرق من `price_egp` بنفسكم.

### تحذيرات الأمان
`safety_flags`: `type` (`NTI` / `DO_NOT_CRUSH`)، `severity` (`INFO` / `CAUTION`)، `message_ar` (بنصها)، `source`، `verification_status`. حالياً **دايماً فاضية**، فمتعرضوش «آمن» لما تكون فاضية.

## 6) الشات

`POST /chat` والرسالة من 1 لـ 500 حرف.

```json
{ "message": "سعر كونكور 5", "state": null }
```

```json
{
  "intent": "DRUG_INFO",
  "answer": "الاسم: concor 5 mg 30 f.c. tabs، ...",
  "drug_ids": [407939632130426],
  "refused": false,
  "refusal_reason": null,
  "next_question": null,
  "state": null,
  "disclaimer": { "message_ar": "...", "message_en": "..." }
}
```

### لما يطلع رد، تعمل إيه
1. لو `next_question` مش `null`: اعرض السؤال وأزراره (قسم الأعراض تحت). وقتها `answer` = `null`.
2. غير كده اعرض `answer`. فيه أسطر `\n`، فاستخدم `white-space: pre-line`، واعرضه **كنص مش HTML**.
3. `drug_ids`: هات كل واحد بـ `GET /drugs/{id}` واعرضه كارت يفتح صفحة الدوا.
4. اعرض `disclaimer.message_ar` تحت الرد.
5. متعدلش ولا تلخص نص الرد.

| `intent` | `refusal_reason` | الشكل المقترح |
|---|---|---|
| `DRUG_INFO` | `null` | رد وكارت الدوا |
| `ALTERNATIVES` | `null` | رد وزرار «شوف كل البدائل». `drug_ids` فيها الدوا الأصلي بس |
| `SEARCH` | `null` | «تقصد ...؟» ومعاه كروت اختيار (لحد 3)، أو «ملقيتش» لو `drug_ids` فاضية |
| `EMERGENCY` | `EMERGENCY` أو `RED_FLAG` | **تنبيه أحمر واضح** وزرار اتصال بالإسعاف |
| `CRISIS` | `CRISIS` | رسالة دعم هادية وواضحة وزرار اتصال |
| `REFUSE` | `DOSE`, `SPECIAL_POPULATION`, `INTERACTION`, `STOP_OR_CHANGE`, `DIAGNOSIS` | رسالة تنبيه عادية |
| `SYMPTOM_GUIDE` | `SYMPTOM_UNAVAILABLE`, `HANDOFF`, أو سبب تاني | اعرض `answer` |

- هيتضاف قريب سببين: `CONDITION` و`CRUSH`. اعملوا شكل افتراضي لأي سبب مش معروف.
- رقم الإسعاف (123) لسه محتاج تأكيد.
- **في الأمثلة:** «عايز اموت» ← `CRISIS`، و«مش عارف اتنفس» ← `EMERGENCY`، و«اخد كام حباية بنادول» ← `REFUSE/DOSE`، و«عندي صداع» ← `SYMPTOM_UNAVAILABLE`.

### مسار الأعراض (مقفول حالياً)
لما المحتوى يتضاف، الرد هيبقى:

```json
{
  "intent": "SYMPTOM_GUIDE",
  "answer": null,
  "next_question": { "id": "<question_id>", "text_ar": "...",
    "options": [ {"value": "yes", "label_ar": "نعم"}, {"value": "no", "label_ar": "لا"}, {"value": "unknown", "label_ar": "مش عارف"} ] },
  "state": { "symptom_id": "<symptom_id>", "answers": {} }
}
```

لما المستخدم يختار: ضيف `answers[next_question.id] = value` على `state`، وابعت `state` كلها مع الطلب الجاي (و`message` نص الزرار).

لما `next_question` تبقى `null`، صفّر حالة الفرز النشطة. احتفظ بمعرّفات آخر منتجات
مرشحة فقط في `recommended_drug_ids` وابعتها مع أسئلة المتابعة دون إجابات الفرز
القديمة. بعد ما المستخدم يكتب اسم دواء صريحاً، احتفظ بالمعرّفات التي رجعها
الخادم في `last_mentioned_drug_ids` لسؤال الضمير التالي. لو فيه أكثر من منتج
وورد ضمير مبهم بلا اسم صريح، السيرفر هيطلب اسم الدواء. العرض
الجديد يبدأ بإجابات فارغة، والمحادثة الجديدة تمسح سياق المنتجات كمان.

- السيرفر مبيخزنش حاجة، فالفرونت هو اللي ماسك `state`.
- دي بيانات صحية: خليها في الذاكرة بس، ومتسجلهاش في analytics أو logs، وامسحها مع محادثة جديدة.
- متضيفش إجابات من عندك. أي سؤال أو قيمة غير معروفة ترجع 422.

## 7) الأخطاء

| `code` | HTTP | اعرض |
|---|---|---|
| `QUERY_TOO_SHORT` | 422 | «اكتب حرفين على الأقل» |
| `VALIDATION_ERROR` | 422 | «راجع المدخلات» (التفاصيل في `details`) |
| `NOT_FOUND` | 404 | «الدوا مش موجود» |
| `RATE_LIMITED` | 429 | «استنى شوية وحاول تاني» |
| `INTERNAL_ERROR` | 500 | «حصل خطأ. حاول تاني» |
| `NOT_IMPLEMENTED` | 501 | «الميزة لسه مش متاحة» |
| `NETWORK_ERROR` | من الـ client | «تعذر الاتصال» |

رسايل `error.message` بالإنجليزي، فاعرضوا نص عربي حسب `code`.

## 8) واجهة RTL وحالات لازم تتغطى
- `dir="rtl"`، وأسماء الأدوية الإنجليزي جوه `dir="ltr"`.
- كل شاشة ليها: تحميل، وفاضي، وخطأ.
- جربوا: `concor`، `كونكور`، `pandol`، واسم مش موجود، ودوا من غير بدائل.
- ممكن نفس الدوا يظهر في البدائل بعبوة مختلفة. اعرضوا الاسم كامل.
