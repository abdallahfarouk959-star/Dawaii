"""Serve a conspicuously labelled synthetic OTC QA fixture on loopback only.

Run from backend with the root environment:
  ../.venv/Scripts/python.exe -B -m scripts.serve_chat_qa --port 8012

This fixture is not clinical content and must never be deployed. It uses the
repository's test seed, a new temporary DB, and no real catalog or RAG index.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from pathlib import Path

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.chat.triage.kb import Question, load_kb
from app.chat.triage.otc_identity import identity_digest
from app.chat.triage.products import ReviewedProductContext
from app.config import Settings
from app.database import Base, get_db, make_runtime_engine
from app.models import Drug, OtcLink, OtcProduct

ROOT = Path(__file__).resolve().parents[2]
LABEL = "TEST_ONLY — بيانات اختبار مصطنعة؛ ليست توصية طبية أو اعتماد OTC حقيقي."


def protected_hashes() -> dict[str, str]:
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (ROOT / "data/dawai.db", ROOT / "backend/rag.db") if path.is_file()}


def _label_payload(payload: dict) -> dict:
    data = payload.get("data")
    if payload.get("success") is True and isinstance(data, dict):
        data["qa_mode"] = "TEST_ONLY_SYNTHETIC_DATA"
        if "intent" in data:
            if isinstance(data.get("answer"), str):
                data["answer"] = LABEL + "\n\n" + data["answer"]
            for question in [data.get("next_question"), *data.get("question_group", [])]:
                if isinstance(question, dict):
                    question["text_ar"] = "اختبار فقط — " + question["text_ar"]
            disclaimer = data.get("disclaimer") or {}
            disclaimer["message_ar"] = LABEL
            disclaimer["message_en"] = "TEST_ONLY synthetic fixture; not medical advice or real OTC approval."
            data["disclaimer"] = disclaimer
    return payload


def create_qa_app():
    """Create an env=test application; refuse configured production first."""
    if Settings().is_production:
        raise RuntimeError("TEST_ONLY QA server is forbidden in production")
    from app.main import create_app
    from tests.conftest import FIXTURES, seed

    before = protected_hashes()
    temporary_root = ROOT / "tmp"
    temporary_root.mkdir(exist_ok=True)
    directory = tempfile.TemporaryDirectory(prefix="chat-qa-TEST_ONLY-", dir=temporary_root)
    database = Path(directory.name) / "TEST_ONLY.sqlite3"
    (Path(directory.name) / "TEST_ONLY.txt").write_text(LABEL + "\n", encoding="utf-8")
    url = "sqlite:///" + database.as_posix()
    write_engine = create_engine(url)
    try:
        Base.metadata.create_all(write_engine)
        with Session(write_engine) as db:
            seed(db)
            drug = db.get(Drug, 12)
            drug.active_ingredient_key = "paracetamol"
            drug.active_ingredients = ["paracetamol"]
            drug.equivalence_key = "paracetamol|500mg|TABLET|IMMEDIATE|ORAL"
            db.add(OtcProduct(
                otc_id="TEST_ONLY_paracetamol", trade_name="TEST_ONLY TestDrugX",
                ingredient_names="paracetamol", form_group="TABLET",
                release_hint="IMMEDIATE_OR_UNSPECIFIED", strength_raw="500 mg",
                adult_ok=True, pediatric_only=False, min_age_years=18, as_in_leaflet=False,
                needs_review=False, source="TEST_ONLY synthetic fixture",
                verification_status="PHARMACIST_REVIEWED", reviewed_by="TEST_ONLY",
                reviewed_at=date(2026, 1, 1),
            ))
            db.flush()
            db.add(OtcLink(
                otc_id="TEST_ONLY_paracetamol", product_id=drug.id, match_class="STRONG",
                source="TEST_ONLY synthetic fixture", verification_status="PHARMACIST_REVIEWED",
                needs_review=False, reviewed_by="TEST_ONLY", reviewed_at=date(2026, 1, 1),
                catalog_identity_sha256=identity_digest(drug), validated_catalog_sha256="0" * 64,
            ))
            db.commit()
    finally:
        write_engine.dispose()
    kb = load_kb(FIXTURES, FIXTURES / "otc_ingredients.csv")
    kb.questions["q_adult"] = Question(
        "q_adult", "اختبار فقط: هل المستخدم شخص بالغ؟", gate=True, handoff_if=("no",), reviewed=True,
    )
    kb.adult_question_id = "q_adult"
    context = ReviewedProductContext(
        otc_id="TEST_ONLY_paracetamol", ingredient_key="paracetamol", dosage_form="TABLET",
        route="ORAL", release_type="IMMEDIATE", max_duration_days=7,
        reviewed_by="TEST_ONLY", reviewed_at=date(2026, 1, 1), source="TEST_ONLY synthetic fixture",
        clinical_status="PHARMACIST_REVIEWED", symptom_id="test_symptom",
    )
    kb.rules["paracetamol"] = replace(
        kb.rules.pop("ingredient_x"), ingredient="paracetamol", product_contexts=(context,),
    )
    kb.symptoms["test_symptom"] = replace(kb.symptoms["test_symptom"], candidates=("paracetamol",))
    kb.symptoms["test_wrong_scope"] = replace(
        kb.symptoms["test_symptom"], id="test_wrong_scope", name_ar="عرض اختبار خارج النطاق",
        synonyms=("عرض اختبار خارج النطاق",),
    )
    settings = Settings(
        _env_file=None, env="test", database_url=url, rag_enabled=False,
        triage_dir=str(FIXTURES), otc_whitelist_path=str(FIXTURES / "otc_ingredients.csv"),
        llm_enabled=False, llm_api_key=None, vision_api_url=None, vision_api_token=None,
        rate_limit_per_minute=1000, rate_limit_expensive_per_minute=100,
    )
    app = create_app(settings)
    read_engine = make_runtime_engine(url)

    def qa_db():
        with Session(read_engine) as db:
            yield db

    app.dependency_overrides[get_db] = qa_db
    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def qa_lifespan(application):
        try:
            async with original_lifespan(application):
                application.state.triage_kb = kb
                yield
        finally:
            read_engine.dispose()
            directory.cleanup()
            if protected_hashes() != before:
                raise RuntimeError("Protected real databases changed during the QA fixture session")

    app.router.lifespan_context = qa_lifespan
    app.state.qa_fixture = {"purpose": LABEL, "database": str(database), "environment": "test"}

    @app.middleware("http")
    async def visibly_label_qa(request: Request, call_next):
        if request.client and request.client.host not in {"127.0.0.1", "::1", "localhost", "testclient"}:
            return JSONResponse({"error": "TEST_ONLY fixture accepts loopback requests only"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Dawai-QA"] = "TEST_ONLY_SYNTHETIC_DATA"
        if response.headers.get("content-type", "").startswith("application/json"):
            raw = b"".join([part async for part in response.body_iterator])
            payload = _label_payload(json.loads(raw))
            headers = dict(response.headers)
            headers.pop("content-length", None)
            return Response(json.dumps(payload, ensure_ascii=False), status_code=response.status_code,
                            headers=headers, media_type="application/json")
        return response

    @app.get("/qa")
    def qa_manifest():
        return {"label": LABEL, "environment": "test", "synthetic_products_only": True,
                "real_databases_used": False,
                "positive_prompt": "عندي عرض تجريبي",
                "positive_answers": {"rf_one": "no", "q_adult": "yes", "gate_other": "no", "fact_a": "no"},
                "wrong_scope_prompt": "عندي عرض اختبار خارج النطاق",
                "notes": "Use the fixture for explicitly labelled QA screenshots only."}

    if protected_hashes() != before:
        raise RuntimeError("Protected real databases changed while creating the fixture")
    return app


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8012)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a non-privileged test port")
    import uvicorn

    print(LABEL, flush=True)
    uvicorn.run(create_qa_app(), host="127.0.0.1", port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
