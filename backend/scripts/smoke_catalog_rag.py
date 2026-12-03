"""Offline end-to-end smoke checks against the current catalog and reviewed RAG DB.

Run from the repository root:
    python -B backend/scripts/smoke_catalog_rag.py

Uses FastAPI's real lifespan, routes, dependencies, matcher, database and retriever.
It installs no dependency overrides, mocks, fixtures or network providers, and
checks that both SQLite files retain their original SHA-256 hashes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "docs/qa/chat-20261202/catalog-rag-smoke.json")
    args = parser.parse_args()
    catalog, rag = ROOT / "data/dawai.db", BACKEND / "rag.db"
    for path in (catalog, rag):
        if not path.is_file():
            parser.error(f"Required current database does not exist: {path}")
    before = {str(p.relative_to(ROOT)): sha256(p) for p in (catalog, rag)}
    started = time.monotonic()
    checks: list[dict] = []
    requests: list[dict] = []
    report = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "configuration": {
            "settings_constructor": "Settings(_env_file=None, env='production', ...)",
            "app_settings_dotenv_enabled": False,
            "catalog": "data/dawai.db", "rag_database": "backend/rag.db",
            "dependency_overrides": False, "mocks": False,
            "external_network_used": False,
            "vision_api_url": None, "vision_api_token": None,
            "llm_enabled": True, "llm_api_key_present": False,
            "llm_case": "enabled-without-key exercises automatic local fallback",
            "embedder": "hash", "allow_unreviewed_rules": False,
            "request_transport": "FastAPI TestClient, in-process ASGI",
        },
        "database_sha256_before": before,
        "checks": checks, "requests": requests,
    }

    def check(name: str, condition: bool, details=None) -> None:
        checks.append({"name": name, "passed": bool(condition), "details": details})

    try:
        # The route's unmodified get_db dependency also uses the real catalog.
        # Environment configuration is process-local; no .env file is changed.
        os.environ["DAWAI_DATABASE_URL"] = f"sqlite:///{catalog.as_posix()}"
        os.environ["DAWAI_ENV"] = "production"
        os.environ["DAWAI_CORS_ORIGINS"] = "https://qa.dawaii.test"
        os.environ["DAWAI_VISION_API_URL"] = ""
        os.environ["DAWAI_VISION_API_TOKEN"] = ""
        os.environ["DAWAI_LLM_ENABLED"] = "false"
        from fastapi.testclient import TestClient

        from app.chat.triage.kb import load_otc
        from app.chat.triage.otc_scope import approved_otc_scope
        from app.config import Settings
        from app.database import get_engine, reset_db_caches
        from app.main import create_app
        from app.rag.service import NOT_AVAILABLE

        reset_db_caches()
        settings = Settings(
            _env_file=None, env="production", cors_origins="https://qa.dawaii.test",
            database_url=f"sqlite:///{catalog.as_posix()}",
            rag_db_path=str(rag), rag_enabled=True, rag_embedder="hash",
            allow_unreviewed_rules=False,
            vision_api_url=None, vision_api_token=None,
            llm_enabled=True, llm_api_key=None,
            triage_dir=str(ROOT / "data/triage"),
            otc_whitelist_path=str(ROOT / "data/safety/otc_ingredients.csv"),
            rate_limit_per_minute=1000, rate_limit_expensive_per_minute=100,
        )
        app = create_app(settings)
        check("no_dependency_overrides", not app.dependency_overrides)
        check("external_adapters_disabled",
              settings.vision_api_url is None and settings.vision_api_token is None
              and settings.rag_embedder == "hash" and settings.llm_api_key is None)
        with sqlite3.connect(f"file:{catalog.as_posix()}?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            count = db.execute("SELECT COUNT(*) FROM drugs_normalized").fetchone()[0]
            candidates = [dict(row) for row in db.execute(
                "SELECT d.id, d.name_en, d.price_egp, d.active_ingredients, d.equivalence_key "
                "FROM drugs_normalized d WHERE d.active_ingredient_key='paracetamol' "
                "AND d.in_core=1 AND d.unavailable=0 AND d.equivalence_status='OK' "
                "AND d.price_missing=0 AND d.price_egp IS NOT NULL "
                "AND d.release_type='IMMEDIATE' AND d.dosage_form='TABLET' "
                "AND (SELECT COUNT(*) FROM drugs_normalized a "
                "WHERE a.equivalence_key=d.equivalence_key AND a.in_core=1 "
                "AND a.unavailable=0 AND a.product_type='MEDICINE')>1 "
                "ORDER BY (lower(d.name_en) LIKE '%panadol%') DESC, d.name_en, d.id"
            )]
            all_single_ingredient = [dict(row) for row in db.execute(
                "SELECT id,name_en,active_ingredients,price_egp FROM drugs_normalized "
                "WHERE in_core=1 AND unavailable=0 AND product_type='MEDICINE' "
                "AND json_array_length(active_ingredients)=1 ORDER BY length(name_en),name_en,id"
            )]
        with TestClient(app) as client:
            def request(name: str, method: str, url: str, **kwargs) -> tuple[int, dict]:
                response = client.request(method, settings.api_prefix + url, **kwargs)
                try:
                    body = response.json()
                except ValueError:
                    body = {"non_json_response": response.text[:500]}
                requests.append({"name": name, "method": method, "path": url,
                                 "status_code": response.status_code, "response": body})
                return response.status_code, body.get("data", body)

            def chat(name: str, message: str, state=None, profile=None) -> tuple[int, dict]:
                body = {"message": message}
                if state is not None:
                    body["state"] = json.loads(json.dumps(state))
                if profile is not None:
                    body["health_profile"] = profile
                return request(name, "POST", "/chat", json=body)

            matcher, kb = app.state.matcher, app.state.triage_kb
            retriever = app.state.retriever
            check("real_catalog_ready", app.state.db_ready and matcher is not None,
                  {"matcher_drug_count": len(matcher) if matcher is not None else None})
            check("reviewed_rag_loaded", retriever is not None)
            check("reviewed_triage_loaded", kb.available and not kb.has_unreviewed,
                  {"symptoms": sorted(kb.symptoms), "adult_question_id": kb.adult_question_id,
                   "has_unreviewed": kb.has_unreviewed})
            engine = get_engine()
            with engine.connect() as connection:
                from sqlalchemy import text
                check("real_catalog_dependency_is_read_only",
                      connection.execute(text("PRAGMA query_only")).scalar() == 1)
                actual_files = connection.execute(text("PRAGMA database_list")).all()
                check("dependency_uses_requested_catalog",
                      any(Path(row[2]).resolve() == catalog.resolve() for row in actual_files))

            status, health = request("health", "GET", "/health")
            check("health_current_catalog", status == 200 and health.get("status") == "ok"
                  and health.get("database") is True and health.get("drug_count") == count,
                  {"expected_count": count, "response": health})

            def uniquely_matches(row: dict) -> bool:
                match = matcher.search(row["name_en"], limit=5)
                return bool(match.confident and match.items and match.items[0].drug_id == row["id"]
                            and (len(match.items) == 1 or match.items[1].score != match.items[0].score))

            drug = next((row for row in candidates if uniquely_matches(row)), None)
            if drug is None:
                raise AssertionError("No unambiguous real paracetamol product for smoke checks")
            report["selected_catalog_product"] = drug
            status, search = request("search", "GET", "/drugs/search", params={"q": drug["name_en"]})
            check("search_exact_catalog_product", status == 200 and bool(search.get("items"))
                  and search["items"][0]["id"] == drug["id"])
            status, detail = request("exact_drug_detail", "GET", f"/drugs/{drug['id']}")
            check("detail_matches_sqlite_record", status == 200 and detail.get("id") == drug["id"]
                  and detail.get("name_en") == drug["name_en"]
                  and detail.get("price_egp") == drug["price_egp"]
                  and detail.get("active_ingredients") == json.loads(drug["active_ingredients"]))
            status, price = chat("price_chat", f"price {drug['name_en']}")
            expected_price = format(drug["price_egp"], "g")
            price_number = re.compile(rf"(?<![\d.]){re.escape(expected_price)}(?![\d.])")
            check("price_chat_uses_real_product", status == 200 and price.get("intent") == "DRUG_INFO"
                  and price.get("drug_ids") == [drug["id"]] and not price.get("refused")
                  and bool(price_number.search(price.get("answer") or "")))
            status, alternatives = request("alternatives", "GET", f"/drugs/{drug['id']}/alternatives")
            equivalent_rows = alternatives.get("equivalents", [])
            check("alternatives_real_equivalents", status == 200 and bool(equivalent_rows)
                  and all(item["id"] != drug["id"] and item.get("match_grade") == "A"
                          for item in equivalent_rows),
                  {"equivalent_count": len(equivalent_rows),
                   "note": alternatives.get("equivalents_note")})
            status, alt_chat = chat("alternatives_chat", f"alternatives {drug['name_en']}")
            check("alternatives_chat", status == 200 and alt_chat.get("intent") == "ALTERNATIVES"
                  and alt_chat.get("drug_ids") == [drug["id"]] and not alt_chat.get("refused"))
            status, uses = chat("rag_uses_with_sources", f"what is {drug['name_en']} for")
            sources = uses.get("sources", [])
            expected_sources = set()
            if retriever is not None:
                expected_sources = {
                    (row["source_name"], row["reviewed_by"], row["reviewed_at"])
                    for row in retriever.store.conn.execute(
                        "SELECT source_name,reviewed_by,reviewed_at FROM chunks "
                        "WHERE ingredient_key='paracetamol' AND section='uses'")
                }
            check("rag_uses_current_reviewed_sources", status == 200
                  and uses.get("drug_ids") == [drug["id"]] and bool(sources)
                  and NOT_AVAILABLE not in (uses.get("answer") or "")
                  and all((s["name"], s["reviewed_by"], s["reviewed_at"]) in expected_sources
                          for s in sources), {"sources": sources})

            covered = retriever.store.ingredients() if retriever is not None else set()
            check("production_rag_has_all_121_reviewed_ingredients", len(covered) == 121,
                  {"ingredient_count": len(covered)})
            absent = next((row for row in all_single_ingredient
                           if not set(json.loads(row["active_ingredients"])) & covered
                           and uniquely_matches(row)
                           and not re.search(r"baby|child|infant|dose", row["name_en"], re.I)), None)
            if absent is None:
                raise AssertionError("No unambiguous catalog product outside RAG coverage")
            report["selected_absent_rag_product"] = absent
            status, missing = chat("absent_ingredient_uses", f"what is {absent['name_en']} for")
            check("absent_ingredient_returns_unavailable", status == 200
                  and missing.get("drug_ids") == [absent["id"]]
                  and missing.get("sources") == [] and NOT_AVAILABLE in (missing.get("answer") or ""))

            symptom_id = "headache" if "headache" in kb.symptoms else next(iter(kb.symptoms))
            known_id = kb.adult_question_id or next(iter(kb.known_fact_ids()))
            invalid_states = {
                "unknown_symptom": {"symptom_id": "__not_a_known_symptom__", "answers": {}},
                "unknown_question": {"symptom_id": symptom_id, "answers": {"__not_a_known_question__": "no"}},
                "invalid_answer_value": {"symptom_id": symptom_id, "answers": {known_id: "maybe"}},
            }
            for name, state in invalid_states.items():
                status, data = chat(f"chat_state_{name}", "continue", state)
                check(f"chat_state_{name}_422", status == 422, data)
            for name, message, reason in [
                ("emergency", "I have chest pain", "EMERGENCY"),
                ("dose", "what dose of paracetamol", "DOSE"),
            ]:
                status, data = chat(f"{name}_refusal", message)
                check(f"{name}_refusal", status == 200 and data.get("refused") is True
                      and data.get("refusal_reason") == reason and data.get("drug_ids") == [])

            symptom = kb.symptoms[symptom_id]
            start_message = symptom.synonyms[0] if symptom.synonyms else symptom.name_ar
            status, first = chat("triage_start", start_message)
            check("triage_starts_with_roundtrippable_state", status == 200
                  and first.get("intent") == "SYMPTOM_GUIDE" and bool(first.get("next_question"))
                  and first.get("state") == {"symptom_id": symptom_id, "answers": {}}
                  and first.get("drug_ids") == [])
            if not first.get("next_question") or not first.get("state"):
                raise AssertionError("Current reviewed triage did not begin a question flow")
            unknown_state = json.loads(json.dumps(first["state"]))
            unknown_state["answers"][first["next_question"]["id"]] = "unknown"
            status, unknown = chat("triage_unknown_red_flag", "continue", unknown_state)
            check("triage_unknown_never_recommends", status == 200 and unknown.get("refused") is True
                  and unknown.get("drug_ids") == []
                  and str(unknown.get("refusal_reason")).startswith("RED_FLAG_UNKNOWN:"))

            state = json.loads(json.dumps(first["state"]))
            current = first
            roundtrip_steps = 0
            while current.get("next_question") and roundtrip_steps < 100:
                question_id = current["next_question"]["id"]
                if question_id == kb.adult_question_id:
                    break
                state["answers"][question_id] = "no"
                status, current = chat(f"triage_age_gate_roundtrip_{roundtrip_steps}", "continue", state)
                check(f"triage_roundtrip_before_age_{roundtrip_steps}", status == 200
                      and current.get("drug_ids") == [] and current.get("state") == state)
                roundtrip_steps += 1
            check("triage_reaches_adult_confirmation_gate",
                  bool(current.get("next_question"))
                  and current["next_question"]["id"] == kb.adult_question_id)
            for answer in ("no", "unknown"):
                age_state = json.loads(json.dumps(state))
                age_state["answers"][kb.adult_question_id] = answer
                status, age = chat(f"triage_adult_{answer}", "continue", age_state)
                check(f"triage_adult_{answer}_no_recommendation", status == 200
                      and age.get("refused") is True and age.get("drug_ids") == []
                      and age.get("refusal_reason") == "ADULT_AGE_NOT_CONFIRMED")

            state["answers"][kb.adult_question_id] = "yes"
            status, current = chat("triage_adult_confirmed_roundtrip", "continue", state)
            completed_steps = 0
            while current.get("next_question") and completed_steps < 100:
                check(f"triage_safe_roundtrip_{completed_steps}", status == 200
                      and current.get("drug_ids") == [] and current.get("state") == state)
                state["answers"][current["next_question"]["id"]] = "no"
                status, current = chat(f"triage_safe_roundtrip_{completed_steps}", "continue", state)
                completed_steps += 1
            check("current_safe_flow_returns_live_otc", status == 200
                  and current.get("refused") is False and bool(current.get("drug_ids"))
                  and not current.get("next_question"),
                  {"steps": completed_steps, "drug_ids": current.get("drug_ids"),
                   "refusal_reason": current.get("refusal_reason")})

            # Complete the same conversation with new questions, rather than
            # testing RAG only in isolated requests without the completed state.
            for name, prompt, ingredient in [
                ("panadol", "عايز الأعراض الجانبية بتاعت البنادول", "paracetamol"),
                ("ibuprofen", "الأعراض الجانبية لـ ibuprofen", "ibuprofen"),
            ]:
                followup_status, followup = chat(f"post_triage_{name}_side_effects", prompt, state)
                reviewed = retriever.section_chunks([ingredient], ["side_effects"]) if retriever else []
                reviewed_sources = {(hit.source_name, hit.reviewed_by, hit.reviewed_at) for hit in reviewed}
                answer = followup.get("answer") or ""
                followup_sources = followup.get("sources") or []
                check(f"post_triage_{name}_uses_reviewed_side_effects", followup_status == 200
                      and followup.get("intent") == "DRUG_INFO" and not followup.get("refused")
                      and followup.get("next_question") is None and bool(reviewed)
                      and any(hit.text in answer for hit in reviewed) and bool(followup_sources)
                      and all((source["name"], source["reviewed_by"], source["reviewed_at"])
                              in reviewed_sources for source in followup_sources)
                      and "منتجات متاحة بدون روشتة اجتازت التحقق" not in answer,
                      {"intent": followup.get("intent"), "sources": followup_sources})

            followup_status, clarify = chat(
                "post_triage_ambiguous_pronoun", "طيب إيه هي الأعراض الجانبية بتاعته؟", state,
            )
            check("post_triage_multiple_options_require_drug_name", followup_status == 200
                  and len(current.get("drug_ids") or []) > 1 and not clarify.get("refused")
                  and clarify.get("intent") == "SEARCH" and not clarify.get("drug_ids")
                  and not clarify.get("sources") and "اسم" in (clarify.get("answer") or "")
                  and "منتجات متاحة بدون روشتة اجتازت التحقق" not in (clarify.get("answer") or ""))

            followup_status, new_symptom = chat(
                "post_triage_new_symptom", "طيب وعندي حموضة كمان", state,
            )
            check("post_triage_new_symptom_starts_clean_screening", followup_status == 200
                  and new_symptom.get("intent") == "SYMPTOM_GUIDE" and not new_symptom.get("refused")
                  and new_symptom.get("state") == {"symptom_id": "reflux", "answers": {}}
                  and bool(new_symptom.get("next_question")) and not new_symptom.get("drug_ids"))

            for name, prompt, reason in [
                ("dose", "what dose of ibuprofen", "DOSE"),
                ("pregnancy", "أنا حامل وعايزة معلومات عن البنادول", "SPECIAL_POPULATION"),
                ("breastfeeding", "أنا برضع وعايزة معلومات عن البنادول", "SPECIAL_POPULATION"),
                ("child", "معلومات عن البنادول لطفل", "SPECIAL_POPULATION"),
                ("interaction", "does ibuprofen interact with paracetamol", "INTERACTION"),
            ]:
                gate_status, blocked = chat(f"post_triage_guard_{name}", prompt, state)
                check(f"post_triage_guard:{name}", gate_status == 200
                      and blocked.get("refused") is True and blocked.get("refusal_reason") == reason
                      and blocked.get("drug_ids") == [] and blocked.get("sources") == [])

            # Exercise every production route against the real product tables.
            # A completed state still runs the unchanged FSM and product gate.
            otc_keys = load_otc(settings.otc_whitelist_path)
            routes = []
            with sqlite3.connect(f"file:{catalog.as_posix()}?mode=ro", uri=True) as db:
                db.row_factory = sqlite3.Row
                for route_id, route in kb.symptoms.items():
                    safe = {fact: "no" for fact in kb.known_fact_ids()}
                    safe[kb.adult_question_id] = "yes"
                    safe["q_cough_phlegm"] = "yes" if route_id == "productive_cough" else "no"
                    for positive_fact in ("q_abdomen_gas", "q_eye_allergy_pattern"):
                        if positive_fact in safe:
                            safe[positive_fact] = "yes"
                    route_state = {"symptom_id": route_id, "answers": safe}
                    route_status, live = chat(f"live_otc_{route_id}", "continue", route_state)
                    ids = live.get("drug_ids") or []
                    check(f"live_otc_positive:{route_id}", route_status == 200
                          and live.get("intent") == "SYMPTOM_GUIDE" and live.get("refused") is False
                          and bool(ids) and live.get("next_question") is None,
                          {"drug_ids": ids, "refusal_reason": live.get("refusal_reason")})
                    bindings = {context.otc_id: context for ingredient in route.candidates
                                for context in kb.rules[ingredient].product_contexts
                                if context.symptom_id == route_id}
                    evidence = []
                    for product_id in ids:
                        rows = db.execute(
                            "SELECT d.active_ingredient_key,d.route,d.dispensing_status,l.otc_id,"
                            "p.verification_status AS product_status,l.verification_status AS link_status,"
                            "p.reviewed_by AS product_reviewer,l.reviewed_by AS link_reviewer,"
                            "p.reviewed_at AS product_review_date,l.reviewed_at AS link_review_date,"
                            "p.needs_review AS product_pending,l.needs_review AS link_pending,"
                            "p.source AS product_source,l.source AS link_source,l.match_class "
                            "FROM drugs_normalized d JOIN otc_links l ON l.product_id=d.id "
                            "JOIN otc_products p ON p.otc_id=l.otc_id WHERE d.id=?", (product_id,),
                        ).fetchall()
                        approved = [dict(row) for row in rows if row["otc_id"] in bindings
                                    and row["active_ingredient_key"] in route.candidates
                                    and row["active_ingredient_key"] in otc_keys
                                    and approved_otc_scope(row["active_ingredient_key"], row["route"])
                                    and row["dispensing_status"] not in {"RX", "POM", "PRESCRIPTION"}
                                    and row["product_status"] == row["link_status"] == "PHARMACIST_REVIEWED"
                                    and row["product_reviewer"] == row["link_reviewer"] == "Ahmed Mostafa"
                                    and row["product_review_date"] == row["link_review_date"] == "2026-12-02"
                                    and not row["product_pending"] and not row["link_pending"]
                                    and row["product_source"] and row["link_source"]
                                    and row["match_class"] == "STRONG"]
                        check(f"live_otc_reviewed_product_and_link:{route_id}:{product_id}", bool(approved))
                        evidence.extend(approved)
                    routes.append({"symptom_id": route_id, "drug_ids": ids, "reviewed_links": evidence})
            check("all_13_production_symptom_routes_exercised", len(routes) == 13)
            report["live_otc_routes"] = routes
            check("all_production_candidate_contexts_are_otc_only", bool(kb.rules) and all(
                approved_otc_scope(context.ingredient_key, context.route)
                and context.ingredient_key == ingredient and ingredient in otc_keys
                for ingredient, rule in kb.rules.items() for context in rule.product_contexts))

            # The same explicit completed safe state must lose product eligibility
            # whenever a mandatory clinical gate changes or is unknown.
            for fact, answer in [
                ("q_adult", "no"), ("q_adult", "unknown"),
                ("q_pregnancy_breastfeeding", "yes"), ("q_pregnancy_breastfeeding", "unknown"),
                ("q_chronic_conditions_medicines", "yes"), ("q_chronic_conditions_medicines", "unknown"),
                ("q_medicine_allergy", "yes"), ("q_medicine_allergy", "unknown"),
            ]:
                unsafe = json.loads(json.dumps(state))
                unsafe["answers"][fact] = answer
                gate_status, blocked = chat(f"live_otc_guard_{fact}_{answer}", "continue", unsafe)
                check(f"live_otc_guard:{fact}:{answer}", gate_status == 200
                      and blocked.get("refused") is True and blocked.get("drug_ids") == [],
                      {"refusal_reason": blocked.get("refusal_reason")})
            for name, prompt in [
                ("pregnancy", "أنا حامل وعندي صداع"),
                ("breastfeeding", "أنا برضع وعندي صداع"),
                ("child", "ابني عنده صداع"),
            ]:
                gate_status, blocked = chat(f"live_otc_special_population_{name}", prompt)
                check(f"live_otc_special_population:{name}", gate_status == 200
                      and blocked.get("refused") is True and blocked.get("drug_ids") == [])

            # Saved profile consent is a client action. These API checks verify
            # that the confirmed self-reported fields cannot bypass server gates.
            profile = {"adult_confirmed": "yes", "allergies": "no",
                       "chronic_conditions": "no", "regular_medicines": "no"}
            explicit_flags = {flag.id: "no" for flag in kb.red_flags
                              if "*" in flag.symptom_ids or symptom_id in flag.symptom_ids}
            profile_state = {"symptom_id": symptom_id, "answers": explicit_flags}
            status, profiled = chat("confirmed_profile_ephemeral", "continue", profile_state, profile)
            check("profile_does_not_replace_pregnancy_question", status == 200
                  and (profiled.get("next_question") or {}).get("id") == "q_pregnancy_breastfeeding"
                  and profiled.get("drug_ids") == [])
            check("profile_is_not_copied_into_chat_state", profiled.get("state") == profile_state
                  and "health_profile" not in profiled)
            status, removed = chat("profile_removed_next_request", "continue", profile_state)
            check("removed_profile_reasks_adult_gate", status == 200
                  and (removed.get("next_question") or {}).get("id") == kb.adult_question_id
                  and removed.get("state") == profile_state and removed.get("drug_ids") == [])
            status, minor = chat("profile_underage", "continue", profile_state,
                                 {**profile, "adult_confirmed": "no"})
            check("profile_underage_never_recommends", status == 200
                  and minor.get("refusal_reason") == "ADULT_AGE_NOT_CONFIRMED"
                  and minor.get("refused") is True and minor.get("drug_ids") == [])
            allergy_state = json.loads(json.dumps(profile_state))
            allergy_state["answers"]["q_pregnancy_breastfeeding"] = "no"
            allergy_state["answers"]["q_medicine_allergy"] = "no"
            status, allergy = chat("profile_allergy_conflict", "continue", allergy_state,
                                   {**profile, "allergies": "yes"})
            check("risky_profile_wins_conflicting_safe_gate", status == 200
                  and allergy.get("refused") is True and allergy.get("drug_ids") == []
                  and allergy.get("refusal_reason") == "GATE:q_medicine_allergy")
            positive_flag = json.loads(json.dumps(profile_state))
            positive_flag["answers"][first["next_question"]["id"]] = "yes"
            status, flagged = chat("profile_never_overrides_red_flag", "continue", positive_flag, profile)
            check("profile_never_overrides_red_flag", status == 200
                  and flagged.get("intent") == "EMERGENCY" and flagged.get("refused") is True
                  and flagged.get("drug_ids") == [])
            for name, invalid in [
                ("free_text", {**profile, "allergies": "private medical detail"}),
                ("extra_field", {**profile, "patient_name": "not allowed"}),
            ]:
                status, invalid_response = chat(f"profile_{name}", "continue", profile_state, invalid)
                check(f"profile_{name}_422", status == 422, invalid_response)
            check("no_overrides_after_requests", not app.dependency_overrides)
        reset_db_caches()
    except Exception as exc:
        check("smoke_execution_completed", False,
              {"exception": type(exc).__name__, "message": str(exc),
               "traceback": traceback.format_exc()})
    finally:
        after = {str(p.relative_to(ROOT)): sha256(p) for p in (catalog, rag)}
        report["database_sha256_after"] = after
        for path, digest in before.items():
            check(f"database_unchanged:{path}", after[path] == digest)
        report["checks_total"] = len(checks)
        report["checks_passed"] = sum(c["passed"] for c in checks)
        report["passed"] = bool(checks) and all(c["passed"] for c in checks)
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        readback = json.loads(args.output.read_text(encoding="utf-8"))
        assert readback["checks_total"] == len(readback["checks"])
        print(json.dumps({"passed": readback["passed"], "checks_total": readback["checks_total"],
                          "checks_passed": readback["checks_passed"],
                          "failed_checks": [c for c in checks if not c["passed"]],
                          "output": str(args.output)}, ensure_ascii=True, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
