# دليل قاعدة بيانات «دوائي» الموحّدة (`data/dawai.db`) وملف الـ RAG

هذا الدليل مخصّص لجميع فرق المشروع (**Backend / Frontend / AI & RAG / Data**) للعمل من **مصدر واحد موحّد (`Single Source of Truth`)** بدون أي تضارب أو قواعد بيانات قديمة.

> **تنبيه مهم:** تم إيقاف وأرشفة قاعدة `dwaprices.db` القديمة بعد دمج 100% من بياناتها مع أسعار 2026 وصور Cloudflare R2 وقواعد الأمان والتداخلات داخل **قاعدة البيانات الموحّدة الوحيدة `data/dawai.db`**.

- **إجمالي السجلات:** **`30,401` دواء ومنتج مصري** (`25,995` أساسي Core + `4,406` مستبعد)
- **صور Cloudflare R2 (`WebP`):** **`26,661` صورة** (`87.7%` من الكل — `89.7%` من الأدوية)
- **الباركود + دعم GS1 DataMatrix (QR العلب):** **`11,350` باركود**
- **قواعد الأمان السريرية (`PRELIMINARY`):** **`189` قاعدة** (`40` NTI + `77` Do-Not-Crush + `37` جدول/مستشفيات هيئة الدواء + `35` تحذير حمل)
- **التداخلات الدوائية (`PRELIMINARY`):** **`60` تداخلًا دوائيًا خطيرًا/ممنوعًا** (`CONTRAINDICATED` / `MAJOR`)

> **تنبيه سلامة طبية:** البيانات للبحث والمعلومات ومقارنة الأسعار وعرض البدائل الاسترشادية وفحص التداخلات الأولي فقط، ولا تُعد تشخيصًا أو وصفة طبية. جميع قواعد الأمان والتداخلات تحمل حالة `PRELIMINARY` حتى مراجعتها واعتمادها من صيدلي.

---

## 1) كيف تبدأ في ثانيتين؟

لا تحتاج تثبيت أي مكتبات خارجية لفك القاعدة (يعمل بـ Python 3.10+ القياسية فقط):

```powershell
python scripts/dwaprices/unpack_data.py --force
```

سيتم فورًا فك الملفين الموحّدين:
1. **`data/dawai.db`** (`~73 MB`) — قاعدة SQLite الموحّدة (`SCHEMA_VERSION = 2`) للباك اند والـ Tools والـ Chat.
2. **`data/processed/rag_documents.jsonl`** (`~52 MB`) — وثائق الـ RAG المولّدة مباشرة من `data/dawai.db` (ويمكن معاينة أول 50 وثيقة في `data/samples/rag_sample_50.jsonl`).

---

## 2) ما الفرق بين الملفين في معمارية Hybrid RAG؟

| الملف | متى تستخدمه؟ |
| :--- | :--- |
| **`data/processed/rag_documents.jsonl`** | لبناء الـ **Vector DB / Embeddings** (مثل Chroma / Qdrant / FAISS / pgvector) للإجابة على الأسئلة الدلالية والأعراض بالعامية والفصحى. |
| **`data/dawai.db`** | كـ **Deterministic SQL Tools** أو عبر FastAPI (`/api/v1/*`) للأسئلة التي تتطلب دقة 100%: السعر المحدّث 2026، المثائل Grade A (`equivalence_key`)، فحص التداخلات الدوائية (`drug_interactions`)، تحذيرات الأمان (`patient_safety_flags`)، الباركود/GS1، استبعاد مادة فعالة معينة (`drug_ingredients`)، والبحث النصي `FTS5` (`drugs_fts`). |

---

## 3) الجداول الموجودة داخل `data/dawai.db` (`SCHEMA_VERSION = 2`)

| الجدول | عدد الصفوف | الوظيفة |
| :--- | :---: | :--- |
| **`drugs_normalized`** | `30,401` | الجدول الرئيسي لكل الأدوية والمنتجات: الأسماء العربية/الإنجليزية الموحّدة، المادة الفعالة، التركيز، الشكل الصيدلي، `release_type`، `route`، `equivalence_key`، السعر 2026 + السعر القديم + `price_updated_at` + `price_stale`، حجم العبوة وسعر الوحدة، الباركود، `dispensing_status` (`CONTROLLED`/`HOSPITAL_ONLY`/`RX`/`OTC`)، `usage_ar`، `pharmacology_en`، `therapeutic_uses`، ورابط صورة R2 `image_url`. |
| **`drug_ingredients`** | علائقي | جدول `(drug_id, ingredient_key)` مفصول لكل مكون فعال لسرعة الفلترة والاستبعاد (مثل: أدوية برد بدون `pseudoephedrine` أو بدون `caffeine`). |
| **`drug_therapeutic_uses`** | علائقي | جدول `(drug_id, use_name)` يربط الأدوية بأكثر من 72 تصنيف استعمال عربي شائع. |
| **`patient_safety_flags`** | `189` | قواعد الأمان الثابتة (`NTI`، `DO_NOT_CRUSH`، `CONTROLLED`، `PREGNANCY_RISK`) بنصوص عربية وإنجليزية معتمدة (لا تُولّد بالذكاء الاصطناعي أبدًا). |
| **`drug_interactions`** | `60` | أزواج التداخلات الدوائية الخطيرة والممنوعة (`CONTRAINDICATED` / `MAJOR`) بين المواد الفعالة. |
| **`drugs_fts`** | `30,401` | فهرس SQLite **`FTS5`** (`unicode61`) للبحث النصي السريع بالعربي والإنجليزي ودواعي الاستعمال والفارماكولوجي. |
| **`dataset_meta`** | `1` | بيانات إصدار القاعدة وتاريخ التحديث والـ SHA-256 لمصادرها. |

---

## 4) أمثلة Python جاهزة للفريق (بدون مكتبات خارجية)

### مثال 1: بحث سريع باستخدام `drugs_fts` (FTS5)
```python
import sqlite3

conn = sqlite3.connect("file:data/dawai.db?mode=ro", uri=True)
conn.row_factory = sqlite3.Row

rows = conn.execute(
    """
    SELECT d.id, d.name_ar, d.name_en, d.price_egp, d.price_updated_at, d.dispensing_status
    FROM drugs_fts f
    JOIN drugs_normalized d ON d.id = f.drug_id
    WHERE drugs_fts MATCH 'augmentin'
    ORDER BY d.in_core DESC, bm25(drugs_fts)
    LIMIT 10
    """
).fetchall()

for r in rows:
    print(dict(r))
conn.close()
```

### مثال 2: جلب أرخص المثائل الدقيقة (`Grade A`) لنفس الدواء
```python
import sqlite3

conn = sqlite3.connect("file:data/dawai.db?mode=ro", uri=True)
conn.row_factory = sqlite3.Row

target = conn.execute(
    "SELECT id, name_en, equivalence_key, price_egp FROM drugs_normalized WHERE lower(name_en) LIKE 'concor 5 mg%' AND equivalence_key IS NOT NULL LIMIT 1"
).fetchone()

alts = conn.execute(
    """
    SELECT id, name_en, name_ar, price_egp, compare_price_egp, price_updated_at
    FROM drugs_normalized
    WHERE equivalence_key = ? AND id != ? AND in_core = 1 AND unavailable = 0
    ORDER BY price_missing ASC, compare_price_egp ASC
    LIMIT 10
    """,
    (target["equivalence_key"], target["id"]),
).fetchall()

for a in alts:
    print(dict(a))
conn.close()
```

### مثال 3: تحميل `rag_documents.jsonl` لبناء الـ Embeddings
```python
import json
from pathlib import Path

with Path("data/processed/rag_documents.jsonl").open(encoding="utf-8") as f:
    docs = [json.loads(line) for line in f]

print(f"إجمالي الوثائق الموحدة: {len(docs):,}")
print(docs[0]["metadata"])
```

---

## 5) كيف تعدّل البيانات أو تضيف أدوية جديدة؟
راجع الدليل المختصر في [`data/DATA_MANAGEMENT_GUIDE.md`](../../data/DATA_MANAGEMENT_GUIDE.md):
1. أضف أو عدّل أو احذف أي دواء فقط داخل `data/processed/manual_overrides.csv` (أو ملفات الأمان في `data/raw/*.csv`).
2. شغّل أمر إعادة البناء الموحد:
   ```powershell
   python scripts/dwaprices/rebuild_dawai_all.py
   ```
