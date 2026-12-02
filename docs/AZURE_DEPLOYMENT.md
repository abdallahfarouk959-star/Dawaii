# رفع باك اند دوائي (Dawai) على Microsoft Azure — دليل الإنتاج

هذا الدليل يوثّق إعدادات التشغيل والرفع الاحترافي لباك اند **Dawai (FastAPI)** على **Azure App Service (Linux — Python 3.12)** مع جاهزية كاملة للتوسّع وربط خدمة قراءة الروشتة (`Vision API`) و**GitHub Actions**.

---

## 1. المعمارية الفعلية المنشأة على Azure (Azure for Students -> Production)

- **الرابط الحي للـ API:** `https://dawai-api.azurewebsites.net/api/v1`
- **فحص الحالة:** `https://dawai-api.azurewebsites.net/api/v1/health`
- **Resource Group:** `dawai-prod-rg` (المنطقة: `italynorth` — أقرب منطقة مسموحة لمصر).
- **App Service Plan:** `dawai-prod-plan` (`Linux` — `B1 Basic` — `1 vCPU` / `1.75 GB RAM` / `Always On` / `HTTP/2`).
- **Web App:** `dawai-api` — Runtime: **Python 3.12** (`PYTHON:3.12`).
  - *(مهم: `pillow==13.0.0` يتطلب Python ≥ 3.11، لذلك نستخدم Python 3.12 في الإنتاج وCI).*
- **قاعدة البيانات (`SQLite Read-Only`):**
  - يتم رفع الملف المضغوط `data/processed/dawai.db.gz` (`~24.5 MB`) ضمن حزمة الباك اند.
  - يقوم سكربت التشغيل `backend/startup.sh` بفك ضغط القاعدة ذريًا عند بدء التشغيل إلى `/tmp/dawai.db` (تخزين SSD محلي سريع داخل الحاوية بدل `/home` الشبكي البطيء) مع صلاحيات `0444`، ويفتحها FastAPI في وضع القراءة فقط (`mode=ro` + `PRAGMA query_only=ON`).
- **الأمان في الإنتاج:**
  - `DAWAI_ENV=production` يغلق `/docs` و`/openapi.json` تلقائيًا ويفعّل `HSTS`.
  - `HTTPS Only = true`، `Minimum TLS = 1.2`، `FTPS = Disabled`، `ARR Affinity = Disabled`.
  - تشغيل `uvicorn` بـ `--no-access-log --no-server-header` لمنع تسجيل استعلامات البحث (`?q=`) في اللوج.

---

## 2. متغيرات البيئة في الإنتاج (Azure App Settings)

| المتغير | القيمة الموصى بها | الملاحظة |
| --- | --- | --- |
| `DAWAI_ENV` | `production` | يفعّل فحوصات الأمان الصارمة و`HSTS` ويغلق Swagger. |
| `DAWAI_DATABASE_URL` | `sqlite:////tmp/dawai.db` | القاعدة السريعة المحلية (تُستبدل برابط Azure PostgreSQL مستقبلاً عند التوسّع). |
| `DAWAI_CORS_ORIGINS` | `https://dawai-ivory.vercel.app` | **بدون `/` في النهاية**؛ يمكن إضافة دومينات `https://` أخرى مفصولة بفاصلة. |
| `DAWAI_API_PREFIX` | `/api/v1` | ثابت. |
| `DAWAI_EXPOSE_IMAGE_URLS` | `true` | تفعيل روابط صور الأدوية من Cloudflare R2. |
| `DAWAI_ALLOWED_IMAGE_HOSTS` | `pub-843223ddc562452ba36cfb7886363622.r2.dev` | دومين الصور المسموح فقط. |
| `DAWAI_RATE_LIMIT_PER_MINUTE` | `300` | مناسب لتعدد المستخدمين خلف Azure Reverse Proxy. |
| `DAWAI_RATE_LIMIT_EXPENSIVE_PER_MINUTE` | `20` | حد مسار قراءة الروشتة/الشات لكل دقيقة. |
| `DAWAI_LOG_LEVEL` | `INFO` | مستوى التسجيل في الإنتاج. |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | يفعّل Oryx لتثبيت `requirements.txt` على Linux Python 3.12. |
| `WEBSITES_PORT` | `8000` | البورت الذي يستمع عليه Uvicorn. |

---

## 3. إضافة إعدادات الـ Vision API لاحقًا (بدون إعادة رفع الكود)

عندما يصبح سيرفر قراءة الروشتة (`Qwen3-VL`) جاهزًا، أضف المتغيرين التاليين فقط من Azure Portal أو عبر الأمر:

```powershell
az webapp config appsettings set `
  --resource-group dawai-prod-rg `
  --name dawai-api `
  --settings `
    DAWAI_VISION_API_URL="https://<your-vision-worker-url>" `
    DAWAI_VISION_API_TOKEN="<your-secret-token>"
```

سيعيد Azure App Service تشغيل الباك اند تلقائيًا ويبدأ مسار `POST /api/v1/rx/extract` في العمل فورًا.

---

## 4. ربط الفرونت اند (Vercel)

في إعدادات مشروع Vercel (`https://dawai-ivory.vercel.app`) -> **Settings -> Environment Variables**:

```text
VITE_API_BASE_URL=https://dawai-api.azurewebsites.net/api/v1
```

ثم اعمل **Redeploy** على Vercel ليأخذ المتغير الجديد.

---

## 5. التحديث والرفع التلقائي عبر GitHub Actions (CI/CD على برانش `dev`)

تم تجهيز `.github/workflows/deploy-backend-azure.yml` ليعمل تلقائيًا عند أي `push` أو Merge إلى برانش **`dev`** يمس ملفات `backend/**` أو `data/processed/dawai.db.gz`:
1. من **Azure Portal -> `dawai-api` -> Overview -> Download publish profile** (أو عبر `az webapp deployment list-publishing-profiles -g dawai-prod-rg -n dawai-api --xml`).
2. في مستودع GitHub -> **Settings -> Secrets and variables -> Actions -> New repository secret**:
   - أضف **Secret واحد فقط** باسم `AZURE_WEBAPP_PUBLISH_PROFILE` وقيمته محتوى ملف الـ Publish Profile.
   - *(اسم التطبيق مضبوط افتراضيًا على `dawai-api`، ويمكن تغييره اختياريًا عبر Repository Variable باسم `AZURE_WEBAPP_NAME`).*

---

## 6. التبديل بين الخطة المجانية (`F1`) وخطة الإنتاج (`B1`) لتوفير رصيد الطلاب

> مهم: إيقاف التطبيق (`az webapp stop`) لا يوقف رسوم خطة `B1`. لتصفير التكلفة مؤقتًا عند التوقف عن الشغل، حوّل الخطة إلى `F1` المجانية (يجب إغلاق `Always On` أولاً ثم التحويل)، وعند العودة للعرض/الإنتاج ارجع إلى `B1`.

استخدم السكربت الجاهز `scripts/azure_plan_mode.ps1`:

```powershell
# تحويل للخطة المجانية ($0)
.\scripts\azure_plan_mode.ps1 -Mode free

# الرجوع لخطة الإنتاج B1 مع تفعيل Always On
.\scripts\azure_plan_mode.ps1 -Mode prod
```

أو بالأوامر المباشرة:

```powershell
# إلى المجانية (F1)
az webapp config set -g dawai-prod-rg -n dawai-api --always-on false
az appservice plan update -g dawai-prod-rg -n dawai-prod-plan --sku F1

# الرجوع للإنتاج (B1)
az appservice plan update -g dawai-prod-rg -n dawai-prod-plan --sku B1
az webapp config set -g dawai-prod-rg -n dawai-api --always-on true
```

---

## 7. خطة التوسّع المستقبلية (Production Scale-Up)

- **دومين مخصص (`api.yourdomain.com`):** أضف Custom Domain + App Service Managed Certificate مجانًا، ثم أضف الدومين الجديد في Vercel.
- **تعدد الـ Instances:** عند الحاجة لأكثر من Instance، انقل البيانات إلى **Azure Database for PostgreSQL Flexible Server** بصلاحية `SELECT` فقط وحدّث `DAWAI_DATABASE_URL=postgresql+psycopg://...` (سكربت `startup.sh` يتعرف على PostgreSQL تلقائيًا)، وفعّل Rate Limiting عبر **Azure Front Door / WAF** أو **Azure API Management**.
- **التشغيل عبر Containers:** ملف `Dockerfile` في جذر المشروع جاهز لبناء حاوية إنتاج غير-root (`python:3.12-slim`) لـ **Azure Container Apps** أو **Web App for Containers**.
