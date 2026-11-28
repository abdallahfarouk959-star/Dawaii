# داتا دوائي

> **نسخة تطوير.** المعلومات متراجعتش طبياً، والأسعار استرشادية. ممنوع استخدامها لقرار علاجي.

## الملفات

| الملف | المحتوى | صفوف | أعمدة |
|---|---|---|---|
| `dawai_core.csv` | الملف الأساسي: الحقول السبعة الأساسية مليانة | 25,285 | 54 |
| `dawai_excluded.csv` | منتجات ناقصها حقل أساسي أو أكتر | 5,116 | 55 |

مفيش منتج في الملفين مع بعض، ومجموعهم 30,401.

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
| `dwaprices.csv` | الأساس |
| `egyptian_drugs.csv` (karem505/egyptian-drug-database، CC0 حسب الريبو) | مساعد: route، ومنتجات زيادة، ومقارنة |
| `eg_drugs.csv` (abduallahJamal/eg-drugs، CC BY 4.0 حسب الريبو، ويطلب ذكر المصدر) | داخل في خطوة وسيطة |
| RxNorm API (U.S. National Library of Medicine) | تأكيد مرادفات المواد. المكتبة لا تعتمد هذا المشروع |

**يتكمل من التيم:** من جمع `dwaprices.csv`، وتاريخه، وإذن استخدامه وصوره.

```
merge_datasets_v2.py -> merge_datasets_v3.py -> build_clean_data_v2.py --rxnorm -> finalize_data.py -> export_core.py
```

## الأعمدة

النسبة = القيم المليانة. المثال غالباً من `concor 5 mg`.

### التعريف والبحث

| العمود | الشرح | core | excluded | مثال |
|---|---|---|---|---|
| `product_id` | المعرف الثابت للمنتج (16 حرف). استخدموه مفتاح أساسي | 100.0% | 100.0% | `17304d8dce97a913` |
| `name_en` | الاسم التجاري الإنجليزي | 100.0% | 100.0% | `concor 5 mg 30 f.c. tabs` |
| `name_ar` | الاسم التجاري العربي | 100.0% | 100.0% | `كونكور 5مجم 30 قرص` |
| `search_name_en` | الاسم الإنجليزي بعد التوحيد للبحث | 100.0% | 100.0% | `concor 5 mg 30 f c tabs` |
| `search_name_ar` | الاسم العربي بعد التوحيد للبحث | 100.0% | 100.0% | `كونكور 5مجم 30 قرص` |
| `manufacturer` | الشركة المصنعة أو الموزعة | 100.0% | 89.3% | `Amoun` |
| `category` | الفئة العلاجية أو نوع الاستخدام (غير موحدة) | 100.0% | 75.2% | `Antihypertensive` |
| `product_type` | MEDICINE / SUPPLEMENT / COSMETIC / NUTRITION / UNKNOWN (تصنيف تقريبي) | 100.0% | 100.0% | `MEDICINE` |
| `barcode` | الباركود | 38.8% | 22.7% | `6221025032348` |

### المادة والتركيبة

| العمود | الشرح | core | excluded | مثال |
|---|---|---|---|---|
| `active_ingredients_raw` | المواد الفعالة كما في المصدر، مفصولة بـ + | 100.0% | 42.2% | `Bisoprolol fumarate` |
| `active_ingredient_key` | المواد بعد التوحيد والترتيب، للمطابقة فقط مش للعرض | 100.0% | 42.2% | `bisoprololfumarate` |
| `strength_display` | التركيز كما هو في الاسم | 57.4% | 18.8% | `5 mg` |
| `strength_key` | التركيز بعد توحيد الوحدات | 50.0% | 15.4% | `5mg` |
| `strength_denominator` | مقام التركيز للسوائل، مثل 5ml | 9.2% | 1.4% | `5ml` |
| `dosage_form` | الشكل: TABLET, CAPSULE, SYRUP ... | 100.0% | 62.3% | `TABLET` |
| `form_variant` | CHEWABLE, EFFERVESCENT, ORODISPERSIBLE, SUBLINGUAL, LOZENGE | 2.4% | 0.5% | `ORODISPERSIBLE` |
| `release_type` | IMMEDIATE / EXTENDED / UNSPECIFIED | 100.0% | 100.0% | `IMMEDIATE` |
| `release_assumed` | True لو IMMEDIATE مفترضة لعدم وجود علامة | 100.0% | 100.0% | `True` |
| `release_risk` | True لو فيه نسخة ممتدة بنفس المادة والتركيز | 100.0% | 100.0% | `False` |
| `route` | طريقة الاستخدام: ORAL, TOPICAL, IM, IV, EYE ... | 88.6% | 55.4% | `ORAL` |

### السعر والعبوة

| العمود | الشرح | core | excluded | مثال |
|---|---|---|---|---|
| `price_egp` | السعر الحالي في المصدر بالجنيه | 100.0% | 97.5% | `72.0` |
| `price_missing` | True لو مفيش سعر | 100.0% | 100.0% | `False` |
| `price_updated_at` | تاريخ السعر في المصدر | 83.6% | 84.2% | `2024-07-07` |
| `price_stale` | True لو التاريخ قبل 2025-01-01 أو مش موجود | 100.0% | 100.0% | `True` |
| `old_price_egp` | السعر السابق | 40.6% | 29.3% | `51.0` |
| `pack_size` | عدد الوحدات في العبوة | 55.5% | 16.1% | `30` |
| `unit_price_egp` | سعر الوحدة | 55.5% | 14.1% | `2.4` |
| `units_major` | عدد الوحدات الكبرى في المصدر (مثل الشرائط) | 91.3% | 92.5% | `3` |
| `units_minor` | عدد الوحدات الصغرى في المصدر | 91.3% | 92.5% | `30` |
| `volume` | حجم أو وزن العبوة | 34.4% | 65.6% | `120 ml` |
| `compare_price_egp` | السعر المستخدم في المقارنة | 92.0% | 78.1% | `2.4` |
| `compare_basis` | PER_UNIT / PER_ML / PER_G | 92.0% | 78.1% | `PER_UNIT` |
| `price_outlier` | True لو السعر شاذ عن مجموعته | 100.0% | 100.0% | `False` |
| `savings_allowed` | True لو مسموح نحسب توفير | 100.0% | 100.0% | `True` |

### المثائل

| العمود | الشرح | core | excluded | مثال |
|---|---|---|---|---|
| `equivalence_key` | المنتجات اللي ليها نفس المفتاح مثائل. فاضي = منعرضش مثائل | 32.2% | 0.8% | `bisoprololfumarate\|5mg\|\|TABLET\|\|IMMEDIATE\|ORA…` |
| `equivalence_status` | OK أو سبب الاستبعاد من المثائل | 100.0% | 100.0% | `OK` |

### العرض

| العمود | الشرح | core | excluded | مثال |
|---|---|---|---|---|
| `usage_ar` | الاستخدام بالعربي (غير مراجع) | 30.4% | 14.1% | `لعلاج ضغط الدم المرتفع` |
| `pharmacology_en` | شرح دوائي بالإنجليزي (غير مراجع) | 46.0% | 40.9% | `Chlorpheniramine is a first-generation H1 ant…` |
| `image_url` | رابط صورة المنتج | 74.8% | 80.3% | `https://dwaprices.com/upload/1779118988.png` |
| `source_url` | رابط صفحة المنتج في المصدر | 91.3% | 92.5% | `https://dwaprices.com/med.php?id=2975` |

### أعمدة داخلية (مش للأبلكيشن)

| العمود | الشرح | core | excluded | مثال |
|---|---|---|---|---|
| `route_raw` | مجموعة الطريقة من الملف المساعد | 79.3% | 47.2% | `ORAL.SOLID` |
| `site_dosage_form` | الشكل كما في dwaprices | 89.9% | 60.2% | `tablet` |
| `site_concentration` | التركيز كما في dwaprices (فيه أغلاط) | 52.5% | 9.4% | `5 mg` |
| `active_ingredients_alt` | مادة الملف المساعد لو مختلفة | 2.9% | 0.7% | `MULTIVITAMIN` |
| `price_alt_egp` | سعر الملف المساعد لو مختلف | 6.2% | 6.9% | `10.0` |
| `price_conflict` | السعرين مختلفين | 100.0% | 100.0% | `False` |
| `active_conflict` | المادتين مختلفتين | 100.0% | 100.0% | `False` |
| `unavailable_marker` | الاسم عليه (N/A) أو cancel أو discontinued أو illegal | 100.0% | 100.0% | `False` |
| `possible_duplicate` | احتمال تكرار بكتابة مختلفة | 100.0% | 100.0% | `False` |
| `needs_review` | فيه تعارض أو علامة محتاجة مراجعة | 100.0% | 100.0% | `False` |
| `data_sources` | الملفات اللي جه منها الصف | 100.0% | 100.0% | `dwaprices;egyptian_drugs` |
| `eg_source_id` | رقم المنتج في dwaprices | 91.3% | 92.5% | `2975` |
| `eg_source_slug` | slug من eg_drugs | 90.6% | 90.8% | `concor-5-mg-30-f.c.-tabs` |
| `extra_source_key` | مفتاح المنتج في egyptian_drugs | 84.9% | 70.4% | `CONCOR 5 MG 30 F.C. TABS.#0` |

`dawai_excluded.csv` فيه عمود زيادة `missing_fields`: أسماء الحقول الناقصة مفصولة بـ `;`.

## أمثلة

مفتاح المثائل:

```
bisoprololfumarate|5mg||TABLET||IMMEDIATE|ORAL
```

الترتيب: المواد | التركيز | المقام | الشكل | النوع | الإفراز | الطريقة

### مثائل concor 5 (أرخص 6 بسعر الوحدة)

| name_en | price_egp | pack_size | compare_price_egp | price_updated_at | savings_allowed |
|---|---|---|---|---|---|
| bisoprol 5 mg 20 f.c. tab | 9.0 | 20 | 0.45 | 2022-05-20 | True |
| caprol 5mg 30tab | 18.0 | 30 | 0.6 | 2022-12-03 | True |
| bisobeta 5mg 20 f.c. tab | 14.0 | 20 | 0.7 | 2025-07-13 | True |
| mephacor 5mg 20 f.c.tab | 14.0 | 20 | 0.7 | 2022-07-14 | True |
| soprol 5mg 20 f.c.tab | 14.0 | 20 | 0.7 | 2022-07-20 | True |
| bistol 5mg 20 f.c.tab | 34.0 | 20 | 1.7 | 2025-07-08 | True |

### منتجات من غير مثائل

| name_en | equivalence_status |
|---|---|
| 1 2 3 (one two three) syrup 120 ml | NO_STRENGTH |
| limitless lactoferrin 100 mg 30 sachets | NOT_MEDICINE |
| abevac 1mg/ml vial | NO_ROUTE |
| abilify 10 mg 10 discmelt orally dis.tabs | UNAVAILABLE_MARKER |
| acicone-s 720/25mg 20 chew. tab | COMBO_STRENGTH_UNMAPPED |
| acne-stop facial wash 250 ml | NO_FORM |
| top agar 10 sachets | ACTIVE_CONFLICT |
| adwisomn 25 mg 20 cap. | STRENGTH_CONFLICT |
| alexodiab 1000mg 30 tabs | RELEASE_RISK |
| amoflam 100mg 10 enteric coated tab | NO_RELEASE |
| orchatears plus 50mg/ml eye drops 15 ml | NAME_SUGGESTS_COMBO |
| ABRAXANE 100MG VIAL SS | POSSIBLE_DUPLICATE |

### من ملف المستبعد

| name_en | product_type | missing_fields |
|---|---|---|
| plovimas mouth spray 60 ml | MEDICINE | manufacturer |
| no cal 300 packets | MEDICINE | manufacturer;dosage_form |
| giraginine syrup 150 ml | SUPPLEMENT | active_ingredient_key |
| acne biotic paint 15 ml | MEDICINE | dosage_form |
| irunovar 40mg vial 2 ml | UNKNOWN | active_ingredient_key;manufacturer;category |
| boston xiamanap 30 tabs | UNKNOWN | active_ingredient_key;category |
| adenoplex forte 3 amp | UNKNOWN | category |

## توزيع `equivalence_status`

الأرقام من تشغيلة من غير RxNorm، فممكن تفرق سنة عن ملفكم. لو فيه أكتر من سبب بيتسجل واحد بس.

| الحالة | معناها | core | excluded |
|---|---|---|---|
| `OK` | ينفع للمثائل | 8,149 | 39 |
| `NOT_MEDICINE` | مش مصنف دوا | 7,014 | 4,017 |
| `NO_STRENGTH` | التركيز غير واضح | 4,674 | 54 |
| `UNAVAILABLE_MARKER` | عليه علامة غير متاح | 1,237 | 61 |
| `POSSIBLE_DUPLICATE` | احتمال تكرار | 926 | 87 |
| `NO_ROUTE` | الطريقة غير معروفة | 911 | 9 |
| `NO_FORM` | الشكل غير معروف | 645 | 356 |
| `COMBO_STRENGTH_UNMAPPED` | تركيبة مش معروف تركيز كل مادة فيها | 878 | 3 |
| `NO_INGREDIENT` | مفيش مادة | 0 | 480 |
| `ACTIVE_CONFLICT` | تعارض مادة | 373 | 9 |
| `RELEASE_RISK` | احتمال خلط عادي وممتد | 328 | 0 |
| `NO_RELEASE` | نوع الإفراز غير محدد | 115 | 0 |
| `STRENGTH_CONFLICT` | تعارض تركيز | 31 | 0 |
| `NAME_SUGGESTS_COMBO` | الاسم يوحي بتركيبة | 4 | 1 |

## توزيع نوع المنتج

| النوع | core | excluded |
|---|---|---|
| `MEDICINE` | 18,271 | 1,099 |
| `SUPPLEMENT` | 4,659 | 547 |
| `COSMETIC` | 2,339 | 1,995 |
| `NUTRITION` | 16 | 216 |
| `UNKNOWN` | 0 | 1,259 |

## قواعد الاستخدام في الأبلكيشن

1. المفتاح `product_id`.
2. البحث في `search_name_en` و`search_name_ar`، مع تطبيق دالة `search_name` (في `finalize_data.py`) على كلام المستخدم.
3. المثائل: نفس `equivalence_key` غير الفاضي، مع استبعاد المنتج نفسه.
4. التوفير: `savings_allowed = True` للاتنين ونفس `compare_basis`. الفرق من `compare_price_egp`، وهو فرق **سعر الوحدة** مش سعر العبوة.
   - **مهم:** `savings_allowed` مبيبصش على `price_stale`. متعرضوش توفير لو أي منتج من الاتنين `price_stale = True`، أو على الأقل اعرضوا تنبيه واضح. أرخص أمثلة concor فوق أغلب أسعارها من 2022.
5. السعر يتعرض ومعاه `price_updated_at` وتنبيه إنه استرشادي.
6. المثائل تشابه في الداتا، مش تكافؤ حيوي مثبت.

## القيود المعروفة

- جزء كبير من الأسعار قديم أو من غير تاريخ (`price_stale`).
- ملفات NTI و Do-Not-Crush لسه فاضية، فمفيش أي تحذيرات أمان.
- فيه أغلاط محتملة من المصدر في المادة أو السعر أو العبوة.
- `IMMEDIATE` مفترضة للأقراص والكبسولات اللي من غير علامة.
- دمج `metformin hydrochloride` مع `metformin` محتاج موافقة التيم.
- `dawai_excluded.csv` فيه أدوية حقيقية. لو البحث بيقرا من core بس، مش هتظهر. وكمان 39 منتج منها ليهم `equivalence_key` (من تشغيلة من غير RxNorm)، فقرروا هل يدخلوا في المثائل ولا لأ.
- مفيش `usage_en`، ومفيش مراجعة صيدلي.
