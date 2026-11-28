# شرح بيانات الأدوية المصرية (DwaPrices) وطريقة استخدامها في الموديل والـ RAG

هذا الدليل مخصّص لفريق الـ **AI / RAG** وفريق الـ **Backend** لفهم البيانات الجاهزة على برانش `dev` والتعامل معها فورًا بدون أي خطوات معقدة.

- **المصدر:** `dwaprices.com` (تاريخ السحب: `2026-11-28`)
- **الحجم الإجمالي للداتا الحقيقية:** **`27,819` دواء مصري** (بعد تنظيف وتصفية `6,181` سجلًا فارغًا/محجوزًا، بنسبة أخطاء سحب `0%`).

> **تنبيه سلامة طبية:** البيانات للبحث والمعلومات ومقارنة الأسعار وعرض البدائل والمثائل الاسترشادية فقط، ولا تُعد تشخيصًا أو وصفة طبية. يجب ربطها لاحقًا بقواعد `data/raw/nti_substances.csv` و`data/raw/ismp_do_not_crush.csv` المعتمدة من فريق Clinical Safety.

---

## 1) كيف تبدأ في 10 ثوانٍ؟

لا تحتاج لتثبيت أي مكتبات خارجية لفك الضغط أو الاستعلام من قاعدة البيانات (تعمل بـ Python 3.10+ القياسية فقط):

```bash
git clone -b dev https://github.com/abdallahfarouk959-star/Dawaii.git
cd Dawaii
python scripts/dwaprices/unpack_data.py
```

بعد تشغيل الأمر سيظهر لك داخل مجلد `data/processed/` الملفان الأساسيان جاهزين للعمل:
1. **`data/processed/dwaprices.db`** (`76 MB`) — قاعدة بيانات SQLite شاملة لكل الجداول والعلاقات وفهرس البحث النصي `FTS5`.
2. **`data/processed/rag_documents.jsonl`** (`59 MB`) — ملف نصوص جاهز مباشرة للـ Embeddings وبناء الـ Vector Store.

*(ويمكن معاينة عينة من أول 50 دواء مباشرة على GitHub بدون تحميل في `data/samples/rag_sample_50.jsonl`).*

---

## 2) ما الفرق بين الملفين؟ وأيهما نستخدمه في الموديل؟

أفضل معمارية للبيانات الطبية هي **Hybrid RAG (دمج SQL + Vector Search)** وليس Vector Search فقط، لأن البحث الدلالي وحده قد يخلط بين الأسعار أو التركيزات أو الأشكال الصيدلية:

| الملف | متى تستخدمه؟ |
| :--- | :--- |
| **`rag_documents.jsonl`** | لبناء الـ **Vector DB / Embeddings** (مثل Chroma أو Qdrant أو FAISS أو pgvector) للإجابة على الأسئلة الدلالية أو بالعامية والأعراض (مثال: *"عايز حاجة لاحتقان الأنف والجيوب الأنفية"* أو *"كريمات لحب الشباب"*). |
| **`dwaprices.db`** | كـ **Tools / استعلامات دقيقة** للأسئلة التي تحتاج دقة 100%: السعر الحالي، أرخص مثيل بنفس المادة الفعالة، بدائل نفس الشكل الصيدلي، استبعاد مكون معين (مثل أدوية برد بدون سودوإيفيدرين لمرضى الضغط)، والبحث النصي السريع بالعربي والإنجليزي (`FTS5`). |

---

## 3) شرح الجداول والأعمدة داخل `dwaprices.db`

### أ) جدول `medicines` (الجدول الرئيسي — 27,819 دواء بحالة `status = 'ok'`)
| العمود | الشرح | نسبة الامتلاء |
| :--- | :--- | :---: |
| `id` | رقم الدواء الفريد (نفس رقم `med.php?id=...` على الموقع) | 100% |
| `arabic_name` / `arabic_name_norm` | الاسم بالعربي + نسخة موحّدة للبحث (`أ/إ/آ→ا`، `ة→ه`، `ى→ي` بدون تشكيل) | 100% |
| `trade_name` | الاسم التجاري بالإنجليزي (يشمل التركيز والعبوة غالبًا) | 100% |
| `scientific_name` | المادة الفعالة كما وردت في الموقع | 89.4% |
| `canonical_active` | **المادة الفعالة الموحّدة** (تم توحيد المرادفات مثل `paracetamol(acetaminophen)` → `paracetamol` وترتيب المكونات أبجديًا للربط الدقيق بين المثائل) — `9,206` تركيبة فريدة | 89.4% |
| `category` / `category_norm` | التصنيف الدوائي (مثل `Cold products`, `Anti-acne`) — `2,866` تصنيفًا | 95.0% |
| `dosage_form` | الشكل الصيدلي المستخرج (`tablet`, `capsule`, `syrup`, `cream`, `gel`, `ampoule`, `vial`, `drops`, `sachet`, `spray`, ...) | 92.7% |
| `company` | الشركة المنتجة — `5,559` شركة | 98.0% |
| `new_price` / `new_price_num` | السعر الحالي بالجنيه المصري (نص + رقم `REAL` للترتيب والفلترة) | 100% *(فلتر `> 0` لاستبعاد 127 دواء بسعر 0)* |
| `old_price` / `unit_price` | السعر القديم + سعر الوحدة/الشريط | 100% |
| `price_updated_at` | تاريخ آخر تحديث للسعر (مهم عرضه في إجابة الموديل) | 91.5% |
| `units_major` / `units_minor` | عدد الوحدات الكبرى والصغرى في العلبة | 100% |
| `volume` / `concentration` / `barcode` | الحجم، التركيز، والباركود الدولي (عند توفره) | 38%–61% |
| `uses` / `uses_enriched` / `uses_source` | دواعي الاستعمال بالعربي: `uses` الأصلي (`30.2%`) و`uses_enriched` بعد إثراء الأدوية الناقصة من مثائل نفس المادة الفعالة (`63.2%` = `17,590` دواء) مع حقل `uses_source` (`direct` أو `inherited`) | 63.2% |
| `pharmacology` / `pharmacology_enriched` / `pharmacology_source` | الوصف الدوائي بالإنجليزي: الأصلي (`49.3%`) والمُثرى (`71.4%` = `19,851` دواء) | 71.4% |
| `image_url` / `url` / `similars_url` | رابط صورة الدواء، رابط صفحته، ورابط البدائل على الموقع | 100% |

### ب) جداول العلاقات والبحث السريع
- **`active_ingredients` (9,238 مكونًا) + `medicine_ingredients`:** جدول مفصول لكل مكون فعّال على حدة — يتيح استعلامات مثل *"أدوية تحتوي على باراسيتامول ولا تحتوي على سودوإيفيدرين"*.
- **`therapeutic_uses` (72 تصنيفًا) + `medicine_uses` (5,634 رابطًا):** تصنيفات الاستعمالات العربية الشائعة من صفحات `ause.php` (مثل: *البرد، الكحة، حب الشباب، القولون، الضغط، السكر، الفيتامينات...*).
- **`medicines_fts` (SQLite FTS5):** فهرس بحث نصي كامل (`BM25`) على الأسماء العربية الموحّدة والإنجليزية والمادة الفعالة والتصنيف والشركة ودواعي الاستعمال والفارماكولوجي.

### ج) الـ SQL Views الجاهزة للبدائل والمثائل (تعمل بسطر استعلام واحد)
1. **`v_similars` (المثائل):** تربط كل دواء بجميع الأدوية التي لها **نفس المادة الفعالة الموحّدة (`canonical_active`)** مع حقل `same_dosage_form` (`1` إذا كان نفس الشكل الصيدلي، `0` غير ذلك) وحقل `price_diff` (فرق السعر).
2. **`v_alternatives` (البدائل العلاجية):** تربط كل دواء بالأدوية التي في **نفس التصنيف الدوائي** (`category_norm`) لكن **بمادة فعالة مختلفة**.
3. **`v_use_alternatives` (بدائل نفس الاستعمال):** تربط الأدوية المشتركة في نفس تصنيف `ause.php` العربي.

---

## 4) شرح هيكل ملف `rag_documents.jsonl`

كل سطر في الملف عبارة عن JSON مستقل يمثل دواءً واحدًا (Chunk نظيف ومكتمل بدون تقطيع عشوائي):

```json
{
  "id": "med_1",
  "text": "الدواء: ون تو ثري شراب 120 مل | Trade Name: 1 2 3 (one two three) syrup 120 ml (ID: 1)\nالمادة الفعالة (Active Ingredient): Chlorpheniramine+paracetamol+pseudoephedrine | Canonical: chlorpheniramine+paracetamol+pseudoephedrine\nالتصنيف (Category): Cold products | الشكل الصيدلي (Dosage Form): syrup | الشركة (Company): Hikma pharma\nالسعر الحالي: 40.00 ج.م (سعر الوحدة: 40.00 ج.م | السعر القديم: 32.00 ج.م | آخر تحديث: 2026-10-14)\nتصنيفات الاستعمال الشائعة: البرد\nدواعي الاستعمال: ...\nPharmacology: ...\nأقرب المثائل بنفس المادة الفعالة (18 إجمالي): ...",
  "metadata": {
    "med_id": 1,
    "arabic_name": "ون تو ثري شراب 120 مل",
    "trade_name": "1 2 3 (one two three) syrup 120 ml",
    "canonical_active": "chlorpheniramine+paracetamol+pseudoephedrine",
    "ingredients": ["chlorpheniramine", "paracetamol", "pseudoephedrine"],
    "category": "Cold products",
    "dosage_form": "syrup",
    "company": "Hikma pharma",
    "price": 40.0,
    "price_updated_at": "2026-10-14",
    "ause_categories": ["البرد"],
    "similars_count": 18,
    "alternatives_count": 201,
    "uses_source": "direct",
    "pharmacology_source": "direct",
    "url": "https://dwaprices.com/med.php?id=1"
  }
}
```

---

## 5) أمثلة Python جاهزة للتيم

### مثال 1: تحميل `rag_documents.jsonl` لبناء الـ Embeddings
*(يُفضّل استخدام نموذج Embeddings يدعم العربي والإنجليزي معًا مثل `BAAI/bge-m3` أو `text-embedding-3-small` أو `gemini-embedding-001`)*:

```python
import json
from pathlib import Path

docs = []
with Path("data/processed/rag_documents.jsonl").open(encoding="utf-8") as f:
    for line in f:
        docs.append(json.loads(line))

print(f"إجمالي الوثائق: {len(docs):,}")
print(docs[0]["text"])
```

### مثال 2: جلب أرخص المثائل بنفس المادة الفعالة والشكل الصيدلي (Tool للـ LLM)
```python
import sqlite3

conn = sqlite3.connect("data/processed/dwaprices.db")
conn.row_factory = sqlite3.Row

similars = conn.execute(
    """
    SELECT similar_med_id, similar_arabic_name, similar_trade_name,
           similar_company, similar_dosage_form, similar_price, same_dosage_form
    FROM v_similars
    WHERE med_id = ? AND similar_price > 0
    ORDER BY same_dosage_form DESC, similar_price ASC
    LIMIT 10
    """,
    (1,),
).fetchall()

for row in similars:
    print(dict(row))
```

### مثال 3: البحث النصي السريع بـ `FTS5` (بالعربي أو الإنجليزي)
```python
import re, sqlite3

def normalize_arabic(text: str) -> str:
    text = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text)
    text = re.sub(r"[أإآٱ]", "ا", text)
    return text.replace("ة", "ه").replace("ى", "ي").strip()

conn = sqlite3.connect("data/processed/dwaprices.db")
q = " AND ".join(f'"{w}"' for w in normalize_arabic("احتقان الأنف والجيوب الأنفية").split())

rows = conn.execute(
    """
    SELECT m.id, m.arabic_name, m.trade_name, m.new_price, m.canonical_active
    FROM medicines_fts
    JOIN medicines m ON m.id = medicines_fts.med_id
    WHERE medicines_fts MATCH ? AND m.status = 'ok'
    ORDER BY bm25(medicines_fts) ASC
    LIMIT 5
    """,
    (q,),
).fetchall()

for r in rows:
    print(r)
```

### مثال 4: فلترة بالمكونات (يحتوي على مادة ويستبعد مادة أخرى)
```python
import sqlite3

conn = sqlite3.connect("data/processed/dwaprices.db")
rows = conn.execute(
    """
    SELECT m.id, m.arabic_name, m.new_price_num, m.canonical_active
    FROM medicines m
    JOIN medicine_ingredients mi ON mi.med_id = m.id
    JOIN active_ingredients ai ON ai.ingredient_id = mi.ingredient_id
    WHERE m.status = 'ok'
      AND ai.name = 'paracetamol'
      AND m.dosage_form = 'syrup'
      AND m.new_price_num > 0 AND m.new_price_num <= 50
      AND m.id NOT IN (
          SELECT mi2.med_id FROM medicine_ingredients mi2
          JOIN active_ingredients ai2 ON ai2.ingredient_id = mi2.ingredient_id
          WHERE ai2.name = 'pseudoephedrine'
      )
    ORDER BY m.new_price_num ASC
    LIMIT 10
    """
).fetchall()

for r in rows:
    print(r)
```
