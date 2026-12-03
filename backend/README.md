# دوائي — الباك اند (Layer 2 Gateway + Layer 4 Data)

واجهة برمجة تطبيقات سريعة وآمنة مبنية بـ **FastAPI** و**SQLAlchemy** مع قاعدة بيانات مصرية منظّفة (`SQLite` للقراءة فقط وقت التشغيل / جاهزة للانتقال إلى `PostgreSQL`) لتطبيق **دوائي (Dawai)**.

- متوافق مع **Python 3.10+** (متجرب محليًا على `3.10.6`، وCI على `3.12`).
- يغطي **30,401 دواء ومنتج** بأسعار محدّثة وموثّقة حيًا من 5 سلاسل صيدليات مصرية، ومرتبطين بـ **26,661 صورة WebP** على **Cloudflare R2** (`89.7%` من الأدوية)، مع **189 قاعدة أمان** (`NTI` / `DO_NOT_CRUSH` / `CONTROLLED` / `PREGNANCY_RISK`) و**60 تداخل دوائي خطير/ممنوع**.

---

## 1. المتطلبات وتجهيز البيئة (Windows PowerShell)

```powershell
# من جذر الريبو: استخدم البيئة الافتراضية في الجذر لكل أوامر التسليم.
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements-dev.txt

# فك الكتالوج، ثم طبّق اعتماد OTC؛ ملف dawai.db المحلي غير متتبّع في Git.
python scripts/dwaprices/unpack_data.py --force
Push-Location backend
..\.venv\Scripts\python.exe -B -m scripts.activate_reviewed_otc --apply
..\.venv\Scripts\python.exe -B -m scripts.validate_triage
Pop-Location
```

تفعيل `FULL_PRODUCTION_OTC_ENABLED` يعتمد على مدخلات المراجعة المتتبّعة باسم `Ahmed Mostafa` بتاريخ `2026-12-02`. أمر التفعيل لازم بعد كل فك جديد للكتالوج، ويحفظ نسخة احتياطية ويختبر المسارات الآمنة الثلاثة عشر قبل النشر. التغييرات محصورة في هويات المنتجات المعتمدة وجداول OTC؛ مراجعة كارت تعليمي لا تمنح أهلية ترشيح للأعراض. التفاصيل في [دليل الفرز](../data/triage/README.md).

> كل المكتبات في `requirements.txt` و`requirements-dev.txt` مثبّتة بإصدارات محددة (`==`) ومفحوصة بـ `pip-audit`.

---

## 2. بناء قاعدة البيانات (`data/dawai.db`)

ملفات الداتا النهائية المعتمدة (`dawai_core.csv` و`dawai_excluded.csv` من `origin/dev` كوميت `5b605d6`) موجودة في `data/processed/`. لبناء `data/dawai.db` بشكل آمن وذري (Atomic):

```powershell
cd D:\hacthone\Dawaii\backend
.\.venv\Scripts\Activate.ps1
python -m scripts.normalize_db --input ..\data\processed --out ..\data\dawai.db --version 2026-11-28 --data-updated-at 2026-11-28
```

ولأي تحديثات مستقبلية توضع داخل `data/incoming/` (مع ملفات تحذيرات الأمان الاختيارية في `data/incoming/safety/`):

```powershell
python -m scripts.normalize_db --input ..\data\incoming --out ..\data\dawai.db --version YYYY-MM-DD --safety-dir ..\data\incoming\safety
```

**ملاحظات مهمة عن البناء:**
- السكربت يبني في ملف مؤقت أولًا، يفحص `PRAGMA integrity_check`، يضبط `PRAGMA journal_mode=DELETE` ويشغّل `VACUUM`، ثم ينشر الملف ذريًا بـ `os.replace` (حتى لا تبقى ملفات `-wal`/`-shm` وتعمل القراءة فقط `mode=ro` بدون مشاكل).
- لو السيرفر شغال وماسك `data/dawai.db` على Windows، السكربت يحذف الملف المؤقت، يحافظ على القاعدة القديمة كما هي، ويخرج بكود `2`.
- ملفات `dwaprices.db` (Format B) يتم اكتشافها بالقراءة فقط ورفضها عمدًا لحين اعتماد mapping رسمي.
- **ممنوع** عمل commit لـ `data/dawai.db` أو `backend/.env` أو أي ملفات داخل `data/incoming/`.

---

## 3. الإعدادات (`backend/.env`)

كل الإعدادات تبدأ بـ `DAWAI_` (انسخ `.env.example` من روت الريبو إلى `backend/.env` لو احتجت تعدّل أي قيمة محليًا):

| المتغير | القيمة الافتراضية | الشرح |
| --- | --- | --- |
| `DAWAI_ENV` | `development` | القيم المسموحة: `development` \| `test` \| `production`. |
| `DAWAI_DATABASE_URL` | `sqlite:///<REPO_ROOT>/data/dawai.db` | مسار مطلق تلقائيًا. يفتح **للقراءة فقط** وقت التشغيل (`mode=ro` + `PRAGMA query_only=ON` على SQLite، و`default_transaction_read_only=on` على PostgreSQL). |
| `DAWAI_CORS_ORIGINS` | `http://localhost:5173` | قائمة origins مسموحة مفصولة بفاصلة. ممنوع `*`. في `production` لازم `https://` فقط. |
| `DAWAI_API_PREFIX` | `/api/v1` | ثابت. |
| `DAWAI_RATE_LIMIT_PER_MINUTE` | `120` | حد الطلبات لكل IP في الدقيقة (`1..1000`) بـ LRU محدود الذاكرة. |
| `DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE` | `10` | حد المسارات المكلفة (`POST /rx/extract` و`POST /chat`). |
| `DAWAI_TRUSTED_PROXY_IPS` | *(فارغ)* | IPs الـ Reverse Proxy الموثوقة فقط لقراءة `X-Forwarded-For`. |
| `DAWAI_EXPOSE_IMAGE_URLS` | `true` | يرجّع روابط صور الأدوية المرفوعة على Cloudflare R2 في البحث والتفاصيل والبدائل (`DrugSummary.image_url`). غيّره إلى `false` لإخفاء الصور (`null`). |
| `DAWAI_ALLOWED_IMAGE_HOSTS` | `pub-843223ddc562452ba36cfb7886363622.r2.dev` | قائمة دومينات الصور المسموحة (HTTPS فقط، بدون credentials، بدون `*` أو wildcards، طول ≤ 500 حرف). |
| `DAWAI_LOG_LEVEL` | `INFO` | `DEBUG` \| `INFO` \| `WARNING` \| `ERROR` \| `CRITICAL`. |

---

## 4. تشغيل السيرفر محليًا

شغّل `uvicorn` دايمًا مع `--no-access-log --no-server-header` عشان ما يتسجلش `?q=` في اللوج (خصوصية بيانات المرضى) وما يظهرش هيدر السيرفر:

```powershell
cd D:\hacthone\Dawaii\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-server-header
```

- **Swagger UI** (في التطوير فقط، مقفول تلقائيًا في production): `http://127.0.0.1:8000/docs`
- **فحص الحالة:** `http://127.0.0.1:8000/api/v1/health`
- **العقد الكامل للـ API (للفرونت):** [`../docs/API_CONTRACT.md`](../docs/API_CONTRACT.md)
- **تقرير الحالة والأداء:** [`../docs/BACKEND_STATUS.md`](../docs/BACKEND_STATUS.md)

---

## 5. المسارات المتاحة (`/api/v1`)

| المسار | الوظيفة |
| --- | --- |
| `GET /api/v1/health` | حالة السيرفر والداتا بيز وعدد الأدوية وإصدار الداتا. |
| `GET /api/v1/drugs/search?q=&limit=` | بحث فوري بالعربي والإنجليزي (مع فلاتر اختيارية: `dosage_form`، `max_price`، `exclude_ingredient`، `in_core_only`، `hide_unavailable`). |
| `GET /api/v1/drugs/by-barcode/{barcode}` | البحث بالباركود (`EAN-13` / `GTIN-14`) أو كود **GS1 DataMatrix / QR** المطبوع على علب الدواء المصرية. |
| `GET /api/v1/drugs/{drug_id}` | تفاصيل الدواء كاملة (بما فيها الباركود، السعر القديم، حجم العبوة، `dispensing_status`، `therapeutic_uses`، ورابط الصورة). |
| `GET /api/v1/drugs/{drug_id}/alternatives` | المثائل (Grade A) والخيارات القريبة (B/C) والبدائل العلاجية (D) مرتبة بالسعر مع بطاقة الدليل (`evidence`) وتحذيرات الأمان (`NTI` / `DO_NOT_CRUSH` / `CONTROLLED` / `PREGNANCY_RISK`) والإخلاء الطبي. |
| `GET /api/v1/interactions/check?drug_ids=1,2` | فحص التداخلات الدوائية الخطيرة والممنوعة بين 2 إلى 10 أدوية (`CONTRAINDICATED` / `MAJOR`). |
| `GET /api/v1/categories` و`GET /api/v1/categories/{slug}/drugs` | تصفح الكتالوج عبر 16 تصنيفًا موحّدًا. |
| `POST /api/v1/rx/extract` | محجوز لقراءة الروشتة — يرجّع `501 NOT_IMPLEMENTED` بدون قراءة الـ body. |
| `POST /api/v1/chat` | محجوز للشات بوت (Phase 2) — يرجّع `501 NOT_IMPLEMENTED` بدون قراءة الـ body. |

---

## 6. الأداء والأمان (أهم المميزات)

- **سرعة الاستجابة (على الـ 30,401 دواء):**
  - فهرس البحث محمّل في الذاكرة وقت التشغيل مع تخطي البحث الضبابي عبر اللغات (العربي يبحث في العربي فقط والإنجليزي في الإنجليزي فقط)، بمتوسط زمن استجابة **~135–163 مللي ثانية** حتى في حالات الأخطاء الإملائية (`pandol`, `agmentin`, `كونكور`).
  - تجميع استعلامات تحذيرات الأمان في استعلام SQL واحد (`get_flags_batch`) بدل استعلام لكل بديل (إلغاء N+1)، بمتوسط **~89 مللي ثانية** لصفحة البدائل الكاملة (40 بديل).
  - كاش قراءة في الذاكرة لـ SQLite (`PRAGMA cache_size=-16000` + `temp_store=MEMORY`) مع قفل القراءة فقط (`mode=ro` + `PRAGMA query_only=ON`).
- **الحماية والخصوصية:**
  - `Pure ASGI Middleware` بالترتيب: `SecurityHeaders → RequestId → AccessLog → CORS → BodySizeLimit → RateLimit → InternalError`.
  - حجم الـ body محدود بـ `16 KiB` (و`8 MiB` لمسار الروشتة فقط) حتى مع الـ streaming.
  - عدم تسجيل أي نص بحث (`?q=`) أو body أو أسرار في اللوج، وتوحيد كل الأخطاء في envelope بدون تسريب stack traces.
  - فحص صارم لروابط الصور (`https` فقط، بدون credentials، مطابقة تامة لدومين Cloudflare R2).

---

## 7. الاختبارات وفحوصات الجودة والأمان

شغّلهم من مجلد `backend/` داخل `.venv`:

```powershell
pytest -v
ruff check .
bandit -q -r app scripts -ll
pip-audit -r requirements.txt
```

---

## 8. متطلبات الإنتاج (Production)

- اضبط `DAWAI_ENV=production` و`DAWAI_CORS_ORIGINS` بروابط `https://` صريحة فقط (يقفل `/docs` و`/openapi.json` تلقائيًا ويفعّل `HSTS`).
- السيرفر يرفض التشغيل (Fail-Fast) في `production` لو CORS غير آمن أو قاعدة البيانات غير قابلة للقراءة أو `schema_version` غير مطابق.
- في بيئة الإنتاج بأكتر من instance: استخدم PostgreSQL بصلاحية `SELECT` فقط وانقل الـ rate limiting لـ API Gateway أو Redis.
- **قبل الإطلاق العام:** يجب ملء ملفات `nti_substances.csv` و`do_not_crush.csv` بمراجعة صيدلي وحسم ترخيص البيانات.
