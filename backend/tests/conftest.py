from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.engines.matcher import Matcher
from app.engines.text_norm import normalize
from app.main import create_app
from app.models import SCHEMA_VERSION, DatasetMeta, Drug, SafetyFlag

FIXTURES = Path(__file__).parent / "fixtures" / "triage"
CARDS = Path(__file__).parent / "fixtures" / "cards"


def make_drug(id, name, **kw) -> Drug:
    base = dict(
        id=id, product_id=f"p{id}", name_en=name, name_ar=None, name_normalized=normalize(name),
        name_ar_normalized=None, product_type="MEDICINE", active_ingredient_key="paracetamol",
        active_ingredients=["paracetamol"], strength_display="500 mg", strength_key="500mg",
        dosage_form="TABLET", release_type="IMMEDIATE", route="ORAL", price_egp=32.0,
        price_missing=False, price_updated_at=date(2026, 11, 1), price_stale=False,
        savings_allowed=True, compare_basis="PER_UNIT", compare_price_egp=3.2,
        manufacturer="Example Pharma", category="analgesic", usage_ar=None,
        equivalence_key="paracetamol|500mg|TABLET|IMMEDIATE|ORAL", equivalence_status="OK",
        in_core=True, unavailable=False,
    )
    base.update(kw)
    if base["price_egp"] is None:
        base["price_missing"] = True
    return Drug(**base)


def seed(db) -> None:
    key = "paracetamol|500mg|TABLET|IMMEDIATE|ORAL"
    db.add_all([
        make_drug(1, "BrandA 500"),
        make_drug(2, "BrandB 500", price_egp=24.5, compare_price_egp=2.45),
        make_drug(3, "BrandC 500", price_egp=None, compare_price_egp=None),
        make_drug(4, "BrandD 1000", strength_display="1000 mg", strength_key="1000mg",
                  equivalence_key="paracetamol|1000mg|TABLET|IMMEDIATE|ORAL"),
        make_drug(5, "BrandE 500 XR", release_type="EXTENDED",
                  equivalence_key="paracetamol|500mg|TABLET|EXTENDED|ORAL"),
        make_drug(6, "BrandF 500 syrup", dosage_form="SYRUP",
                  equivalence_key="paracetamol|500mg|SYRUP|IMMEDIATE|ORAL"),
        make_drug(7, "BrandG stale", price_egp=10.0, compare_price_egp=1.0, price_stale=True,
                  equivalence_key=key),
        make_drug(8, "Ibuprofen 400", active_ingredient_key="ibuprofen",
                  active_ingredients=["ibuprofen"], strength_key="400mg",
                  equivalence_key="ibuprofen|400mg|TABLET|IMMEDIATE|ORAL"),
        make_drug(9, "Unparsed Strength", strength_key=None, strength_display=None,
                  equivalence_key=None, equivalence_status="NO_STRENGTH"),
        make_drug(10, "Lonely 250", active_ingredient_key="lonelydrug",
                  active_ingredients=["lonelydrug"], strength_key="250mg", category="other",
                  equivalence_key="lonelydrug|250mg|TABLET|IMMEDIATE|ORAL"),
        make_drug(11, "Excluded Row", in_core=False, equivalence_key=None,
                  equivalence_status="NO_FORM"),
        make_drug(12, "TestDrugX 500", active_ingredient_key="ingredient_x",
                  active_ingredients=["ingredient_x"], category="testcat",
                  equivalence_key="ingredient_x|500mg|TABLET|IMMEDIATE|ORAL"),
    ])
    db.add(SafetyFlag(flag_type="DO_NOT_CRUSH", match_ingredient_key="paracetamol",
                      match_release_type="EXTENDED", match_dosage_form="TABLET",
                      severity="CAUTION", message_ar="لا تسحق", message_en="Do not crush",
                      source="test", verification_status="PRELIMINARY"))
    db.add(DatasetMeta(id=1, schema_version=SCHEMA_VERSION, data_source="test-data",
                       data_updated_at=date(2026, 6, 1),
                       loaded_at=datetime(2026, 11, 1, tzinfo=timezone.utc), row_count=12,
                       core_count=11, excluded_count=1, flags_count=1,
                       source_sha256="0" * 64, source_files="dawai_core.csv",
                       version="test"))
    db.commit()


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    seed(session)
    yield session
    session.close()


@pytest.fixture()
def kb():
    from app.chat.triage.kb import load_kb

    return load_kb(FIXTURES, FIXTURES / "otc_ingredients.csv")


@pytest.fixture()
def retriever():
    from app.rag.cards import load_cards
    from app.rag.embedder import HashingEmbedder
    from app.rag.retriever import HybridRetriever
    from app.rag.store import SqliteStore

    emb = HashingEmbedder()
    store = SqliteStore(":memory:")
    store.reset(emb.name, emb.dim)
    chunks = load_cards(CARDS).chunks
    store.add(chunks, emb.embed([c.search_text for c in chunks]))
    return HybridRetriever(store, emb)


@pytest.fixture()
def client(db, kb, retriever):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.state.matcher = Matcher.from_session(db)
    app.state.triage_kb = kb
    app.state.retriever = retriever
    return TestClient(app, raise_server_exceptions=False)
