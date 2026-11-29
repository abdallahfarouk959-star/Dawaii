# داتا دوائي

> **نسخة تطوير (تحديث 2026-11-29).** المعلومات متراجعتش طبياً بواسطة صيدلي بعد، والأسعار استرشادية. ممنوع استخدامها لقرار علاجي.

> **أدلة مكملة على هذا البرانش:**
> - تقرير نسب الامتلاء المحدّث بالأرقام الدقيقة: [`DATA_COMPLETENESS_REPORT.md`](DATA_COMPLETENESS_REPORT.md)
> - دليل إدارة وتعديل البيانات وتشغيل القاعدة الموحدة (`dawai.db.gz`): [`../DATA_MANAGEMENT_GUIDE.md`](../DATA_MANAGEMENT_GUIDE.md)

## الملفات

| الملف | المحتوى | صفوف | أعمدة |
|---|---|---|---|
| `dawai_core.csv` | الملف الأساسي: الحقول السبعة الأساسية مليانة | 25,768 | 54 |
| `dawai_excluded.csv` | منتجات ناقصها حقل أساسي أو أكتر | 4,633 | 55 |
| `dawai.db.gz` | قاعدة البيانات الموحدة المضغوطة (تُفك في ثانيتين إلى `data/dawai.db` عبر `python scripts/dwaprices/unpack_data.py --force`) | 30,401 | — |
| `rag_documents.jsonl.gz` | وثائق الـ RAG المحدثة تلقائيًا من `data/dawai.db` | 30,401 | — |

مفيش منتج في `dawai_core.csv` و`dawai_excluded.csv` مع بعض، ومجموعهم **30,401**.

الحقول السبعة: `name_en`, `name_ar`, `active_ingredient_key`, `manufacturer`, `category`, `price_egp`, `dosage_form` (غير `OTHER`).

**مليان لا يعني صحيح.**

## القراءة

- CSV بترميز UTF-8 with BOM.
- اقروا كل الأعمدة كنص. القيمة الفاضية معناها غير معروف، مش صفر.
- القيم المنطقية مكتوبة `True` / `False`.

```python
import pandas as pd
df = pd.read_csv("dawai_core.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
```

## المصادر وطريقة البناء

| المصدر | الدور |
|---|---|
| `dwaprices` (مُدمج نهائيًا في الكتالوج) | الأساس |
| `egyptian_drugs.csv` (karem505/egyptian-drug-database، CC0 حسب الريبو) | مساعد: route، ومنتجات زيادة، ومقارنة |
| `eg_drugs.csv` (abduallahJamal/eg-drugs، CC BY 4.0 حسب الريبو، ويطلب ذكر المصدر) | داخل في خطوة وسيطة |
| RxNorm API (U.S. National Library of Medicine) | تأكيد مرادفات المواد. المكتبة لا تعتمد هذا المشروع |
| تحديثات أسعار 2026 (`egyptdwa.com` / `chefaa.com`) + `manual_overrides.csv` | تحديث الأسعار والباركود والإثراء |
| Cloudflare R2 (`pub-843223ddc562452ba36cfb7886363622.r2.dev`) | استضافة 26,232 صورة أدوية بصيغة WebP بأسماء الأدوية |

**يتكمل من التيم قبل الإطلاق العام:** توثيق قرار الترخيص والاستخدام التجاري/الأكاديمي ومراجعة الصيدلي.

```
merge_datasets_v2.py -> merge_datasets_v3.py -> build_clean_data_v2.py --rxnorm -> finalize_data.py -> export_core.py -> rebuild_dawai_all.py
```

## الأعمدة

المثال غالباً من `concor 5 mg`. راجع [`DATA_COMPLETENESS_REPORT.md`](DATA_COMPLETENESS_REPORT.md) لنسب الامتلاء اللحظية الدقيقة بعد آخر تحديث.

### التعريف والبحث

| العمود | الشرح | مثال |
|---|---|---|
| `product_id` | المعرف الثابت للمنتج (16 حرف). استخدموه مفتاح أساسي | `17304d8dce97a913` |
| `name_en` | الاسم التجاري الإنجليزي | `concor 5 mg 30 f.c. tabs` |
| `name_ar` | الاسم التجاري العربي | `كونكور 5مجم 30 قرص` |
| `search_name_en` | الاسم الإنجليزي بعد التوحيد للبحث | `concor 5 mg 30 f c tabs` |
| `search_name_ar` | الاسم العربي بعد التوحيد للبحث | `كونكور 5مجم 30 قرص` |
| `manufacturer` | الشركة المصنعة أو الموزعة | `Amoun` |
| `category` | الفئة العلاجية أو نوع الاستخدام (غير موحدة) | `Antihypertensive` |
| `product_type` | MEDICINE / SUPPLEMENT / COSMETIC / NUTRITION / UNKNOWN (تصنيف تقريبي) | `MEDICINE` |
| `barcode` | الباركود (37.1% إجمالي) | `6221025032348` |

### المادة والتركيبة

| العمود | الشرح | مثال |
|---|---|---|
| `active_ingredients_raw` | المواد الفعالة كما في المصدر، مفصولة بـ + | `Bisoprolol fumarate` |
| `active_ingredient_key` | المواد بعد التوحيد والترتيب، للمطابقة فقط مش للعرض (90.3% إجمالي / 98.2% من الأدوية) | `bisoprololfumarate` |
| `strength_display` | التركيز كما هو في الاسم (51.5% إجمالي / 71.4% من الأدوية) | `5 mg` |
| `strength_key` | التركيز بعد توحيد الوحدات (47.7% إجمالي / 68.0% من الأدوية) | `5mg` |
| `strength_denominator` | مقام التركيز للسوائل، مثل 5ml | `5ml` |
| `dosage_form` | الشكل: TABLET, CAPSULE, SYRUP ... (94.5% إجمالي) | `TABLET` |
| `form_variant` | CHEWABLE, EFFERVESCENT, ORODISPERSIBLE, SUBLINGUAL, LOZENGE | `ORODISPERSIBLE` |
| `release_type` | IMMEDIATE / EXTENDED / UNSPECIFIED | `IMMEDIATE` |
| `release_assumed` | True لو IMMEDIATE مفترضة لعدم وجود علامة | `True` |
| `release_risk` | True لو فيه نسخة ممتدة بنفس المادة والتركيز | `False` |
| `route` | طريقة الاستخدام: ORAL, TOPICAL, IM, IV, EYE ... (83.4% إجمالي) | `ORAL` |

### السعر والعبوة

| العمود | الشرح | مثال |
|---|---|---|
| `price_egp` | السعر الحالي في المصدر بالجنيه (99.6% إجمالي) | `72.0` |
| `price_missing` | True لو مفيش سعر | `False` |
| `price_updated_at` | تاريخ السعر في المصدر (6,255 منتج بسعر 2026) | `2026-07-07` |
| `price_stale` | True لو التاريخ قبل `2024-06-01` أو مش موجود (`46.9%` أسعار حديثة) | `False` |
| `old_price_egp` | السعر السابق | `51.0` |
| `pack_size` | عدد الوحدات في العبوة | `30` |
| `unit_price_egp` | سعر الوحدة | `2.4` |
| `units_major` | عدد الوحدات الكبرى في المصدر (مثل الشرائط) | `3` |
| `units_minor` | عدد الوحدات الصغرى في المصدر | `30` |
| `volume` | حجم أو وزن العبوة | `120 ml` |
| `compare_price_egp` | السعر المستخدم في المقارنة | `2.4` |
| `compare_basis` | PER_UNIT / PER_ML / PER_G | `PER_UNIT` |
| `price_outlier` | True لو السعر شاذ عن مجموعته | `False` |
| `savings_allowed` | True لو مسموح نحسب توفير (8,515 منتج = 28.0%) | `True` |

### المثائل

| العمود | الشرح | مثال |
|---|---|---|
| `equivalence_key` | المنتجات اللي ليها نفس المفتاح مثائل. فاضي = منعرضش مثائل (`9,180` منتج = 30.2% إجمالي / 48.8% من الأدوية) | `bisoprololfumarate\|5mg\|\|TABLET\|\|IMMEDIATE\|ORAL` |
| `equivalence_status` | OK أو سبب الاستبعاد من المثائل | `OK` |

### العرض

| العمود | الشرح | مثال |
|---|---|---|
| `usage_ar` | الاستخدام بالعربي بعد الإثراء (`63.3%` إجمالي / `77.0%` من الأدوية، غير مراجع طبيًا) | `لعلاج ضغط الدم المرتفع` |
| `pharmacology_en` | شرح دوائي بالإنجليزي بعد الإثراء (`70.4%` إجمالي / `81.4%` من الأدوية، غير مراجع طبيًا) | `Bisoprolol is a beta1-selective...` |
| `image_url` | رابط صورة المنتج على Cloudflare R2 بصيغة WebP (`26,232` صورة = `86.3%` إجمالي / `88.2%` من الأدوية) | `https://pub-843223ddc562452ba36cfb7886363622.r2.dev/drugs/concor-5-mg-30-f-c-tabs.webp` |
| `source_url` | رابط صفحة المنتج في المصدر | `https://dwaprices.com/med.php?id=2975` |

### أعمدة داخلية (مش للأبلكيشن)

| العمود | الشرح | مثال |
|---|---|---|
| `route_raw` | مجموعة الطريقة من الملف المساعد | `ORAL.SOLID` |
| `site_dosage_form` | الشكل كما في المصدر | `tablet` |
| `site_concentration` | التركيز كما في المصدر (فيه أغلاط) | `5 mg` |
| `active_ingredients_alt` | مادة الملف المساعد لو مختلفة | `MULTIVITAMIN` |
| `price_alt_egp` | سعر الملف المساعد لو مختلف | `10.0` |
| `price_conflict` | السعرين مختلفين | `False` |
| `active_conflict` | المادتين مختلفتين | `False` |
| `unavailable_marker` | الاسم عليه (N/A) أو cancel أو discontinued أو illegal | `False` |
| `possible_duplicate` | احتمال تكرار بكتابة مختلفة | `False` |
| `needs_review` | فيه تعارض أو علامة محتاجة مراجعة | `False` |
| `data_sources` | الملفات اللي جه منها الصف | `dwaprices;egyptian_drugs` |
| `eg_source_id` | رقم المنتج في dwaprices | `2975` |
| `eg_source_slug` | slug من eg_drugs | `concor-5-mg-30-f.c.-tabs` |
| `extra_source_key` | مفتاح المنتج في egyptian_drugs | `CONCOR 5 MG 30 F.C. TABS.#0` |

`dawai_excluded.csv` فيه عمود زيادة `missing_fields`: أسماء الحقول الناقصة مفصولة بـ `;`.

## أمثلة

مفتاح المثائل:

```
bisoprololfumarate|5mg||TABLET||IMMEDIATE|ORAL
```

الترتيب: المواد | التركيز | المقام | الشكل | النوع | الإفراز | الطريقة

### منتجات من غير مثائل (أمثلة على قيم `equivalence_status`)

| `equivalence_status` | معناها |
|---|---|
| `OK` | ينفع للمثائل |
| `NOT_MEDICINE` | مش مصنف دوا |
| `NO_STRENGTH` | التركيز غير واضح |
| `UNAVAILABLE_MARKER` | عليه علامة غير متاح |
| `POSSIBLE_DUPLICATE` | احتمال تكرار |
| `NO_ROUTE` | الطريقة غير معروفة |
| `NO_FORM` | الشكل غير معروف |
| `COMBO_STRENGTH_UNMAPPED` | تركيبة مش معروف تركيز كل مادة فيها |
| `NO_INGREDIENT` | مفيش مادة |
| `ACTIVE_CONFLICT` | تعارض مادة |
| `RELEASE_RISK` | احتمال خلط عادي وممتد |
| `NO_RELEASE` | نوع الإفراز غير محدد |
| `STRENGTH_CONFLICT` | تعارض تركيز |
| `NAME_SUGGESTS_COMBO` | الاسم يوحي بتركيبة |

## قواعد الاستخدام في الأبلكيشن

1. المفتاح `product_id` (والباك اند بيشتق منه `id` رقمي آمن لـ JavaScript: أول 13 خانة hex كرقم `52-bit`).
2. البحث في `search_name_en` و`search_name_ar` بعد توحيد نص المستخدم.
3. المثائل: نفس `equivalence_key` غير الفاضي، مع استبعاد المنتج نفسه، وعدم خلط `IMMEDIATE` مع `EXTENDED` أبدًا.
4. التوفير: `savings_allowed = True` للاتنين ونفس `compare_basis`. الفرق من `compare_price_egp`، وهو فرق **سعر الوحدة** مش سعر العبوة.
   - **مهم:** متعرضوش توفير لو أي منتج من الاتنين `price_stale = True`، أو على الأقل اعرضوا تنبيه واضح.
5. السعر يتعرض ومعاه `price_updated_at` وتنبيه إنه استرشادي.
6. المثائل تشابه في الداتا، مش تكافؤ حيوي مثبت.

## القيود المعروفة

- جزء من الأسعار ما زال قديمًا أو من غير تاريخ (`price_stale` — حاليًا `46.9%` حديثة بعد عتبة `2024-06-01`).
- تم إضافة **189 قاعدة أمان** (`40 NTI` + `77 DO_NOT_CRUSH` + `37 CONTROLLED` + تحذيرات الحمل والرضاعة) و**60 تداخل دوائي** في `data/raw/`، لكنها ما زالت بانتظار المراجعة النهائية من صيدلي قبل أي إطلاق عام.
- فيه أغلاط محتملة من المصدر في المادة أو السعر أو العبوة (يمكن تصحيح أي صف عبر `data/processed/manual_overrides.csv`).
- `IMMEDIATE` مفترضة للأقراص والكبسولات اللي من غير علامة.
- دمج `metformin hydrochloride` مع `metformin` محتاج موافقة التيم.
- `dawai_excluded.csv` فيه أدوية حقيقية تُعرض في البحث والتفاصيل (`in_core=False`) لكن لا تُقترح كمثائل أو بدائل.
- مفيش `usage_en`، ومفيش مراجعة صيدلي نهائية حتى الآن.
