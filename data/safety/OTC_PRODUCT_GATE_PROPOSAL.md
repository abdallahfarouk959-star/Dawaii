# مقترح ربط OTC على مستوى المنتج — بانتظار الموافقة

التاريخ: 2026-12-01. هذا مستند للمراجعة فقط؛ لم يُعدّل `backend/app/models.py` أو قاعدة التشغيل أو منطق الفرز لتفعيل الترشيحات.

## ما تم تجهيزه وتنفيذه

أنشئ `backend/scripts/load_otc.py` مع مدقق مستقل `otc_import_validation.py`. يعمل افتراضيًا في وضع القراءة فقط، ويقبل `--validate-only` و`--dry-run`. الخيار `--apply` يتوقف برسالة `BLOCKED_MODEL_APPROVAL` وكود خروج اثنين قبل فتح قاعدة قابلة للكتابة. لا يوجد `create_all` أو حذف أو إعادة بناء لقاعدة البيانات.

الكود المرفق في الطلب يحتاج هذا التعديل المعماري: `app.database` الحالي لا يصدّر `engine` أو `SessionLocal`، واتصالات التشغيل نفسها للقراءة فقط. كما أن `OtcProduct` و`OtcLink` غير موجودين في `app.models`. لذلك نسخ الكود حرفيًا لن يعمل، وإجبار الكتابة عبر محرك التشغيل سيخرق حماية المشروع. استيراد الأسماء غير الموجودة مؤجل، وجميع تحضيرات البيانات تعمل الآن دونها.

أمر التحقق، من مجلد `backend` وبالبيئة الجذرية فقط:

```powershell
& ..\.venv\Scripts\python.exe -B -m scripts.load_otc --validate-only
```

المدقق يعيد فحص ملفات المراجعة الحالية على `data/dawai.db` المعتمدة مباشرة، ولا يعتمد على العلامات المشتقة في CSV باعتبارها تصريحًا للتشغيل. وُثقت القرارات لكل صف في `data/safety/otc_load_validation.json` مع بصمات CSV والقاعدة قبل وبعد.

النتيجة الحالية:

| البند | العدد |
| --- | ---: |
| صفوف OTC المصدرية | 268 |
| صفوف المنتجات المراجعة والقابلة للنشر تقنيًا | 203 |
| ما يجتاز منها شاشة بيانات البالغين العامة | 87 |
| روابط المصدر | 259 |
| الروابط المراجعة المتطابقة بالكامل | 46 |
| الروابط التي تجتاز بيانات البالغين | 23 |
| ما يتبقى بعد أعلام جودة المنتج الحالي | 21 |
| منتجات مسموحة لترشيح أعراض حاليًا | **0** |

هذه الأعداد تقنية وليست مراجعة صيدلانية جديدة. يوجد منتجان مرتبطان ضمن الروابط الثلاثة والعشرين يحملان أعلام جودة قائمة في الكتالوج، فيُستبعدان من الترشيح المستقبلي حتى تُحسم. جميع الأعراض الجديدة والكروت ما زالت مسودات، وربط المنتجات لم يُعتمد بعد.

## قواعد التحقق الموجودة بالفعل

- وجود `reviewed_by` ومصدر وتاريخ مراجعة صالح غير مستقبلي، مع `verification_status=PHARMACIST_REVIEWED` في المنتج والرابط.
- `needs_review=False` ولا أسباب مراجعة معلقة. عند تكرار `otc_id`، يُختار الصف القانوني الوحيد المستوفي للشروط؛ الصف المكرر المعلَّم لا يحجب الأصل. تعدد الأصول المستوفية يمنع الهوية كلها.
- الرابط `STRONG` مع `strength_relation=EQUAL` و`form_relation=OK`، ولا يُنشأ أي ربط تقريبي جديد.
- المنتج الفعلي موجود مرة واحدة في الكتالوج، `in_core=True` و`product_type=MEDICINE`، وكل لقطة الاسم والمادة والتركيز والشكل ما زالت مطابقة.
- تطابق مجموعات مكونات المادة كاملة بعد توحيد Unicode والحروف والمسافات والترقيم فقط؛ لا fuzzy ولا إسقاط أملاح ولا مطابقة جزء من مركب.
- التركيز يُقرأ كاملًا بـ`Decimal` ثم يحوّل إلى كسور `Fraction` للمقارنة الدقيقة مع أبعاد المقام الصريح، دون تقريب نواتج القسمة الدورية. النسبة المئوية ذات الأساس غير المحدد لا تُحوّل إلى تركيز كتلي/حجمي ولا إلى نسبة ذات أساس مختلف.
- تطابق الشكل الدوائي تمامًا، وتوافق نوع الإطلاق وفق الخريطة المنشورة في المدقق. لا تحويل تلقائي من delayed release إلى immediate أو unspecified.
- لا تُزال أعلام `needs_review` أو `possible_duplicate` أو `unavailable` من الكتالوج؛ تُحفظ كأسباب استبعاد مستقلة.
- قبول البالغين العام يحتاج `adult_ok=True` و`pediatric_only=False` وعمرًا أدنى معلومًا صالحًا لا يزيد على ثمانية عشر عامًا. أي قيد عمر أقصى أو وزن أو جنس أو مدة أو «حسب النشرة» لم يُشفّر بعد يمنع المرور العام. هذه الشاشة لا تغني عن سؤال سن المستخدم أو بقية الفرز.

## تعديل models.py المقترح للموافقة — لم يُطبّق

يضاف `ForeignKey` إلى استيرادات SQLAlchemy الموجودة، ثم يُضاف الصنفان التاليان فقط بعد الاتفاق على الترحيل ونسخة المخطط. لا تتغير أعمدة `Drug` أو العلاقات الحالية. وجود أسماء الأصناف وحده لا يُنشئ الجداول في التشغيل.

```python
class OtcProduct(Base):
    __tablename__ = "otc_products"
    __table_args__ = (
        CheckConstraint("min_age_years IS NULL OR min_age_years >= 0", name="ck_otc_min_age"),
        CheckConstraint(
            "max_age_years IS NULL OR (max_age_years >= 0 AND "
            "(min_age_years IS NULL OR max_age_years >= min_age_years))",
            name="ck_otc_age_range",
        ),
        CheckConstraint("weight_min_kg IS NULL OR weight_min_kg > 0", name="ck_otc_min_weight"),
        CheckConstraint("max_duration_days IS NULL OR max_duration_days > 0", name="ck_otc_duration"),
        CheckConstraint(
            "verification_status IN ('PRELIMINARY','PHARMACIST_REVIEWED')",
            name="ck_otc_review_status",
        ),
        CheckConstraint(
            "verification_status != 'PHARMACIST_REVIEWED' OR "
            "(reviewed_by IS NOT NULL AND length(trim(reviewed_by)) > 0 "
            "AND reviewed_at IS NOT NULL)",
            name="ck_otc_review_metadata",
        ),
    )

    otc_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trade_name: Mapped[str] = mapped_column(String(300))
    ingredient_names: Mapped[str] = mapped_column(Text)
    form_group: Mapped[str] = mapped_column(String(40))
    release_hint: Mapped[str] = mapped_column(String(40))
    strength_raw: Mapped[str] = mapped_column(String(200))
    adult_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pediatric_only: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    min_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_age_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_min_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_duration_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sex_restriction: Mapped[str | None] = mapped_column(String(40), nullable=True)
    as_in_leaflet: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=True)
    review_reasons: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_of: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(30), default="PRELIMINARY")
    reviewed_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reviewed_at: Mapped[date | None] = mapped_column(Date, nullable=True)


class OtcLink(Base):
    __tablename__ = "otc_links"
    __table_args__ = (
        CheckConstraint("match_class = 'STRONG'", name="ck_otc_link_strong"),
        CheckConstraint("verification_status = 'PHARMACIST_REVIEWED'", name="ck_otc_link_reviewed"),
        CheckConstraint("length(trim(reviewed_by)) > 0", name="ck_otc_link_reviewer"),
    )

    otc_id: Mapped[str] = mapped_column(ForeignKey("otc_products.otc_id"), primary_key=True)
    # The stable CSV product_id is resolved to the actual integer Drug.id offline.
    product_id: Mapped[int] = mapped_column(ForeignKey("drugs_normalized.id"), primary_key=True)
    match_class: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(30))
    needs_review: Mapped[bool] = mapped_column(Boolean, default=True)
    review_reasons: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(200))
    reviewed_at: Mapped[date] = mapped_column(Date)
    # Hash only the product identity/form/strength/release fields used by validation.
    catalog_identity_sha256: Mapped[str] = mapped_column(String(64))
    validated_catalog_sha256: Mapped[str] = mapped_column(String(64))
```

ملاحظات الترحيل المقترح: مراجعة ما إذا كان `SCHEMA_VERSION` يحتاج زيادة وفق سياسة الفريق قبل التنفيذ، واختبار قاعدة fixture منفصلة. بعد الموافقة فقط، ينفذ سكريبت offline على نسخة مؤقتة من القاعدة بمحرك `make_write_engine`، وينشئ الجدولين الإضافيين المحددين فقط، مع تفعيل foreign keys. يُدخل الأصول القانونية المراجعة والروابط القوية المقبولة في transaction واحدة، ويتحقق من عددها وسلامة المفاتيح، ويحافظ على كل الجداول الموجودة وعلى قواعد الأمان. النشر النهائي ذري بعد النسخ الاحتياطي وفحص السلامة. لا يُعاد بناء الكتالوج من CSV. عند تكرار التحميل، تستخدم مفاتيح الجدولين المحددة للتحديث ولا يُعاد إنشاء الجداول المشتركة أو حذف الكتالوج.

## تعديل app/chat/triage المقترح للموافقة — لم يُفعّل

المشكلة الحالية أن ناتج `next_step` قائمة مواد، والبوابة القديمة قائمة مكونات OTC. هذا لا يكفي لإثبات أن اسمًا تجاريًا أو تركيزًا أو شكلًا بعينه مصرح به. المقترح يضيف طبقة منتجات بعد نجاح الفرز السريري وقبل تأليف الرد، مع قفل التنفيذ إلى أن توجد الجداول والمراجعات.

```python
# Proposed integration point; this is a review sketch, not executed code.
if answers.get("adult_18_or_over") != "yes":
    return HANDOFF("ADULT_AGE_NOT_CONFIRMED")
if any_required_fact_missing_or_unknown or not reviewed_triage_available:
    return HANDOFF("REVIEWED_TRIAGE_INCOMPLETE")

# Do not query by ingredient alone: join product -> approved link -> actual Drug.
rows = reviewed_product_links_for_eligible_rules(db, eligible_rule_ids)
rows = [row for row in rows if (
    row.product.reviewed_by.strip() and row.link.reviewed_by.strip()
    and row.product.reviewed_at and row.link.reviewed_at
    and row.product.verification_status == "PHARMACIST_REVIEWED"
    and row.link.verification_status == "PHARMACIST_REVIEWED"
    and row.product.needs_review is False and row.link.needs_review is False
    and row.product.adult_ok is True and row.product.pediatric_only is False
    and generic_adult_restrictions_are_fully_encoded(row.product)
    and row.link.match_class == "STRONG"
    and row.drug.in_core and row.drug.product_type == "MEDICINE"
    and not (row.drug.needs_review or row.drug.possible_duplicate or row.drug.unavailable)
    and current_identity_hash_matches(row)
    and symptom_form_route_release_and_duration_are_reviewed(row)
)]
if not rows:
    return HANDOFF("NO_APPROVED_PRODUCT_FOR_THIS_CONTEXT")
```

تحتاج مراجعة المالك قبل تغيير تدفق الفرز هذه النقاط: سؤال بالغ واضح، ترتيب استبعاد الخطر أولًا، هوية الشكل والطريق والاستخدام المناسب للعرض، قفل unknown، وتوثيق سبب الاستبعاد. لا يكفي `reviewed_by` وحده ولا مرور Age Gate وحده. لا يُحوّل اعتماد منتج إلى اعتماد وصفه لكل عرض أو لكل بالغ، ولا تُنسخ أسماء مراجعين إلى المحتوى الجديد.

## حدود الاعتماد المطلوب حسمها

المطلوب موافقة صريحة على الصنفين/الترحيل أعلاه وعلى نقطة دمج بوابة المنتج قبل أي تعديل في `models.py`. حتى ذلك الحين، السكريبت أداة تحقق قابلة للتشغيل، والبيانات مجهزة للتوصيل، لكن `--apply` وترشيح أعراض OTC يظلان مغلقين. لا تُعدّل القوائم المعتمدة ولا يُملأ whitelist المكونات لتجاوز هذا الحاجز.
