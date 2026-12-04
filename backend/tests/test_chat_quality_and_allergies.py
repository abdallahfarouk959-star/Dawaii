"""Regression tests for Egyptian colloquial chat quality, interactions, and allergy families."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.chat.allergy_families import find_allergy_conflict
from app.chat.intents import Intent, classify, extract_interaction_pair, is_english_query, is_greeting
from app.chat.language import canonical_catalog_query, catalog_query_variants, colloquial_drug_query
from app.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]
LIVE_DB = ROOT / "data/dawai.db"
LIVE_RAG_DB = ROOT / "backend/rag.db"


@pytest.fixture(scope="module")
def upgraded_live_client():
    if not LIVE_DB.exists():
        pytest.skip("Offline catalog data/dawai.db is not available.")
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{LIVE_DB.as_posix()}",
        rag_db_path=str(LIVE_RAG_DB),
        llm_enabled=False,
        rate_limit_per_minute=100,
        rate_limit_expensive_per_minute=100,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield client


def _ask(client: TestClient, message: str, account_context: dict | None = None) -> dict:
    payload: dict = {"message": message}
    if account_context is not None:
        payload["account_context"] = account_context
    res = client.post("/api/v1/chat", json=payload)
    assert res.status_code == 200, res.text
    return res.json()["data"]


def test_allergy_family_cross_reactivity_matches_egyptian_brands_and_ingredients():
    assert find_allergy_conflict(
        ["البنسلين"],
        name_en="augmentin 1 gm 14 f.c. tabs",
        active_ingredients=["amoxicillin", "clavulanic acid"],
    ) is not None
    assert find_allergy_conflict(
        ["Penicillin"],
        name_en="hibiotic 1g",
        active_ingredients=["amoxicillin", "clavulanate"],
    ) is not None
    assert find_allergy_conflict(
        ["حساسية الفول (G6PD)"],
        name_en="ciprofar 500 mg",
        active_ingredients=["ciprofloxacin"],
    ) is not None
    assert find_allergy_conflict(
        ["الأسبرين والمسكنات"],
        name_en="cataflam 50 mg",
        active_ingredients=["diclofenac potassium"],
    ) is not None
    # Paracetamol must NOT false-positive on Penicillin allergy even if leaflet mentions penicillin
    assert find_allergy_conflict(
        ["البنسلين"],
        name_en="panadol advance 500 mg",
        active_ingredients=["paracetamol"],
        extra_searchable="بديل آمن لمرضى حساسية البنسلين",
    ) is None


def test_greetings_and_english_detection():
    assert is_greeting("ازيك يا دوائي")
    assert is_greeting("السلام عليكم")
    assert is_greeting("Hello!")
    assert not is_greeting("اهلا يا دكتور سعر بنادول كام")
    assert is_english_query("What is Augmentin 1g used for?")
    assert is_english_query("Panadol Extra price and cheaper alternative")
    assert not is_english_query("panadol extra")
    assert not is_english_query("سعر panadol extra")


def test_interaction_pair_extraction():
    assert extract_interaction_pair("هل في تداخل بين كونكور وبروفين؟") == ("كونكور", "بروفين")
    assert extract_interaction_pair("interaction between warfarin and aspirin") == ("warfarin", "aspirin")
    assert classify("هل في تداخل بين كونكور وبروفين؟") == Intent.INTERACTION_CHECK


def test_unit_and_alias_normalization():
    q = canonical_catalog_query(colloquial_drug_query("سعر اوجمنتين 1 جم كام؟"))
    assert "اوجمنتين 1جم" in catalog_query_variants(q)
    assert canonical_catalog_query(colloquial_drug_query("عاوز بديل كنجستال للبرد")) == "كونجستال"


def test_live_greeting_never_fuzzy_matches_random_drug(upgraded_live_client):
    for msg in ("ازيك يا دوائي", "اخبارك اي"):
        data = _ask(upgraded_live_client, msg)
        assert data["intent"] == "GREETING"
        assert data["drug_ids"] == []

    for meta in ("متبقاش حافظ", "طيب انت نموذج اي", "انت مين ومين عاملك", "مين اللي عملك", "انت شغال باي نموذج"):
        data = _ask(upgraded_live_client, meta)
        assert data["intent"] == "CONVERSATION"
        assert data["drug_ids"] == []
        assert "تقصد" not in data["answer"]
        assert "gemini" not in data["answer"].lower()
        assert "فريق" not in data["answer"]
    id_reply = _ask(upgraded_live_client, "انت مين ومين عاملك")["answer"]
    assert "مساعد شخصي" in id_reply


def test_live_multiturn_brufen_then_min_badilo_followup(upgraded_live_client):
    r1 = _ask(upgraded_live_client, "بروفين")
    assert r1["intent"] == "DRUG_INFO"
    assert r1["drug_ids"]
    assert "brufen" in r1["answer"].lower()
    assert "profenazone" not in r1["answer"].lower()

    res = upgraded_live_client.post(
        "/api/v1/chat",
        json={"message": "مين بديله", "last_mentioned_drug_ids": r1["drug_ids"]},
    )
    assert res.status_code == 200
    r2 = res.json()["data"]
    assert r2["intent"] == "ALTERNATIVES"
    assert "brufen" in r2["answer"].lower()
    assert "mentu" not in r2["answer"].lower()


def test_live_real_egyptian_drug_queries_answer_directly_without_did_you_mean_loop(upgraded_live_client):
    # 1. Price with Arabic gram spacing
    r1 = _ask(upgraded_live_client, "سعر اوجمنتين 1 جم كام؟")
    assert r1["intent"] == "DRUG_INFO"
    assert "تقصد" not in r1["answer"]
    assert "augmentin" in r1["answer"].lower()
    assert "جنيه" in r1["answer"]

    # 2. Cheaper alternatives for Panadol Extra
    r2 = _ask(upgraded_live_client, "عايز بديل ارخص لبنادول اكسترا")
    assert r2["intent"] == "ALTERNATIVES"
    assert "تقصد" not in r2["answer"]
    assert "panadol extra" in r2["answer"].lower()

    # 3. Concor 5 usage (with catalog monograph fallback!)
    r3 = _ask(upgraded_live_client, "ايه هو كونكور 5 وبيستخدم في ايه؟")
    assert r3["intent"] == "DRUG_INFO"
    assert "تقصد" not in r3["answer"]
    assert "bisoprolol" in r3["answer"].lower()
    assert "مش متاحة" not in r3["answer"]

    # 4. Cataflam active ingredient
    r4 = _ask(upgraded_live_client, "ايه المادة الفعالة في كتافلام؟")
    assert r4["intent"] == "DRUG_INFO"
    assert "تقصد" not in r4["answer"]
    assert "diclofenac" in r4["answer"].lower()

    # 5. Congestal colloquial typo + trailing "للبرد"
    r5 = _ask(upgraded_live_client, "عاوز بديل كنجستال للبرد")
    assert r5["intent"] == "ALTERNATIVES"
    assert "تقصد" not in r5["answer"]
    assert "congestal" in r5["answer"].lower()

    # 6. Brufen 600 price (tied tablet/sachet packs)
    r6 = _ask(upgraded_live_client, "سعر بروفين 600 بكام")
    assert r6["intent"] == "DRUG_INFO"
    assert "تقصد" not in r6["answer"]
    assert "brufen" in r6["answer"].lower()
    assert "جنيه" in r6["answer"]

    # Colloquial query with leading "انا عايز معلومات عن ..." resolves Brufen 600 directly
    r_brufen = _ask(upgraded_live_client, "انا عايز معلومات عن بروفين 600")
    assert r_brufen["intent"] == "DRUG_INFO"
    assert "brufen" in r_brufen["answer"].lower()
    assert "99" in r_brufen["answer"]

    # 7. English query returns natural English
    r7 = _ask(upgraded_live_client, "Panadol Extra price and cheaper alternative")
    assert r7["intent"] == "ALTERNATIVES"
    assert "EGP" in r7["answer"]
    assert "panadol extra" in r7["answer"].lower()


def test_live_named_drug_interaction_check(upgraded_live_client):
    data = _ask(upgraded_live_client, "هل في تداخل بين كونكور وبروفين؟")
    assert data["intent"] == "INTERACTION_CHECK"
    assert len(data["drug_ids"]) == 2
    assert "concor" in data["answer"].lower()
    assert "brufen" in data["answer"].lower()

    major = _ask(upgraded_live_client, "هل في تداخل بين marevan وبروفين؟")
    assert major["intent"] == "INTERACTION_CHECK"
    assert "تحذير" in major["answer"]
    assert "عالي الخطورة" in major["answer"]


def test_live_egyptian_cold_and_reflux_symptom_routing(upgraded_live_client):
    r_cold = _ask(upgraded_live_client, "عندي برد ورشح وزوري بيوجعني")
    assert r_cold["intent"] == "SYMPTOM_GUIDE"
    assert r_cold["state"]["symptom_id"] == "nasal_congestion"
    assert r_cold["answer"] and "سلامتك" in r_cold["answer"]

    r_reflux = _ask(upgraded_live_client, "معدتي بتحرقني اوي بعد الاكل")
    assert r_reflux["intent"] == "SYMPTOM_GUIDE"
    assert r_reflux["state"]["symptom_id"] == "reflux"


def test_live_penicillin_and_g6pd_allergy_cross_reactivity_in_chat(upgraded_live_client):
    # Penicillin allergy MUST warn on Augmentin (amoxicillin + clavulanic acid)!
    r_pen = _ask(
        upgraded_live_client,
        "سعر اوجمنتين 1 جم كام؟",
        account_context={"authenticated": True, "allergies": ["البنسلين"]},
    )
    assert "توقف" in r_pen["answer"]
    assert "البنسلين" in r_pen["answer"]
    assert r_pen["suggested_actions"] == []

    # G6PD allergy MUST warn on Ciprofar (ciprofloxacin)!
    r_g6pd = _ask(
        upgraded_live_client,
        "معلومات عن ciprofar 500",
        account_context={"authenticated": False, "allergies": ["حساسية الفول (G6PD)"]},
    )
    assert "توقف" in r_g6pd["answer"]
    assert "الفول" in r_g6pd["answer"]

    # Colloquial Egyptian account & allergy questions must read account_context, never fuzzy-search drugs!
    r_who = _ask(
        upgraded_live_client,
        "طيب بقولك انا مين",
        account_context={"authenticated": True, "user_name": "عمر", "age": 26, "allergies": ["البنسلين"]},
    )
    assert r_who["intent"] == "ACCOUNT_INFO"
    assert "عمر" in r_who["answer"] and "البنسلين" in r_who["answer"]

    r_allergy = _ask(
        upgraded_live_client,
        "طيب ممكن تقولي اي الحساسية الي عندي",
        account_context={"authenticated": True, "user_name": "عمر", "allergies": ["الأسبرين والمسكنات"]},
    )
    assert r_allergy["intent"] == "ACCOUNT_INFO"
    assert "الأسبرين والمسكنات" in r_allergy["answer"]
    assert "sinomarin" not in r_allergy["answer"].lower()

    # Combined allergy + drugs-to-avoid query must list Penicillin brands, NOT "no active meds"!
    r_combo = _ask(
        upgraded_live_client,
        "اي الحساسية الي ظاهره عندك انا بعاني منها واي الادوية الي اتجنبها",
        account_context={"authenticated": True, "user_name": "عمر", "allergies": ["البنسلين"]},
    )
    assert r_combo["intent"] == "ACCOUNT_INFO"
    assert "البنسلين" in r_combo["answer"]
    assert "Augmentin" in r_combo["answer"]
    assert "لا توجد أدوية نشطة" not in r_combo["answer"]

    # General penicillin family drug-avoidance questions must list family ingredients & Egyptian brands!
    for q in ("اي الادوية فيها بنسلين اتجنبها", "مفيش ادوية فيها بنسيلين يعني ؟"):
        r_pen_list = _ask(upgraded_live_client, q)
        assert "Augmentin" in r_pen_list["answer"]
        assert "Amoxicillin" in r_pen_list["answer"]
        assert "aqua-pen" not in r_pen_list["answer"].lower()

    # Conceptual difference between البديل and المثيل works even without an LLM call
    for q in ("الفرق بين البديل والمثيل ايه؟", "متبقاش حافظ، الفرق بين البديل والمثيل ايه؟"):
        r_concept = _ask(upgraded_live_client, q)
        assert r_concept["intent"] == "CONVERSATION"
        assert "المثيل" in r_concept["answer"] and "المادة الفعالة" in r_concept["answer"]


def test_noisy_llm_drug_hint_falls_back_to_original_query(upgraded_live_client, monkeypatch):
    from app.chat import service as chat_service

    monkeypatch.setattr(
        upgraded_live_client.app.state,
        "settings",
        upgraded_live_client.app.state.settings.model_copy(update={"env": "production", "llm_enabled": True}),
    )
    for noisy_hint in ("Augmentin 1g tabs", "أوجمنتين ١ جم أقراص", "nonexistent_noise"):
        monkeypatch.setattr(
            chat_service,
            "understand_message",
            lambda *_a, _h=noisy_hint, **_kw: {"action": "drug_info", "drug": _h, "section": None},
        )
        monkeypatch.setattr(chat_service, "grounded_answer", lambda facts, *_a, **_kw: "\n".join(f.text for f in facts))
        data = _ask(
            upgraded_live_client,
            "سعر اوجمنتين 1 جم كام؟",
            account_context={"authenticated": True, "allergies": ["البنسلين"]},
        )
        assert data["intent"] == "DRUG_INFO"
        assert "augmentin 1 gm" in data["answer"].lower()
        assert "توقف" in data["answer"] and "البنسلين" in data["answer"]
