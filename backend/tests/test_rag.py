import json
from pathlib import Path

import pytest
import yaml

from app.chat.composer import build_answer
from app.chat.verifier import Fact
from app.rag.cards import load_cards
from app.rag.embedder import HashingEmbedder
from app.rag.llm import LLMComposer
from app.rag.policy import lint_text
from app.rag.retriever import HybridRetriever
from app.rag.service import NOT_AVAILABLE, detect_section, rag_facts
from app.rag.store import SqliteStore
from tests.conftest import CARDS

GOLDEN = yaml.safe_load((Path(__file__).parent / "fixtures" / "rag" / "golden.yaml").read_text(encoding="utf-8"))


# ---------- content policy and card loading ----------
@pytest.mark.parametrize("text", [
    "ياخد المريض 500 mg مرتين في اليوم", "take 2 tablets twice daily", "every 8 hours",
    "جرعة 5 مل كل 6 ساعات", "ثلاث مرات في اليوم", "1-2 tablets", "10 مجم",
])
def test_lint_flags_dose_like_text(text):
    assert lint_text(text)


@pytest.mark.parametrize("text", [
    "يفضل ابتلاع القرص كامل مع الماء", "غثيان خفيف في بعض الحالات", "اسأل الصيدلي قبل الاستخدام",
])
def test_lint_passes_plain_text(text):
    assert lint_text(text) == []


def test_only_reviewed_valid_cards_are_indexed():
    res = load_cards(CARDS)
    assert {c.ingredient_key for c in res.chunks} == {"ingredient_x", "ingredient_y"}
    assert "unreviewed_z.md" in res.skipped_unreviewed
    assert any("dose-like" in e and "bad_dose" in e for e in res.errors)
    assert any("Dosage" in e and "forbidden" in e for e in res.errors)
    assert not any(c.ingredient_key in {"ingredient_dose", "ingredient_heading"} for c in res.chunks)


def test_one_bad_paragraph_invalidates_the_whole_card():
    res = load_cards(CARDS)
    assert not [c for c in res.chunks if c.ingredient_key == "ingredient_dose"]  # even its clean section


def test_allow_unreviewed_marks_chunks():
    res = load_cards(CARDS, allow_unreviewed=True)
    z = [c for c in res.chunks if c.ingredient_key == "ingredient_z"]
    assert z and z[0].reviewed_by == "UNREVIEWED"


def test_empty_or_missing_dir_is_fine(tmp_path):
    assert load_cards(tmp_path / "nope").chunks == []


# ---------- retrieval ----------
def test_golden_set_recall_and_mrr(retriever):
    ranks = []
    for q in GOLDEN["queries"]:
        hits = retriever.retrieve(q["query"], [q["ingredient"]])
        ids = [h.id for h in hits]
        ranks.append(next((1 / (i + 1) for i, h in enumerate(ids) if h in q["expect"]), 0.0))
    assert all(r > 0 for r in ranks), ranks              # recall@k == 1.0 on the golden set
    assert sum(ranks) / len(ranks) >= 0.9                 # MRR


def test_no_answer_queries_return_nothing(retriever):
    for q in GOLDEN["no_answer"]:
        assert retriever.retrieve(q["query"], [q["ingredient"]]) == [], q


def test_retrieval_is_scoped_to_the_drug_ingredient(retriever):
    # y's content searched under x's scope must never leak y's text
    for hit in retriever.retrieve("رشح وسعال", ["ingredient_x"]):
        assert hit.ingredient_key == "ingredient_x"
    assert retriever.retrieve("رشح وسعال", []) == []                    # no scope -> nothing
    assert retriever.retrieve("رشح وسعال", ["ingredient_nope"]) == []   # no card -> nothing


def test_section_chunks_are_deterministic_and_scoped(retriever):
    hits = retriever.section_chunks(["ingredient_x"], ["side_effects"])
    assert [h.id for h in hits] == ["ingredient_x:side_effects:0", "ingredient_x:side_effects:1"]
    assert retriever.section_chunks(["ingredient_y"], ["ask_first"]) == []


def test_store_rejects_nothing_and_counts(retriever):
    assert retriever.store.count() == 8 and retriever.store.ingredients() == {"ingredient_x", "ingredient_y"}


def test_hash_embedder_is_deterministic_and_normalized():
    e = HashingEmbedder()
    a, b = e.embed(["صداع بسيط"]), e.embed(["صداع بسيط"])
    assert (a == b).all() and abs(float((a[0] ** 2).sum()) - 1.0) < 1e-5


# ---------- facts and sub-intents ----------
@pytest.mark.parametrize("text,section", [
    ("ايه الاعراض الجانبية", "side_effects"), ("أضرار الدواء", "side_effects"),
    ("الاضرار الجانبية", "side_effects"), ("what are the side effects", "side_effects"),
    ("بيستخدم في ايه", "uses"), ("what is it used for", "uses"),
    ("ينفع مع الاكل", "general_instructions"), ("مين لازم يسأل الصيدلي", "ask_first"),
    ("سعره كام", None),
])
def test_detect_section(text, section):
    assert detect_section(text) == section


def test_rag_facts_carry_sources_and_unavailable_is_empty(retriever):
    res = rag_facts(retriever, ["ingredient_x"], "", "side_effects")
    assert res.found and len(res.facts) == 2 and res.sources[0].reviewed_by == "test"
    assert rag_facts(retriever, ["ingredient_nope"], "", "uses").found is False
    assert rag_facts(None, ["ingredient_x"], "", "uses").found is False


# ---------- LLM composer is verified, never trusted ----------
class FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply

    def complete(self, system: str, user: str) -> str:
        assert "every supplied fact ID" in system and "ingredient" not in user.lower().replace("ingredient_x", "")
        return self.reply


FACTS = [Fact("f1", "الاستخدام: مادة تجريبية لتخفيف صداع بسيط."), Fact("f2", "الأعراض: غثيان خفيف.")]


def test_llm_composition_used_when_grounded():
    good = json.dumps({"fact_ids": ["f2", "f1"]}, ensure_ascii=False)
    assert build_answer(FACTS, LLMComposer(FakeLLM(good))) == "\n".join(f.text for f in reversed(FACTS))


def test_llm_code_fence_falls_back_without_dropping_facts():
    reply = '```json\n{"sentences":[{"text":"غثيان خفيف.","fact_ids":["f2"]}]}\n```'
    assert build_answer(FACTS, LLMComposer(FakeLLM(reply))) == "\n".join(f.text for f in FACTS)


@pytest.mark.parametrize("reply", [
    json.dumps({"sentences": [{"text": "الجرعة 500 mg.", "fact_ids": ["f1"]}]}),     # invented number
    json.dumps({"sentences": [{"text": "Brufen بيعالج ده.", "fact_ids": ["f1"]}]}),  # invented name
    json.dumps({"sentences": [{"text": "كلام بدون مصدر.", "fact_ids": []}]}),         # no citation
    json.dumps({"sentences": [{"text": "كلام.", "fact_ids": ["nope"]}]}),             # unknown fact
    "not json at all", json.dumps({"sentences": []}),
    json.dumps({"sentences": [{"text": "آمن تمامًا؛ ابدأ الدواء من نفسك.", "fact_ids": ["f1"]}]}),
    json.dumps({"fact_ids": ["f1"]}),  # a model must not drop the other approved fact
])
def test_bad_llm_output_falls_back_to_the_facts(reply):
    assert build_answer(FACTS, LLMComposer(FakeLLM(reply))) == "\n".join(f.text for f in FACTS)


# ---------- chat integration ----------
def chat(client, message):
    r = client.post("/api/v1/chat", json={"message": message})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_chat_answers_specific_questions_from_cards_with_sources(client):
    uses = chat(client, "TestDrugX 500 بيستخدم في ايه")
    assert "تخفيف صداع تجريبي" in uses["answer"] and uses["sources"][0]["name"] == "TEST FIXTURE"
    assert "السعر" not in uses["answer"]  # a specific question gets a specific answer
    side = chat(client, "TestDrugX 500 الاعراض الجانبية")
    assert "غثيان خفيف" in side["answer"] and "طفح جلدي نادر" in side["answer"]
    food = chat(client, "TestDrugX 500 ينفع مع الاكل")
    assert "ابتلاع القرص" in food["answer"]


def test_chat_never_guesses_when_there_is_no_card(client):
    r = chat(client, "BrandA 500 الاعراض الجانبية")  # paracetamol has no card
    assert NOT_AVAILABLE in r["answer"] and r["sources"] == []


def test_dose_questions_still_refused_before_rag(client):
    r = chat(client, "TestDrugX 500 كام حباية")
    assert r["refused"] and r["refusal_reason"] == "DOSE" and r["sources"] == []


def test_chat_works_without_retriever(client):
    client.app.state.retriever = None
    r = chat(client, "TestDrugX 500 الاعراض الجانبية")
    assert NOT_AVAILABLE in r["answer"]


def test_plain_drug_question_gets_the_full_sheet(client):
    r = chat(client, "سعر BrandA 500")  # no specific section asked -> the full drug sheet
    assert "السعر 32 جنيه" in r["answer"] and "المادة الفعالة: paracetamol" in r["answer"]


def test_hybrid_retriever_requires_matching_embedder_dim():
    s = SqliteStore(":memory:")
    s.reset("hash-1024", 1024)
    assert s.meta("embedder") == "hash-1024" and isinstance(HybridRetriever(s, HashingEmbedder()), HybridRetriever)


def test_startup_guards_for_the_index(tmp_path):
    from app.config import Settings
    from app.main import build_retriever

    path = tmp_path / "r.db"
    store = SqliteStore(path)
    store.reset("some-other-embedder", 8)
    assert build_retriever(Settings(_env_file=None, rag_db_path=str(path), rag_embedder="hash")) is None  # mismatch
    store.reset("hash-1024", 1024)
    store.conn.execute("INSERT OR REPLACE INTO meta VALUES ('has_unreviewed', '1')")
    store.conn.commit()
    with pytest.raises(RuntimeError):
        build_retriever(Settings(_env_file=None, rag_db_path=str(path), rag_embedder="hash", env="production"))
    assert build_retriever(Settings(_env_file=None, rag_db_path=str(tmp_path / "missing.db"))) is None
