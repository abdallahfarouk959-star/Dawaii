from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateTable

from app.database import Base, make_write_engine
from app.models import SCHEMA_VERSION, DatasetMeta, Drug, SafetyFlag
from tests.conftest import make_drug


@pytest.fixture()
def write_session(tmp_path):
    url = f"sqlite:///{(tmp_path / 'models.db').as_posix()}"
    engine = make_write_engine(url)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session, engine
    finally:
        session.close()
        engine.dispose()


def test_schema_version_constant():
    assert SCHEMA_VERSION == 2


def test_required_indexes_and_unique_product_id(write_session):
    _, engine = write_session
    inspector = inspect(engine)

    drug_indexes = inspector.get_indexes("drugs_normalized")
    indexed_cols = {tuple(idx["column_names"]) for idx in drug_indexes}
    for required in (
        ("name_normalized",),
        ("active_ingredient_key",),
        ("equivalence_key",),
        ("category",),
        ("product_id",),
    ):
        assert required in indexed_cols

    product_id_unique = any(
        idx["column_names"] == ["product_id"] and idx["unique"] for idx in drug_indexes
    )
    assert product_id_unique is True

    flag_indexes = inspector.get_indexes("patient_safety_flags")
    flag_indexed_cols = {tuple(idx["column_names"]) for idx in flag_indexes}
    assert ("match_ingredient_key",) in flag_indexed_cols


def test_drug_price_constraints(write_session):
    session, _ = write_session

    # Zero price is forbidden
    session.add(make_drug(101, "Zero Price", price_egp=0.0, price_missing=False))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    # Negative price is forbidden
    session.add(make_drug(102, "Neg Price", price_egp=-12.5, price_missing=False))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    # price_missing=False with NULL price is forbidden
    d_inconsistent_null = make_drug(103, "Null Not Missing", price_egp=10.0, price_missing=False)
    d_inconsistent_null.price_egp = None
    session.add(d_inconsistent_null)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    # price_missing=True with non-NULL price is forbidden
    session.add(make_drug(104, "Missing With Price", price_egp=15.0, price_missing=True))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    # Valid rows: positive price with price_missing=False, and NULL price with price_missing=True
    session.add(make_drug(105, "Valid Priced", price_egp=25.5, price_missing=False))
    session.add(make_drug(106, "Valid Missing", price_egp=None, price_missing=True))
    session.commit()
    assert session.get(Drug, 105).price_egp == 25.5
    assert session.get(Drug, 106).price_egp is None
    assert session.get(Drug, 106).price_missing is True


def test_drug_release_type_and_unique_product_id_constraints(write_session):
    session, _ = write_session

    session.add(make_drug(201, "Bad Release", release_type="FAST"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    session.add(make_drug(202, "Unique First", product_id="dup_hash"))
    session.commit()
    session.add(make_drug(203, "Unique Second", product_id="dup_hash"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_safety_flag_constraints(write_session):
    session, _ = write_session

    base_kwargs = dict(
        flag_type="NTI",
        match_ingredient_key="warfarin",
        severity="CAUTION",
        message_ar="تنبيه",
        message_en="Caution",
        source="team-list",
        verification_status="PRELIMINARY",
    )

    session.add(SafetyFlag(**{**base_kwargs, "flag_type": "OTHER"}))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    session.add(SafetyFlag(**{**base_kwargs, "severity": "CRITICAL"}))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    session.add(SafetyFlag(**{**base_kwargs, "verification_status": "UNVERIFIED"}))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    session.add(SafetyFlag(**base_kwargs))
    session.add(
        SafetyFlag(
            **{
                **base_kwargs,
                "flag_type": "DO_NOT_CRUSH",
                "severity": "INFO",
                "verification_status": "PHARMACIST_REVIEWED",
            }
        )
    )
    session.commit()


def test_dataset_meta_fields_and_utc_loaded_at(write_session):
    session, _ = write_session

    # Naive datetime is rejected
    session.add(
        DatasetMeta(
            id=1,
            schema_version=SCHEMA_VERSION,
            data_source="unit-test",
            loaded_at=datetime(2026, 11, 28, 12, 0, 0),
            row_count=10,
            core_count=8,
            excluded_count=2,
            flags_count=0,
            source_sha256="a" * 64,
            source_files="dawai_core.csv,dawai_excluded.csv",
            version="2026-11-28",
        )
    )
    with pytest.raises(StatementError):
        session.commit()
    session.rollback()

    # Non-UTC tz-aware datetime is normalized and round-tripped as UTC
    cairo_tz = timezone(timedelta(hours=2))
    loaded = datetime(2026, 11, 28, 14, 30, 0, tzinfo=cairo_tz)
    session.add(
        DatasetMeta(
            id=1,
            schema_version=SCHEMA_VERSION,
            data_source="unit-test",
            license_note="UNRESOLVED",
            data_updated_at=date(2026, 11, 28),
            loaded_at=loaded,
            row_count=10,
            core_count=8,
            excluded_count=2,
            flags_count=0,
            source_sha256="b" * 64,
            source_files="dawai_core.csv,dawai_excluded.csv",
            version="2026-11-28",
        )
    )
    session.commit()
    session.expire_all()

    meta = session.get(DatasetMeta, 1)
    assert meta.schema_version == SCHEMA_VERSION
    assert meta.source_sha256 == "b" * 64
    assert meta.source_files == "dawai_core.csv,dawai_excluded.csv"
    assert meta.core_count == 8
    assert meta.excluded_count == 2
    assert meta.flags_count == 0
    assert meta.loaded_at.tzinfo == timezone.utc
    assert meta.loaded_at == datetime(2026, 11, 28, 12, 30, 0, tzinfo=timezone.utc)


def test_models_compile_cleanly_for_sqlite_and_postgresql():
    for table in Base.metadata.sorted_tables:
        sqlite_ddl = str(CreateTable(table).compile(dialect=sqlite.dialect()))
        pg_ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        assert table.name in sqlite_ddl
        assert table.name in pg_ddl
