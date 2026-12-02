# دوائي (Dawai) — ملخص إنجازات عمر (البيانات، السيرفر، الأمان، السحابة، وتطبيق الموبايل)

> ملف جاهز للـ Presentation — يغطي جزئية **عمر (`Omar4341`)** بالكامل في مشروع **دوائي (Dawai)**: هندسة وتنظيف قاعدة بيانات الأدوية المصرية، بناء وتأمين الـ Backend API، النشر السحابي والـ CI/CD على Azure، ربط وتشخيص الـ AI Vision OCR، وبناء تطبيق الموبايل الكامل بمزامنة لحظية مع الويب وتقويم جوجل.

---

## 1. ملخص تنفيذي بالأرقام (Key Impact Metrics)

| المؤشر | النتيجة المحققة |
|---|---|
| إجمالي سجل الأدوية المصرية | **30,401** منتج دوائي (`29,533` منتج فريد ظاهر بعد توحيد التكرارات) |
| إزالة التكرارات (Deduplication) | توحيد **868** صنف مكرر مؤكَّد عبر جدول `drug_duplicate_aliases` مع تدقيق يدوي (`manual_duplicate_aliases.csv`) |
| اكتمال البيانات (Zero-NULL Audit) | **0 خلايا NULL أو فارغة** عبر جميع الـ **58 عموداً**، و **0 قيم `UNKNOWN`** في البيانات الأساسية |
| محرك البدائل والمثائل الآمنة | رفع الأدوية القابلة للتقييم المباشر **+964 دواء** (`9,929 → 10,893` صف مكافئ `OK`) |
| تصحيح مسارات الإعطاء والشركات | تصحيح **15** قرص فموي كان مصنَّفاً خطأً، استعادة **619** حقنة و **27** بخاخ/نقط، وتنظيف أسماء **24,075** شركة مصنعة (`0` رموز `>` متبقية) |
| النشرات العربية والصور | نشرات طبية عربية مبسّطة من **6 أقسام** + صور العلب بصيغة **WebP** مستضافة على **Cloudflare R2** |
| المزامنة مع الـ RAG | توليد وتصدير أرشيف `rag_documents.jsonl.gz` متزامن بالكامل مع الكتالوج المنقَّح (`29,533` وثيقة) |
| الأداء والسحابة | FastAPI على **Azure App Service** مع CI/CD تلقائي على GitHub Actions، ومبدّل خطط (`F1 / B1 / B2`) للتوفير |
| تطبيق الموبايل | تطبيق **React Native / Expo** كامل (16+ شاشة، RTL، Light/Dark) مع مزامنة لحظية مع الويب عبر **Supabase** و **Google Calendar** |

---

## 2. هندسة وتنظيف قاعدة بيانات الأدوية المصرية (Data Engineering & Catalog Integrity)

### أ. التنظيف الشامل (Zero-NULL & Normalization)
- توحيد البيانات من مصادر السوق المصري في قاعدة بيانات **SQLite للقراءة فقط (Read-Only)** مضغوطة (`dawai.db.gz`) مع فهرس بحث نصي كامل **FTS5 (`drugs_fts`)** لـ `29,533` دواء فريد.
- إزالة جميع القيم الفارغة (`NULL` / empty) من كافة الأعمدة الـ 58، وإزالة الحقول الداخلية غير الملائمة للعرض (`price_source`)، وتوحيد اسم مصدر البيانات إلى `Dawai Egyptian Medicine Catalog (Unified)`.
- استضافة صور علب الأدوية بصيغة **WebP** عالية الكفاءة على **Cloudflare R2** مع قائمة مضيفين مسموح بها فقط (`DAWAI_ALLOWED_IMAGE_HOSTS`).

### ب. إزالة التكرارات وبناء محرك المثائل الدوائية (Deduplication & Bioequivalence)
- إنشاء جدول `drug_duplicate_aliases` لدمج **868** دواءً مكرراً مع الحفاظ على التوافقية واسترجاع **213** سجلًا رئيسيًا (Canonical) صحيحًا.
- ترقية محرك المطابقة لزيادة الأدوية القابلة للمقارنة الآمنة بمقدار **+964 دواء** (`OK` equivalence ارتفعت من `9,929` إلى `10,893`):
  - **Grade A (مثيل مطابق):** نفس المادة الفعالة والتركيز والشكل الصيدلي ونوع الإطلاق — مرتبة من الأرخص لتوفير التكلفة على المريض.
  - **Grade B / C:** نفس المادة الفعالة بتركيز أو شكل صيدلي مختلف.
  - **Grade D:** بديل علاجي من نفس الفئة مع تحذير واضح بمراجعة الطبيب/الصيدلي.
- تصحيح **90** حالة تركيبات متعددة (`COMBO_STRENGTH_UNMAPPED`)، واستعادة **619** حقنة و**27** بخاخ/قطرة، وإصلاح تصنيف **15** قرصاً فموياً.

### ج. المحتوى الطبي العربي وتصدير الـ RAG
- بناء نشرات طبية عربية مبسّطة ومقسّمة إلى **6 أقسام واضحة**: *(نظرة عامة، المواد الفعالة، الجرعة وطريقة الاستخدام، الآثار الجانبية، موانع الاستخدام، التحذيرات والتداخلات)*.
- تحديث أرشيف الـ RAG (`rag_documents.jsonl.gz`) بشكل متطابق مع قاعدة البيانات لضمان أن الشات بوت يقرأ نفس الأسعار والشركات والبيانات النظيفة.

---

## 3. تطوير الـ Backend API والأداء (FastAPI Layer-2 Gateway)

- **تحسينات الـ API والبحث:**
  - إضافة دعم الترقيم (`page` Pagination) في `/api/v1/drugs/search` مع دعم البحث بالاسم العربي/الإنجليزي، المادة الفعالة، الباركود (`EAN-13 / GTIN-14 / GS1 DataMatrix`)، واقتراحات التصحيح الإملائي (`did_you_mean`).
  - تحسين خدمة أقرب الصيدليات (`/api/v1/pharmacies/nearby`) عبر **Superset-Radius Caching**، ووضع مهلة صريحة للخوادم الخارجية (`UPSTREAM_TIMEOUT_SECONDS = 5.5s`)، وإرجاع هيدر `Retry-After: 15` عند حالة `503`.
- **ربط وتشخيص خدمة قراءة الروشتات (AI Vision OCR — `/api/v1/rx/extract`):**
  - ربط Azure Backend بسيرفر الذكاء الاصطناعي (`Qwen3-VL` على Kaggle GPU T4) عبر متغير بيئة مرن (`DAWAI_VISION_API_URL`) وإرسال الصور عبر `POST /analyze-rx` (`multipart/form-data`, key=`file`) بدون حفظ أي صورة على القرص أو قاعدة البيانات.
  - اكتشاف وإصلاح مشكلة حرجة أثناء الاختبار الفعلي على روشتة مكتوبة بخط اليد: سيرفر الـ AI كان يرجّع `safety_warnings` كـ **قائمة Objects** (مثل تحذير تكرار المادة الفعالة) بينما كان التحقق الصارم يطلب نصوصاً فقط (`ValidationError → 503`). تم تعديل [`vision.py`](file:///d:/dev/Dawaii/backend/app/engines/vision.py) مع إضافة Unit Test في [`test_rx_extract.py`](file:///d:/dev/Dawaii/backend/tests/test_rx_extract.py) ورفع الـ Timeout إلى **90 ثانية** على Azure و**120 ثانية** على الويب والموبايل — وتمت التجربة بنجاح (`HTTP 200 OK`) ومطابقة الأدوية بالصور والأسعار.

---

## 4. الأمان والخصوصية (Security & Privacy Architecture) — محور رئيسي للعرض

تم تصميم نظام **دوائي** بعقلية **Security-by-Design** و **Zero-PII Storage** على مستوى السيرفر والموبايل والبيانات:

### أ. أمان الـ Backend وطبقة الـ ASGI Middleware (`backend/app/security.py` & `config.py`)
1. **سلسلة Middlewares مرتبة من الخارج للداخل:**
   `SecurityHeaders → RequestId → AccessLog → CORS → BodySizeLimit → RateLimit → InternalError`
2. **رؤوس الأمان الصارمة (Security Headers على كل رد):**
   - `Strict-Transport-Security: max-age=31536000; includeSubDomains` (HSTS في الإنتاج)
   - `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'`
   - `X-Content-Type-Options: nosniff`، `X-Frame-Options: DENY`، `Referrer-Policy: no-referrer`
   - `Cross-Origin-Resource-Policy: same-site`، `Cache-Control: no-store`، `Permissions-Policy`
3. **التحقق الصارم وقت التشغيل (Fail-Fast Production Validation):**
   - منع تشغيل الإنتاج إذا وُجد `CORS = *` أو أصل `http://` غير مشفر، أو إذا كانت صفحات `/docs` و`/openapi.json` مفعّلة في الإنتاج.
   - قصر `DAWAI_CORS_ORIGINS` على الدومين المعتمد (`https://dawai-ivory.vercel.app`) ومنع `allow_credentials=True` غير الضروري.
4. **الحماية من إساءة الاستخدام (Rate Limiting & Body Size Caps):**
   - **Sliding-Window Rate Limiter** لكل IP مع مستويات مختلفة (عام، `/health`، والمسارات المكلفة `/rx/extract` و`/chat`)، وحماية ضد تزوير `X-Forwarded-For` عبر قائمة `trusted_proxy_ips`.
   - **تقييد حجم الطلبات (Streaming Byte Counting):** حد أقصى **16 KiB** للطلبات العادية و**8 MiB** لرفع الروشتات مع عدّ البايتات أثناء البث لمنع الالتفاف عبر Chunked Transfer.
5. **أمان معالجة صور الروشتات (In-Memory Sanitization & Zero Retention):**
   - معالجة الصور بالكامل في الذاكرة (`io.BytesIO`) **بدون كتابة أي ملف على القرص وبدون تخزين أي روشتة في قاعدة البيانات**.
   - التحقق من **Magic Bytes** + فك التشفير بـ Pillow (JPEG/PNG/WebP فقط)، رفض الصور المتحركة، وضع سقف **20 مليون بكسل** لمنع هجمات **Decompression Bomb**، وإعادة التشفير لتجريد كل بيانات **EXIF / GPS / Metadata** قبل إرسالها لمحرك الـ Vision.
6. **أمان قاعدة البيانات والسجلات والأخطاء (Read-Only DB & Privacy-Safe Logging):**
   - فتح قاعدة بيانات الأدوية في وضع **القراءة فقط (`mode=ro`, `chmod 444`)** داخل `/tmp/dawai.db` — مما يمنع عملياً أي تعديل أو SQL Injection كتابي.
   - **سجلات آمنة للخصوصية (Privacy-Safe Access Logs):** تسجيل `request_id, method, route_template, status, duration_ms` فقط — **ممنوع تماماً** تسجيل استعلامات البحث أو أسماء الأدوية أو نصوص الروشتات أو الـ Stack Traces في الردود أو اللوجات.
   - **رسائل خطأ موحّدة وآمنة (Error Envelope):** لا يتم إرجاع أي تفاصيل داخلية أو مسارات ملفات أو رسائل استثناءات خام للعميل أبداً.

### ب. أمان الموبايل وقاعدة بيانات المرضى (Supabase RLS & Device Storage)
1. **Row-Level Security (RLS) صارم على Supabase:**
   - تفعيل RLS على الجداول الثلاثة (`patient_profiles`, `patient_medications`, `medication_logs`) بحيث لا يستطيع أي مستخدم قراءة أو تعديل إلا صفوفه فقط عبر `auth.uid()`.
2. **تخزين الجلسات المشفّر على الهاتف:**
   - حفظ توكنات الجلسة وGoogle OAuth داخل **Android Keystore / iOS Keychain** عبر `expo-secure-store` مع تقسيم آمن (Chunked SecureStore) لتجنب حد الـ 2048 بايت.
3. **أقل صلاحيات ممكنة في Google OAuth (Least Privilege):**
   - طلب نطاق `https://www.googleapis.com/auth/calendar.events` فقط لإضافة وحذف تذكيرات الدواء بموافقة المستخدم الصريحة، دون الوصول لبريد المستخدم أو ملفاته أو باقي بياناته.
4. **إدارة الأسرار والـ Git Hygiene:**
   - فصل جميع المفاتيح في `.env` متجاهَلة تماماً في `.gitignore`، وعدم كشف أي `VISION_API_TOKEN` أو أسرار في الكود أو اللوجات، وعزل فرع الموبايل (`feat/mobile-app`) تماماً عن `backend/` و`frontend/`.

---

## 5. النشر السحابي وهندسة التشغيل (Azure Cloud & CI/CD)

- **استضافة الإنتاج على Azure App Service (Linux):**
  - سكربت تشغيل إنتاجي [`backend/startup.sh`](file:///d:/dev/Dawaii/backend/startup.sh) يقوم بفك ضغط قاعدة البيانات المضغوطة تلقائياً على قرص الـ SSD المحلي السريع (`/tmp/dawai.db` بصلاحيات `0444` قراءة فقط) لتفادي بطء تخزين `/home` الشبكي، مع دعم تعدد الـ Workers عبر `WEB_CONCURRENCY`.
- **خط CI/CD تلقائي عبر GitHub Actions ([`deploy-backend-azure.yml`](file:///d:/dev/Dawaii/.github/workflows/deploy-backend-azure.yml)):**
  - عند كل `push` على `dev`: فك قاعدة البيانات → تشغيل اختبارات **`pytest`** بشكل صارم → فحص **Ruff** و **Bandit Security Scan** → تجميع حزمة Linux نظيفة → النشر التلقائي على Azure → Smoke Test تلقائي على `/api/v1/health`.
- **التحكم في التكلفة والأداء ([`switch-plan.ps1`](file:///d:/dev/Dawaii/scripts/azure/switch-plan.ps1)):**
  - بناء أداة PowerShell ذكية للتبديل الفوري بضغطة أمر بين باقة **`free` (F1)** للتطوير، و**`b1`**، و**`b2` / `demo`** (2 vCPU, 3.5 GB RAM, `Always On`, `WEB_CONCURRENCY=2`) وقت العروض والمناقشة.

---

## 6. تطبيق الموبايل الكامل (Dawai Mobile App — React Native / Expo)

تم بناء تطبيق موبايل كامل من الصفر على برانش منفصل (`feat/mobile-app`) مطابق لنظام التصميم (Google Stitch — خط **Cairo** العربي، باليت الأخضر الصيدلي `#2F4D3C`، دعم **RTL كامل**، ووضع **Light / Dark Mode**، مع حركة دخول اللوجو **Bowl of Hygieia**):

### الشاشات والميزات المنفّذة:
1. **شاشة البداية والترحيب وتسجيل الدخول (`index.tsx`, `welcome.tsx`):**
   - أنيميشن شعار **دوائي** + تسجيل دخول بـ **Google OAuth** (مع ربط تقويم جوجل) أو البريد الإلكتروني أو التصفح كزائر.
2. **الشاشة الرئيسية (`home.tsx`):**
   - كارت **الجرعة القادمة** مع زر «تم أخذ الجرعة ✓» فوري، بانر **اسأل دوائي (الشات بوت الذكي)**، شبكة الخدمات السريعة (مسح الروشتة، فحص التداخلات، أقرب صيدلية، 16 تصنيف طبي)، والأدوية الأكثر بحثاً في مصر.
3. **البحث الذكي والباركود (`search.tsx`, `scan-barcode.tsx`):**
   - بحث فوري في 30,000+ دواء مع فلاتر الشكل الصيدلي (أقراص، كبسولات، شراب، حقن، كريم...)، ترقيم النتائج، وماسح باركود بالكاميرا (EAN-13 / GS1 DataMatrix).
4. **تفاصيل الدواء والبدائل الآمنة (`drugs/[id].tsx`, `drugs/[id]/alternatives.tsx`):**
   - صورة العلبة، السعر الرسمي وسعر الوحدة، النشرة العربية المبسطة (6 أقسام قابلة للفتح)، تنبيهات الأمان (`NTI`، `Do Not Crush`، الحمل والرضاعة، الجدول)، وشاشة البدائل المصنفة `Grade A / B-C / D` مع فرق السعر.
5. **خزانة «أدويتي» والتنبيهات وتقويم جوجل (`medications.tsx`, `add-medication.tsx`):**
   - إضافة الدواء بمواعيد الجرعات وعلاقتها بالأكل (قبل/بعد/مع الأكل)، تنبيهات محلية (`expo-notifications`) + إنشاء/حذف مواعيد يومية تلقائياً في **Google Calendar** بتوقيت `Africa/Cairo`، وفحص تداخلات دوائية تلقائي بين أدوية المريض عبر السيرفر.
6. **المزامنة اللحظية الكاملة مع الويب (Real-Time Web ↔ Mobile Sync):**
   - ربط الموبايل مباشرة على نفس جداول الويب في **Supabase** (`patient_profiles`, `patient_medications`, `medication_logs`) بتوقيت `Africa/Cairo` (`YYYY-MM-DD`) مع اشتراك **Supabase Realtime** — فأي دواء يُضاف من الويب يظهر فوراً في الموبايل، وأي جرعة تُعلَّم «تم التناول» في الموبايل تسمّع فوراً في الويب.
7. **أقرب صيدلية بالخريطة (`pharmacies.tsx`):**
   - خريطة **Leaflet + OpenStreetMap** تفاعلية، تحديد الموقع بالـ GPS أو البحث بالمنطقة، فلاتر (24 ساعة / توصيل)، وزر اتجاهات Google Maps واتصال مباشر.
8. **قراءة الروشتات (`scan-rx.tsx`) والمساعد الذكي «اسأل دوائي» (`chat.tsx`):**
   - متصلين مباشرة بـ Azure (`/api/v1/rx/extract` و `/api/v1/chat`) بنفس الـ API Contract الخاص بالويب وفريق الـ RAG، بحيث أي تحديث على السيرفر يسمّع تلقائياً على الويب والموبايل معاً.
9. **تجهيز وبناء ملف Android APK مستقل (`com.dawai.app`):**
   - توليد أيقونات Launcher و Adaptive Icon و Splash بدقة `1024×1024` من شعار **دوائي** الرسمي ليعمل كتطبيق مستقل تماماً على الأندرويد.

---

## 7. اقتراح تقسيم الشرائح للـ Presentation (Slide Outline لجزئية عمر)

1. **Slide 1 — التحدي والبيانات (Data Pipeline):** كيف حوّلنا 30,401 دواء مصري لقاعدة بيانات Zero-NULL بـ 0 قيم مفقودة + إزالة 868 تكرار + رفع البدائل الآمنة +964 دواء.
2. **Slide 2 — المعمارية والأداء (Architecture & Azure Cloud):** رسمة التدفق *(Web + Mobile → Azure FastAPI Read-Only SQLite → Cloudflare R2 + Supabase Realtime + Kaggle Vision GPU)* + CI/CD و `switch-plan.ps1`.
3. **Slide 3 — الأمان والخصوصية (Security Highlights):** الـ 7 Middlewares، Zero-PII Logging، In-Memory Image Sanitization (EXIF stripping & Decompression Bomb protection)، Read-Only DB، و Supabase RLS + SecureStore.
4. **Slide 4 — تجربة الموبايل والمزامنة (Mobile App Demo):** لقطات من تطبيق **دوائي** (الرئيسية، البحث بالصور، التفاصيل والبدائل Grade A، خريطة الصيدليات، قراءة الروشتة، ومزامنة أدويتي + Google Calendar مع الويب).
