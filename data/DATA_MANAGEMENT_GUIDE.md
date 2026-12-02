# دليل إدارة بيانات «دوائي» من مكان واحد آمن (Single Source of Truth)

هذا الدليل يوضح كيفية الإضافة والتعديل والحذف والتحديث على بيانات الأدوية والأسعار والصور وقواعد الأمان من **مكان واحد موحّد** داخل `D:\scrapling\Dawaii\data\` بدون أي تعارضات Git أو كسر لباك اند أدهم أو الفرونت اند.

---

## 1. خريطة الملفات (المكان الواحد الموحّد)

| المسار | النوع | مسموح التعديل اليدوي؟ | متتبع في Git؟ | الوظيفة |
| :--- | :---: | :---: | :---: | :--- |
| `data/processed/manual_overrides.csv` | Excel CSV (UTF-8-BOM) | **نعم (الملف المفضل لك!)** | نعم | **إضافة / تعديل / حذف** أي دواء أو سعر أو وصف؛ تعديلاتك هنا لها الأولوية القصوى ولا تُمسح أبدًا عند إعادة تشغيل Scrapling |
| `data/processed/manual_duplicate_aliases.csv` | CSV مراجعة التكرارات | نعم، بعد مراجعة الهوية والعبوة | نعم | ربط `duplicate_product_id` بسجل `canonical_product_id` مع `reason`؛ القيم المعروفة المتعارضة تمنع البناء |
| `data/raw/nti_substances.csv` | Excel CSV (UTF-8-BOM) | نعم | نعم | قواعد الأدوية ضيقة المجال العلاجي (`NTI` — 40 قاعدة) |
| `data/raw/ismp_do_not_crush.csv` | Excel CSV (UTF-8-BOM) | نعم | نعم | قواعد الأقراص/الكبسولات الممنوع سحقها (`DO_NOT_CRUSH` — 77 قاعدة) |
| `data/raw/egypt_controlled_substances.csv` | Excel CSV (UTF-8-BOM) | نعم | نعم | ضوابط الصرف وأدوية الجدول والمستشفيات بهيئة الدواء المصرية (`37` تحذير `CONTROLLED`/`HOSPITAL_ONLY` + `8` أدوية `RX` عالية الحساسية) |
| `data/raw/pregnancy_lactation_flags.csv` | Excel CSV (UTF-8-BOM) | نعم | نعم | تحذيرات الحمل والرضاعة عالية الخطورة (`PREGNANCY_RISK` — 35 مادة) |
| `data/raw/drug_interactions.csv` | Excel CSV (UTF-8-BOM) | نعم | نعم | التداخلات الدوائية الخطيرة والممنوعة (`CONTRAINDICATED` / `MAJOR` — 60 زوجاً) |
| `data/processed/dawai_core.csv` | CSV موحّد | تلقائي | نعم | الكتالوج الأساسي الموحّد والمُثرى (يُولّد تلقائيًا بالـ pipeline) |
| `data/processed/dawai_excluded.csv` | CSV موحّد | تلقائي | نعم | المنتجات المستبعدة الناقصها حقل أساسي (يُولّد تلقائيًا) |
| `data/processed/dawai.db.gz` | نسخة مضغوطة من القاعدة | تلقائي | نعم | النسخة الموحدة المضغوطة للتيم (تُفك في ثانيتين إلى `data/dawai.db`) |
| `data/processed/DATA_COMPLETENESS_REPORT.md` | تقرير Markdown | تلقائي | نعم | تقرير نسب الامتلاء قبل وبعد كل تحديث |
| `data/processed/missing_data_remaining.csv` | شيت Excel للنواقص | تلقائي | لا (مشتق) | قائمة كل منتج ما زال به عنصر ناقص (للمراجعة اليدوية) |
| `data/dawai.db` | قاعدة SQLite (`SCHEMA_VERSION=3`) | **تلقائي فقط** | **لا (تُفك أو تُبنى)** | القاعدة الحية الموحدة التي يقرأ منها الباك اند (`Read-Only`) وتحتوي على الأدوية + الأمان + التداخلات + `FTS5` + الجداول العلائقية + `drug_duplicate_aliases` |
| `data/processed/rag_documents.jsonl.gz` | ملف RAG مضغوط | تلقائي | نعم | وثائق الـ RAG المحدثة تلقائيًا من `data/dawai.db` |

---

## 1.5. تشغيل القاعدة الموحدة لأي عضو في الفريق (في ثانيتين!)

بعد `git pull`، يكفي تشغيل أمر واحد بدون أي مكتبات إضافية لفك `data/dawai.db` و`rag_documents.jsonl`:

```powershell
python scripts/dwaprices/unpack_data.py --force
```

---

## 2. كيف تضيف أو تعدّل أو تحذف دواء بأمان؟

التكرارات المؤكدة تبقى داخل `drugs_normalized` بمعرّفاتها الأصلية للحفاظ على الروابط القديمة، ويربطها جدول `drug_duplicate_aliases` بسجل ظاهر واحد. البحث والتصنيفات والبدائل وفهرس `FTS5` و`v_drugs_clean` وتصدير RAG تستبعد هذه النسخ. أعداد الحالة و`dataset_meta` تسجّل العدد الأصلي للصفوف.

التأكيد الآلي يتطلب تطابق الاسم بعد إزالة اختلافات الكتابة وعلامة `(N/A YET)`، والمادة والتركيز والشكل وطريقة الإعطاء ونوع الإطلاق والشركة والباركود والعبوة. نقص تفاصيل تقسيم العبوة مسموح مع حجم عبوة معلوم ومتطابق؛ اختلاف أي كمية معلومة يمنع الدمج. يُفضَّل السجل المتاح عند اختيار السجل الظاهر. تطابق الصورة أو الوصف أو علامة `possible_duplicate` وحدها لا يكفي. الحالات التي ينقصها حجم العبوة تحتاج ربطًا مراجعًا في `manual_duplicate_aliases.csv`.

عند نشر تعديل إصدار المخطط، أعد بناء `dawai.db.gz` مع الكود في نفس الإصدار؛ القاعدة القديمة ذات المخطط 2 لا تتوافق مع الكود ذي المخطط 3.

افتح الملف `data/processed/manual_overrides.csv` في Excel (أو VS Code):
- **لتعديل دواء موجود:** اكتب `UPSERT` في عمود `action`، وضع الـ `product_id` الخاص بالدواء، واملأ **فقط** الأعمدة التي تريد تعديلها (مثلاً `price_egp` و`price_updated_at` أو `usage_ar` أو `image_url`) واترك باقي الأعمدة فارغة.
- **لإضافة دواء جديد:** اكتب `UPSERT` في `action`، اترك `product_id` فارغًا (سيتم توليد ID ثابت تلقائيًا)، واملأ الحقول الأساسية (`name_en`, `name_ar`, `active_ingredient_key`, `manufacturer`, `category`, `price_egp`, `dosage_form`, `price_updated_at`).
- **لحذف دواء:** اكتب `DELETE` في `action` وضع الـ `product_id` الخاص به فقط.

بعد الحفظ، نفّذ **أمرًا واحدًا فقط** لإعادة بناء كل شيء بأمان وذرية:

```powershell
python D:\scrapling\Dawaii\scripts\dwaprices\rebuild_dawai_all.py
```

هذا الأمر يقوم تلقائيًا بـ:
1. تطبيق كاش أسعار 2026 (`D:\scrapling\scrape_2026_cache.db` إن وُجد) + تعديلاتك اليدوية في `manual_overrides.csv` (تم دمج كامل بيانات `dwaprices.db` السابقة نهائيًا داخل `dawai_core.csv` و`dawai_excluded.csv` وإزالة القاعدة القديمة لمنع أي التباس).
2. تحديث `dawai_core.csv` و`dawai_excluded.csv` وتقارير النواقص.
3. بناء `data/dawai.db` ذريًا مع الـ 189 قاعدة أمان (`NTI` / `DO_NOT_CRUSH` / `CONTROLLED` / `PREGNANCY_RISK`) والـ 60 تداخل دوائي (`drug_interactions`) + جداول `drug_ingredients` و`drug_therapeutic_uses` وفهرس `drugs_fts` (`FTS5`) وفحص `PRAGMA integrity_check`.
4. ضغط `data/processed/dawai.db.gz` للتيم ومزامنة نسخة نظيفة إلى `D:\scrapling\compination\dawai.db`.
5. إعادة توليد `data/processed/rag_documents.jsonl` (+ `.gz`) وعينة `data/samples/rag_sample_50.jsonl` لفريق الـ RAG.

---

## 3. كيف تحدث أسعار 2026 أو الصور الناقصة مستقبلًا باستخدام Scrapling؟

```powershell
# 1) سحب/استكمال أحدث أسعار 2026 والباركود والصور من egyptdwa.com وchefaa.com
python D:\scrapling\Dawaii\scripts\dwaprices\scrape_prices_2026.py --source all --mode outdated

# 2) دمج البيانات المسحوبة وتحديث شيت النواقص
python D:\scrapling\Dawaii\scripts\dwaprices\rebuild_dawai_all.py

# 3) تحميل الصور الجديدة للناقص، استبعاد الصور الافتراضية تلقائيًا، تحويلها WebP، ورفعها على Cloudflare R2
python D:\scrapling\Dawaii\scripts\dwaprices\sync_missing_images_r2.py --stage all

# 4) إعادة بناء القاعدة النهائية بعد ربط صور R2 الجديدة
python D:\scrapling\Dawaii\scripts\dwaprices\rebuild_dawai_all.py
```
