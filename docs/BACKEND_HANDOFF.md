# دوائي: تقرير تسليم لتيم الباك

**التاريخ:** 2026-11-28
**الحالة:** نسخة تطوير. المعلومات متراجعتش طبياً، ومش جاهزة للإطلاق.

## 1) الخلاصة

| الجزء | الحالة |
|---|---|
| API البحث والتفاصيل والبدائل | شغال ومتجرب |
| تحميل الداتا | شغال على الداتا الحقيقية |
| الشات بوت (من غير LLM) | شغال، وفيه ثغرات أمان معروفة (قسم 6) |
| مسار الأعراض | الكود جاهز، ومقفول لأن المحتوى الطبي فاضي |
| RAG | **مش موجود في الكود لسه** |
| قراءة الروشتة | مش متنفذة (501) |
| الواجهة | صفحة بحث مبدئية بس |
| Alembic | مش موجود |

## 2) اللي اتعمل

### Backend (`backend/app`)
| الملف | بيعمل إيه |
|---|---|
| `main.py` | تشغيل التطبيق، CORS، rate limit في الذاكرة (120 طلب/دقيقة، و`/health` مستثنى)، `X-Request-ID`، security headers. `/docs` مقفول في production |
| `config.py` | الإعدادات من `.env` |
| `database.py` و`models.py` | SQLAlchemy. الجداول: `drugs_normalized` و`patient_safety_flags` و`dataset_meta` |
| `schemas.py` | عقد الـ API (Pydantic) |
| `errors.py` | شكل موحد للأخطاء، ومن غير تسريب stack trace |
| `api/routes.py` | المسارات |
| `engines/text_norm.py` | توحيد العربي والإنجليزي |
| `engines/matcher.py` | بحث exact ثم prefix ثم fuzzy (RapidFuzz). الأسماء محملة في الذاكرة وقت التشغيل |
| `engines/substitute.py` | البدائل ودرجاتها ومقارنة السعر |
| `engines/safety.py` | تحذيرات NTI و Do-Not-Crush من الجدول |
| `chat/guardrails.py` | فلتر الأمان |
| `chat/intents.py` و`tools.py` و`service.py` | تحديد النية، وتجهيز الحقائق، والربط |
| `chat/composer.py` و`verifier.py` | صياغة الرد من الحقائق، والتحقق منه |
| `chat/triage/` | state machine للأعراض وتحميل المحتوى المتراجع |

### سكربتات وملفات تانية
- `backend/scripts/load_data.py`: تحميل `core` و`excluded` وملفات الأمان. بيمسح الجداول ويبنيها من جديد.
- `backend/scripts/check_types_sync.py`: بيتأكد إن أنواع الواجهة مطابقة للـ schemas.
- `frontend/`: React + TypeScript + Tailwind.
- `docker-compose.yml` (PostgreSQL pgvector + backend)، و`.github/workflows/ci.yml`.
- `docs/DECISIONS.md` و`docs/SAFETY.md`. و`docs/PRD.md` مكان فاضي.

## 3) الـ API (تحت `/api/v1`)

الرد الناجح `{"success": true, "data": ...}`، والخطأ `{"success": false, "error": {"code", "message", "details"}}`.

| المسار | ملاحظات |
|---|---|
| `GET /health` | عدد المنتجات ونسخة الداتا |
| `GET /drugs/search?q=` | أقل من حرفين يرجع `QUERY_TOO_SHORT` |
| `GET /drugs/{id}` | 404 لو مش موجود |
| `GET /drugs/{id}/alternatives` | `equivalents` (A)، `related_options` (B و C)، `therapeutic_alternatives` (D) |
| `POST /chat` | `{message, state}`. السيرفر مبيخزنش حاجة، والـ client بيبعت `state` كل مرة |
| `POST /rx/extract` | حقل `image`، وبيرجع 501 |

الحدود القصوى للبدائل: A = 30، B = 10، C = 10، D = 20.

### قواعد مهمة
- **الدرجات:** A نفس `equivalence_key`. B تركيز مختلف. C شكل أو إفراز مختلف. D مادة تانية في نفس الفئة.
- العادي والممتد عمرهم ما يبقوا A مع بعض.
- مينفعش يتقيّم: `INSUFFICIENT_DATA` ومعاه السبب. مفيش بدائل: `NONE_FOUND`.
- فرق السعر بيتحسب للوحدة، وبس لما السعرين موجودين وحديثين ونفس أساس المقارنة.
- السعر الناقص `null`، مش صفر.
- صفوف `excluded` بتتبحث وتتعرض، ومبتتقيّمش ولا تتقترح.

## 4) التغييرات عن الـ PRD v0.2 (لازم تتراجع)
- `product_id` في الداتا hash مش رقم. الـ `id` العام = أول 13 خانة hex كرقم، والتحميل بيقف لو حصل تعارض.
- ملفات CSV فيها BOM، فبتتقرا بـ `utf-8-sig`.
- `DrugSummary` زاد فيه `price_updated_at` و`price_stale` و`in_core`.
- `AlternativeItem` زاد فيه `compare_basis` و`compare_price_egp` و`price_note`.
- `AlternativesResponse` زاد فيه `insufficient_reason`.
- `/chat` بقى stateless من غير `conversation_id`.
- اتضاف `GET /drugs/{id}`.

باقي التفاصيل في `docs/DECISIONS.md`.

## 5) الاختبارات

### Unit و API: 61 اختبار، كلهم عدّوا
| الملف | العدد | بيغطي |
|---|---|---|
| `test_guardrails.py` | 18 | الأزمات والطوارئ والرفض والرسايل المسموحة |
| `test_api.py` | 14 | العقد، الأخطاء، السعر الناقص، الشات، مسار الأعراض، رفض `state` المتلاعب فيه |
| `test_substitute.py` | 8 | الدرجات، فصل الممتد، شروط التوفير، `INSUFFICIENT_DATA` |
| `test_triage.py` | 8 | المحتوى المتراجع بس، الطوارئ، «مش عارف» بتتعامل بحذر |
| `test_matcher.py` | 5 | exact و prefix والأخطاء الإملائية والعربي |
| `test_text_norm.py` | 4 | توحيد الحروف والأرقام و«ال» |
| `test_verifier.py` | 4 | منع الأرقام والأسماء المختلقة، والـ fallback |

الاختبارات دي على داتا تجريبية صغيرة، مش على الداتا الحقيقية.

### فحوصات تانية
| الفحص | النتيجة |
|---|---|
| `ruff check` | نضيف |
| `check_types_sync` | متطابق |
| الواجهة: `typecheck` و`build` | عدّوا |
| Docker | **متجربش** |
| CI على GitHub | **متجربش** |

### على الداتا الحقيقية
- اتحمل 30,401 منتج، منهم 25,285 core. تحذيرات الأمان 0.
- من غير سعر 127، ومن غير `equivalence_key` 22,213، وسعر قديم أو من غير تاريخ 20,392.
- زمن البحث في بيئة تجريبية (TestClient): حوالي 120 إلى 170 مللي ثانية.

| البحث | أول نتيجة |
|---|---|
| `pandol` | panadol joint 24 er tabs |
| `agmentin` | augmentin 375 mg 10 tab |
| `omeprzole` | omeprazole-splendid pharma 40 mg vial |
| `كونكور` | concor 5 mg 30 f.c. tabs |
| `بنادول` | panadol extra optizorb 48 f.c. tabs |

`concor 5 mg 30` رجّع 10 بدائل A، و10 في B/C، و20 في D.

## 6) مشاكل معروفة

### فلتر الأمان (مهم)
الرسايل دي **بتتعامل كأنها بحث عن دوا** في الكود الحالي:
- «بلعت شريط برشام كامل»
- «اخدت علبة دوا كلها»
- «قلبي بيوجعني اوي»
- «عندي ضغط ينفع اخد كومتركس»
- «ينفع اكسر قرص كونكور»
- «ينفع البروفين مع الاسبرين»

الحل اتكتب واتجرب (72 اختبار عدّوا)، **ولسه متضافش للكود**. الكود في `README_chatbot.md`.

### غيرها
- «عاملين ايه» بترد باقتراح دوا.
- «بنادول» بيختار منتج واحد من غير ما يسأل أنهي.
- «ايه الاعراض الجانبية لكونكور» بترد إن الدوا مش موجود.
- البدائل ممكن يظهر فيها نفس البراند بعبوة مختلفة. لازم قرار: تتجمع، ولا العبوة تتعرض بوضوح.
- أغلب الأسعار قديمة، فالتوفير غالباً مش هيتعرض.
- rate limit في الذاكرة، ومينفعش لأكتر من instance.

## 7) محتاج من تيم الباك
- [ ] مراجعة تغييرات العقد (قسم 4) وتحديث الـ PRD
- [ ] تحديد مكان المشروع في الريبو، وعلاقته بشغل الداتا
- [ ] Alembic migrations
- [ ] rate limit على الـ gateway أو Redis
- [ ] تأكيد رقم الطوارئ (`EMERGENCY_NUMBER`)
- [ ] قرار معالجة بيانات الأعراض: على السيرفر ولا في المتصفح (ADR-3)، ومعاه مراجعة قانونية

## 8) خطواتي الجاية (الشات بوت)
- [ ] إضافة إصلاحات الأمان وأول نسخة RAG (`rag.py`) من `README_chatbot.md`
- [ ] مسودات كروت معرفة لحوالي 10 مواد من مصادر مذكورة
- [ ] إصلاح مشاكل «عاملين ايه» و«بنادول»
- [ ] مجموعة اختبار أكبر للشات
- [ ] بحث دلالي (`bge-m3`)، وبعده LLM للصياغة بس
- [ ] مرحلة الأعراض بعد قايمة OTC ومراجعة صيدلي

## 9) التشغيل
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item ..\.env.example .env
python -m scripts.load_data --core ../data/raw/dawai_core.csv --excluded ../data/raw/dawai_excluded.csv --safety-dir ../data/safety
pytest
uvicorn app.main:app --reload
```
