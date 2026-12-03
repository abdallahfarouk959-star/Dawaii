"""Measure real API screening rounds without modifying either production database.

Run with the repository-root virtual environment:
  .venv/Scripts/python.exe -B backend/scripts/measure_screening_rounds.py

Answer rounds exclude the initial symptom message. Answers are synthetic QA
inputs; routes, dependencies, reviewed data and OTC products are the real ones.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/qa/chat-20261202/screening-rounds.json")
    args = parser.parse_args()
    paths = (ROOT / "data/dawai.db", ROOT / "backend/rag.db")
    before = {path.relative_to(ROOT).as_posix(): sha256(path) for path in paths}
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Synthetic safe answers through real production catalog/API; no patient-specific recommendation.",
        "configuration": {
            "environment": "production", "database_access": "read-only", "dependency_overrides": False,
            "mocks": False, "external_providers_enabled": False, "allow_unreviewed_rules": False,
            "transport": "FastAPI TestClient with real lifespan and routes",
            "round_definition": "One submitted answer request; excludes the initial symptom message.",
            "scenario_isolation": "A fresh real application per scenario retains production rate limits.",
        },
        "database_sha256_before": before, "scenarios": [], "routes": [], "passed": False,
    }
    try:
        os.environ.update({
            "DAWAI_ENV": "production", "DAWAI_CORS_ORIGINS": "https://qa.dawaii.test",
            "DAWAI_DATABASE_URL": f"sqlite:///{paths[0].as_posix()}", "DAWAI_LLM_ENABLED": "false",
            "DAWAI_VISION_API_URL": "", "DAWAI_VISION_API_TOKEN": "",
        })
        from fastapi.testclient import TestClient

        from app.chat.triage.kb import load_kb
        from app.config import Settings
        from app.database import reset_db_caches
        from app.main import create_app

        settings = Settings(
            _env_file=None, env="production", cors_origins="https://qa.dawaii.test",
            database_url=f"sqlite:///{paths[0].as_posix()}", rag_db_path=str(paths[1]),
            rag_enabled=True, rag_embedder="hash", allow_unreviewed_rules=False,
            llm_enabled=False, llm_api_key=None, vision_api_url=None, vision_api_token=None,
            triage_dir=str(ROOT / "data/triage"),
            otc_whitelist_path=str(ROOT / "data/safety/otc_ingredients.csv"),
            rate_limit_per_minute=1000, rate_limit_expensive_per_minute=100,
        )
        reset_db_caches()
        kb = load_kb(settings.triage_dir, settings.otc_whitelist_path)
        assert kb.available and not kb.has_unreviewed and not kb.warnings
        assert len(kb.symptoms) == 13
        profile = {"adult_confirmed": "yes", "allergies": "no",
                   "chronic_conditions": "no", "regular_medicines": "no"}
        profile_gate_ids = {"q_adult", "q_medicine_allergy", "q_chronic_conditions_medicines"}

        def measure(symptom_id: str, mode: str) -> dict:
            confirmed_profile = profile if mode == "grouped_with_confirmed_profile" else None
            answers: dict[str, str] = {}
            steps: list[dict] = []
            app = create_app(settings)
            assert not app.dependency_overrides
            with TestClient(app) as client:
                def ask() -> dict:
                    payload = {"message": "تأكيد الإجابات", "state": {
                        "symptom_id": symptom_id, "answers": dict(answers),
                    }}
                    if confirmed_profile is not None:
                        payload["health_profile"] = confirmed_profile
                    response = client.post(settings.api_prefix + "/chat", json=payload)
                    assert response.status_code == 200, response.text
                    envelope = response.json()
                    assert envelope["success"] is True
                    result = envelope["data"]
                    assert result.get("state") == {"symptom_id": symptom_id, "answers": answers}, result
                    assert "health_profile" not in result
                    if confirmed_profile is not None:
                        assert not profile_gate_ids.intersection(result["state"]["answers"])
                    return result

                current = ask()
                while current.get("next_question"):
                    assert len(steps) < 60, "Screening failed to terminate"
                    assert current.get("drug_ids") == [], "Product appeared before screening finished"
                    group = current.get("question_group") or []
                    questions = group if mode != "legacy_individual" and group else [current["next_question"]]
                    submitted = {}
                    for question in questions:
                        fact = question["id"]
                        assert fact not in answers, "The API repeated an answered question"
                        answer = "yes" if fact == "q_adult" else "no"
                        if fact in {"q_abdomen_gas", "q_eye_allergy_pattern"}:
                            answer = "yes"
                        if fact == "q_cough_phlegm" and symptom_id == "productive_cough":
                            answer = "yes"
                        submitted[fact] = answer
                    steps.append({"question_ids": list(submitted), "answers": submitted})
                    answers.update(submitted)
                    current = ask()
                assert current.get("refused") is False and current.get("drug_ids"), current
                assert "q_pregnancy_breastfeeding" in answers
                expected_flags = {flag.id for flag in kb.red_flags
                                  if "*" in flag.symptom_ids or symptom_id in flag.symptom_ids}
                assert expected_flags <= answers.keys()
                assert not app.dependency_overrides
            return {
                "symptom_id": symptom_id, "mode": mode, "answer_rounds": len(steps),
                "chat_requests": len(steps) + 1, "steps": steps,
                "final_reason": current.get("refusal_reason"), "refused": current.get("refused"),
                "products": current["drug_ids"], "passed": True,
                "all_red_flags_answered": True, "pregnancy_breastfeeding_gate_retained": True,
                "profile_not_copied_into_state": True,
            }

        for mode, expected in [("legacy_individual", 17), ("grouped", 9), ("grouped_with_confirmed_profile", 6)]:
            scenario = measure("headache", mode)
            report["scenarios"].append(scenario)
            assert scenario["answer_rounds"] == expected, (mode, scenario["answer_rounds"], expected)
            print(f"PASS headache {mode}: {scenario['answer_rounds']} answer rounds", flush=True)
        grouped_headache = report["scenarios"][1]
        for symptom_id in kb.symptoms:
            route = grouped_headache if symptom_id == "headache" else measure(symptom_id, "grouped")
            report["routes"].append(route)
            print(f"PASS {symptom_id}: {route['answer_rounds']} grouped rounds; live OTC", flush=True)
        report["route_count"] = len(report["routes"])
        report["passed"] = report["route_count"] == 13
        reset_db_caches()
    except Exception:
        report["error"] = traceback.format_exc()
        print(report["error"], file=sys.stderr)
    finally:
        after = {path.relative_to(ROOT).as_posix(): sha256(path) for path in paths}
        report["database_sha256_after"] = after
        report["databases_unchanged"] = before == after
        report["passed"] = report["passed"] and report["databases_unchanged"]
        report["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"passed": report["passed"], "databases_unchanged": before == after,
                          "headache_rounds": [s["answer_rounds"] for s in report["scenarios"]],
                          "routes": len(report["routes"]), "output": str(args.output)}, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
