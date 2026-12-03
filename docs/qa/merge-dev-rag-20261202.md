# تحقق دمج dev في rag — 2026-12-02

تم دمج `origin/dev` عند `0e6b320a391662a0d300098449074854aff6d743` في
`rag` عند `ea6b4f43c697a68c0f8752025e38830fdbc8d1f3` باستخدام بيئة `.venv` في جذر المشروع.

- ملفا التداخلات والحمل/الرضاعة مطابقان حرفيًا لنسخة `origin/dev`، مع استثنائهما من تجاهل CSV الخام.
- احتُفظ بمسار `/chat` وعقد `ChatState` والملف الصحي والأسئلة المجمّعة مع تحديثات الكتالوج والواجهة.
- احتُفظ بتأكيد الملف الصحي لكل محادثة والحفظ المحلي الاختياري، وfallback الخطوط، وافتراضي `/api/v1` عبر Vite proxy.
- استُعيدت أنواع التداخلات الدوائية التي أسقطها الدمج التلقائي.

احتاج تفعيل OTC إلى توافق محدود داخل الأداة غير المتصلة: قيم العرض الجديدة في
`form_variant` و`strength_denominator` تغيّر البصمة المخزّنة. تتطلب الأداة تطابق بصمتي
المصدر قبل التصحيح وبعده مع الاعتماد الأصلي، ثم تطابق هوية الصف كاملة مع التحويل الحتمي
للعرض. تحتفظ بخلايا العرض وتطبّق الحقول المعتمدة وحدها. تُفحص ملفات المصدر أيضًا ضد
التغيير أثناء التفعيل، وتبقى بصمة runtime صارمة. لم يتغير ملف الاعتماد السريري.

أُصلح أيضًا تطابق الروشتة الملتبس: إضافة التركيز إلى البحث لا ترفع الاسم التقريبي إلى
تطابق مؤكد دون دليل تطابق الاسم أو بدايته؛ ما زال التركيز يميّز عروض الاسم الصحيح.

أُعيد بناء الكتالوج من `data/processed` مع `--safety-dir ../data/raw` وتاريخ الإصدار
`2026-12-02`. حُفظت النسخة القديمة في `tmp/dawai-before-dev-merge.db`. منع قارئ Windows
استبدال الملف، فبُنيت نسخة مؤقتة ونُشرت بمعاملة SQLite ذرية باستخدام
`scripts.activate_reviewed_otc.publish_staged_database`، ثم شُغّل:

```powershell
# من backend، بعد بناء الكتالوج؛ احتفظ بملفات CSV المطابقة للاعتماد في data/processed.
..\.venv\Scripts\python.exe -B -m scripts.activate_reviewed_otc --apply --report ../tmp/merge-otc-activation.json
```

| فحص البيانات | النتيجة |
| --- | --- |
| مخطط الكتالوج | 3 |
| السجلات / core / excluded | 30,401 / 25,773 / 4,628 |
| أعلام الأمان / التداخلات | 206 / 100 |
| aliases مؤكدة / سجلات ظاهرة | 868 / 29,533 |
| خلايا SQL NULL في drugs_normalized | 0 |
| تصحيحات OTC مطبّقة / منتجات / روابط | 22 / 203 / 59 |
| مسارات الأعراض المفعّلة | 13 |
| RAG: مواد / مقاطع / FTS | 121 / 846 / 846 |
| توافق RAG مع البطاقات المراجعة | مطابق بالكامل؛ بلا مسودات، hash-1024 |
| سلامة SQLite | ok للقاعدتين؛ لا أخطاء مفاتيح أجنبية في الكتالوج |

لم يحتج `backend/rag.db` إلى إعادة بناء. تحقّق Smoke من ثبات بصمتي القاعدتين خلال التشغيل.

| التحقق | النتيجة |
| --- | --- |
| pytest: جميع اختبارات backend وأدوات بوابات OTC/RAG | 799 passed |
| frontend/tests | 16 passed |
| npm run build | ناجح، TypeScript وVite |
| scripts.check_types_sync | types in sync |
| ruff check . من backend | All checks passed |
| Smoke على القاعدة والفهرس الحقيقيين | 103/103 |
| git diff --check لملفات الحل والتكامل مقارنةً بـ origin/dev | ناجح |

استُخدمت الأوامر التالية؛ اختبارات جذر `tests/` قوالب توثيقية لا تحتوي حالات قابلة للتشغيل:

```powershell
# من backend
$env:DAWAI_LLM_ENABLED = 'false'
..\.venv\Scripts\python.exe -B -m pytest tests scripts/test_otc_product_gate.py scripts/test_rag_release_guards.py -p no:cacheprovider --junitxml=../tmp/merge-pytest.xml
..\.venv\Scripts\python.exe -B -m ruff check .
..\.venv\Scripts\python.exe -B -m scripts.check_types_sync
# من frontend
node --test tests/*.test.mjs
npm.cmd run build
# من الجذر
.\.venv\Scripts\python.exe -B backend/scripts/smoke_catalog_rag.py --output tmp/merge-catalog-rag-smoke.json
```

Smoke يستخدم lifespan ومسارات FastAPI والكتالوج والمسترجع الحقيقيين عبر ASGI TestClient
بلا mocks أو dependency overrides أو اتصالات خارجية. يفحص كذلك الملف الصحي وحواجز الفرز.
صدر تحذير deprecation واحد من TestClient/httpx أثناء pytest دون إخفاقات.

فحص whitespace الشامل للدمج يرصد نهايات الأسطر في ملفي CSV المعالجين وسطرًا فارغًا
أخيرًا في `HeroAmbientField.css` كما وردت من `dev`؛ حُفظت ملفات الفريق بهذه الصيغة.

التقارير المحلية التفصيلية غير المتتبعة: `tmp/merge-pytest.xml`،
`tmp/merge-otc-activation.json`، `tmp/merge-database-verification.json`،
`tmp/merge-catalog-rag-smoke.json`. قاعدة `data/dawai.db` والنسخ الاحتياطية محلية وغير متتبعة.
