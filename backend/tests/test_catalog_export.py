"""RAG exports share the catalog's confirmed-duplicate visibility rules."""

import gzip
import importlib.util
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import Base, make_write_engine
from app.models import DrugDuplicateAlias
from tests.conftest import make_drug


def test_rag_jsonl_gzip_and_sample_exclude_confirmed_aliases_only(tmp_path, monkeypatch):
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "dwaprices" / "rebuild_dawai_all.py"
    spec = importlib.util.spec_from_file_location("catalog_export_rebuild", script_path)
    rebuild = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rebuild)
    monkeypatch.setattr(rebuild, "REPO_ROOT", tmp_path)

    db_path = tmp_path / "catalog.db"
    engine = make_write_engine(f"sqlite:///{db_path.as_posix()}")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add_all([
                make_drug(1, "Legacy duplicate (N/A YET)", possible_duplicate=True),
                make_drug(2, "Canonical product", possible_duplicate=True),
                make_drug(3, "Isolated flagged product", possible_duplicate=True),
            ])
            db.flush()
            db.add(DrugDuplicateAlias(
                duplicate_drug_id=1,
                canonical_drug_id=2,
                reason="Reviewed source duplicate",
            ))
            db.commit()
    finally:
        engine.dispose()

    out_jsonl = tmp_path / "rag_documents.jsonl"
    assert rebuild.regenerate_rag_jsonl(db_path, out_jsonl, write_gz=True) == 2
    exported_text = out_jsonl.read_text(encoding="utf-8")
    with gzip.open(out_jsonl.with_suffix(".jsonl.gz"), "rt", encoding="utf-8") as compressed:
        assert compressed.read() == exported_text
    sample = tmp_path / "data" / "samples" / "rag_sample_50.jsonl"
    assert sample.read_text(encoding="utf-8") == exported_text

    documents = [json.loads(line) for line in exported_text.splitlines()]
    assert [doc["id"] for doc in documents] == ["drug_2", "drug_3"]
    assert [doc["metadata"]["drug_id"] for doc in documents] == [2, 3]
    assert [doc["metadata"]["name_en"] for doc in documents] == [
        "Canonical product", "Isolated flagged product",
    ]
