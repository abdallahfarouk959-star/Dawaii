import csv
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker

from app.database import make_runtime_engine
from app.models import SCHEMA_VERSION, DatasetMeta, Drug, SafetyFlag
from scripts import normalize_db
from scripts.importers.base import REQUIRED_FORMAT_A_COLUMNS, ImporterError, detect
from scripts.importers.safety_csv import SAFETY_EMPTY_WARNING


def _base_row(**overrides) -> dict[str, str]:
    row = {col: "" for col in REQUIRED_FORMAT_A_COLUMNS}
    row.update(
        {
            "product_id": "abcdef0123456789",
            "name_en": "Panadol 500 mg",
            "name_ar": "بنادول 500 مجم",
            "active_ingredient_key": "paracetamol",
            "strength_display": "500 mg",
            "strength_key": "500mg",
            "dosage_form": "TABLET",
            "release_type": "IMMEDIATE",
            "release_assumed": "False",
            "route": "ORAL",
            "price_egp": "32.5",
            "price_missing": "False",
            "price_updated_at": "2026-11-01",
            "price_stale": "False",
            "savings_allowed": "True",
            "compare_basis": "PER_UNIT",
            "compare_price_egp": "3.25",
            "manufacturer": "Example Pharma",
            "category": "analgesic",
            "usage_ar": "مسكن للألم",
            "pharmacology_en": "Analgesic",
            "equivalence_key": "paracetamol|500mg|TABLET|IMMEDIATE|ORAL",
            "equivalence_status": "OK",
            "product_type": "MEDICINE",
            "unavailable_marker": "False",
            "possible_duplicate": "False",
            "needs_review": "False",
            "image_url": "https://pub-843223ddc562452ba36cfb7886363622.r2.dev/drugs/panadol.webp",
            "source_url": "https://example.invalid/1",
            "data_sources": "dwaprices",
        }
    )
    row.update(overrides)
    return row


def _write_csv(
    path: Path,
    rows: list[dict[str, str]],
    *,
    columns: tuple[str, ...] = REQUIRED_FORMAT_A_COLUMNS,
    encoding: str = "utf-8-sig",
) -> None:
    with path.open("w", encoding=encoding, newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(columns))
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def test_bom_prices_booleans_journal_mode_and_runtime_read(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai.db"

    _write_csv(
        in_dir / "dawai_core.csv",
        [
            _base_row(product_id="100000000001a000", name_en="Valid Price", price_egp="45.5"),
            _base_row(product_id="100000000002a000", name_en="Empty Price", price_egp=""),
            _base_row(product_id="100000000003a000", name_en="Zero Price", price_egp="0"),
            _base_row(product_id="100000000004a000", name_en="Neg Price", price_egp="-5"),
            _base_row(product_id="100000000005a000", name_en="Alpha Price", price_egp="abc"),
            _base_row(product_id="100000000006a000", name_en="Nan Price", price_egp="nan"),
            _base_row(
                product_id="100000000007a000",
                name_en="Unknown Release",
                release_type="WEIRD_RELEASE",
                price_stale="True",
                savings_allowed="False",
                unavailable_marker="True",
            ),
        ],
        encoding="utf-8-sig",
    )
    _write_csv(
        in_dir / "dawai_excluded.csv",
        [
            _base_row(
                product_id="200000000001b000",
                name_en="Excluded Item",
                equivalence_key="",
                equivalence_status="NOT_MEDICINE",
            )
        ],
        encoding="utf-8-sig",
    )

    rc = normalize_db.main(
        [
            "--input",
            str(in_dir),
            "--out",
            str(out_db),
            "--version",
            "2026-11-28",
            "--data-updated-at",
            "2026-11-28",
        ]
    )
    assert rc == 0
    assert out_db.is_file()
    assert not Path(f"{out_db}-wal").exists()
    assert not Path(f"{out_db}-shm").exists()

    ro_engine = make_runtime_engine(f"sqlite:///{out_db.as_posix()}")
    try:
        with ro_engine.connect() as conn:
            assert conn.execute(text("PRAGMA journal_mode")).scalar().lower() == "delete"
            assert conn.execute(text("PRAGMA integrity_check")).scalar().lower() == "ok"

        with sessionmaker(bind=ro_engine)() as session:
            drugs = {d.product_id: d for d in session.scalars(select(Drug)).all()}
            assert len(drugs) == 8
            assert drugs["100000000001a000"].price_egp == 45.5
            assert drugs["100000000001a000"].price_missing is False
            for pid in (
                "100000000002a000",
                "100000000003a000",
                "100000000004a000",
                "100000000005a000",
                "100000000006a000",
            ):
                assert drugs[pid].price_egp is None
                assert drugs[pid].price_missing is True

            weird = drugs["100000000007a000"]
            assert weird.release_type == "UNSPECIFIED"
            assert weird.price_stale is True
            assert weird.savings_allowed is False
            assert weird.unavailable is True

            assert drugs["200000000001b000"].in_core is False

            meta = session.get(DatasetMeta, 1)
            assert meta.schema_version == SCHEMA_VERSION
            assert meta.row_count == 8
            assert meta.core_count == 7
            assert meta.excluded_count == 1
            assert meta.flags_count == 0
            assert meta.source_files == "dawai_core.csv,dawai_excluded.csv"
            assert len(meta.source_sha256) == 64
    finally:
        ro_engine.dispose()


def test_id_collision_aborts(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai.db"

    # First 13 hex digits match ("abcdef0123456"), full product_id differs -> collision!
    _write_csv(
        in_dir / "dawai_core.csv",
        [
            _base_row(product_id="abcdef0123456aaa", name_en="Drug A"),
            _base_row(product_id="abcdef0123456bbb", name_en="Drug B"),
        ],
    )
    with pytest.raises(ImporterError, match="collision"):
        normalize_db.build_database(input_dir=in_dir, out_path=out_db, version="test")
    assert not out_db.exists()


def test_missing_required_column_names_the_column(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    cols = tuple(c for c in REQUIRED_FORMAT_A_COLUMNS if c != "equivalence_key")
    _write_csv(in_dir / "dawai_core.csv", [_base_row()], columns=cols)

    with pytest.raises(ImporterError, match="equivalence_key"):
        detect(in_dir)


def test_dwaprices_db_refused_read_only(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    db_file = in_dir / "dwaprices.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE medicines (id INT, name TEXT)")
    conn.commit()
    conn.close()
    before_bytes = db_file.read_bytes()

    with pytest.raises(ImporterError) as exc_info:
        detect(in_dir)
    msg = str(exc_info.value)
    assert "dwaprices.db detected" in msg
    assert "medicines" in msg
    assert db_file.read_bytes() == before_bytes


def test_unknown_folder_refused(tmp_path):
    in_dir = tmp_path / "unknown"
    in_dir.mkdir()
    (in_dir / "random.txt").write_text("hello", encoding="utf-8")

    with pytest.raises(ImporterError, match="random.txt"):
        detect(in_dir)


def test_out_inside_protected_directory_refused(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    _write_csv(in_dir / "dawai_core.csv", [_base_row()])

    proc_dir = tmp_path / "data" / "processed"
    proc_dir.mkdir(parents=True)
    with pytest.raises(ImporterError, match="Refusing"):
        normalize_db.validate_paths(in_dir, proc_dir / "dawai.db")

    inc_dir = tmp_path / "data" / "incoming"
    inc_dir.mkdir(parents=True)
    with pytest.raises(ImporterError, match="Refusing"):
        normalize_db.validate_paths(in_dir, inc_dir / "dawai.db")

    with pytest.raises(ImporterError, match="Refusing"):
        normalize_db.validate_paths(in_dir, in_dir / "dawai.db")


def test_atomic_publish_keeps_old_db_on_validation_failure(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai.db"

    _write_csv(in_dir / "dawai_core.csv", [_base_row(product_id="100000000001c000", name_en="Good")])
    assert normalize_db.main(["--input", str(in_dir), "--out", str(out_db), "--version", "v1"]) == 0
    original_bytes = out_db.read_bytes()

    # Now overwrite input with >0.5% invalid rows (missing name_en) -> must fail and leave v1 untouched
    _write_csv(
        in_dir / "dawai_core.csv",
        [
            _base_row(product_id="100000000001c000", name_en="Good"),
            _base_row(product_id="100000000002c000", name_en=""),
        ],
    )
    assert normalize_db.main(["--input", str(in_dir), "--out", str(out_db), "--version", "v2"]) == 1
    assert out_db.read_bytes() == original_bytes
    assert not list(tmp_path.glob(".dawai.db.tmp-*"))


def test_publish_permission_error_returns_exit_2_and_keeps_old_db(tmp_path, monkeypatch):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai.db"
    _write_csv(in_dir / "dawai_core.csv", [_base_row()])
    assert normalize_db.main(["--input", str(in_dir), "--out", str(out_db), "--version", "v1"]) == 0
    original_bytes = out_db.read_bytes()

    def deny_replace(_src, _dst):
        raise PermissionError("locked")

    monkeypatch.setattr(normalize_db.os, "replace", deny_replace)
    rc = normalize_db.main(["--input", str(in_dir), "--out", str(out_db), "--version", "v2"])
    assert rc == 2
    assert out_db.read_bytes() == original_bytes
    assert not list(tmp_path.glob(".dawai.db.tmp-*"))


def test_idempotent_ids_and_sha256(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    _write_csv(
        in_dir / "dawai_core.csv",
        [
            _base_row(product_id="9126575282055468", name_en="All-Digit Hex Hash"),
            _base_row(product_id="abcdef0123456789", name_en="Alpha"),
            _base_row(product_id="fedcba9876543210", name_en="Beta"),
            # Identical duplicate row is skipped deterministically
            _base_row(product_id="fedcba9876543210", name_en="Beta"),
        ],
    )
    out1 = tmp_path / "run1.db"
    out2 = tmp_path / "run2.db"
    rep1 = normalize_db.build_database(input_dir=in_dir, out_path=out1, version="2026-11-28")
    rep2 = normalize_db.build_database(input_dir=in_dir, out_path=out2, version="2026-11-28")

    assert rep1.source_sha256 == rep2.source_sha256
    assert rep1.duplicate_rows_skipped == 1

    e1 = make_runtime_engine(f"sqlite:///{out1.as_posix()}")
    e2 = make_runtime_engine(f"sqlite:///{out2.as_posix()}")
    try:
        with sessionmaker(bind=e1)() as s1, sessionmaker(bind=e2)() as s2:
            rows1 = [(d.id, d.product_id, d.name_en) for d in s1.scalars(select(Drug).order_by(Drug.id))]
            rows2 = [(d.id, d.product_id, d.name_en) for d in s2.scalars(select(Drug).order_by(Drug.id))]
            assert rows1 == rows2
    finally:
        e1.dispose()
        e2.dispose()


def test_confirmed_alias_build_preserves_raw_rows_and_filters_discovery_indexes(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai.db"
    core_path = in_dir / "dawai_core.csv"
    alias_path = in_dir / "manual_duplicate_aliases.csv"
    _write_csv(
        core_path,
        [
            _base_row(product_id="101", name_en="Panadol 500 mg 10 tabs", pack_size="10"),
            _base_row(
                product_id="102", name_en="PANADOL 500 MG 10 TABS.(N/A YET)",
                pack_size="10", data_sources="egyptian_drugs", possible_duplicate="True",
            ),
            # Missing package quantities must never become identity evidence via display fallbacks.
            _base_row(product_id="201", name_en="Panadol 500 mg syrup", dosage_form="SYRUP"),
            _base_row(
                product_id="202", name_en="PANADOL 500 MG SYRUP(N/A YET)",
                dosage_form="SYRUP", data_sources="egyptian_drugs", possible_duplicate="True",
            ),
            _base_row(product_id="303", name_en="Separate product", possible_duplicate="True"),
        ],
        columns=(*REQUIRED_FORMAT_A_COLUMNS, "pack_size"),
    )

    without_review = normalize_db.build_database(input_dir=in_dir, out_path=out_db, version="test")
    assert without_review.confirmed_duplicates == 1
    with closing(sqlite3.connect(out_db)) as conn:
        assert {row[0] for row in conn.execute("SELECT id FROM v_drugs_clean")} == {101, 201, 202, 303}

    _write_csv(
        alias_path,
        [{"duplicate_product_id": "202", "canonical_product_id": "201", "reason": "REVIEWED_SOURCE_ALIAS"}],
        columns=("duplicate_product_id", "canonical_product_id", "reason"),
    )
    report = normalize_db.build_database(input_dir=in_dir, out_path=out_db, version="test")
    expected_hash = hashlib.sha256(core_path.read_bytes() + alias_path.read_bytes()).hexdigest()
    assert report.total == report.core == 5
    assert report.excluded == report.duplicate_rows_skipped == 0
    assert report.confirmed_duplicates == 2
    assert report.source_files == ["dawai_core.csv", "manual_duplicate_aliases.csv"]
    assert report.source_sha256 == expected_hash != without_review.source_sha256

    with closing(sqlite3.connect(out_db)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert {row[0] for row in conn.execute("SELECT id FROM drugs_normalized")} == {101, 102, 201, 202, 303}
        assert conn.execute("SELECT name_en FROM drugs_normalized WHERE id = 102").fetchone() == (
            "PANADOL 500 MG 10 TABS.(N/A YET)",
        )
        assert conn.execute(
            "SELECT duplicate_drug_id, canonical_drug_id, reason FROM drug_duplicate_aliases ORDER BY 1"
        ).fetchall() == [(102, 101, "EXACT_PRODUCT_IDENTITY"), (202, 201, "REVIEWED_SOURCE_ALIAS")]
        assert {row[0] for row in conn.execute("SELECT id FROM v_drugs_clean")} == {101, 201, 303}
        assert {row[0] for row in conn.execute("SELECT drug_id FROM drugs_fts")} == {101, 201, 303}
        assert {row[0] for row in conn.execute(
            "SELECT drug_id FROM drugs_fts WHERE drugs_fts MATCH 'panadol'"
        )} == {101, 201}
        assert conn.execute(
            "SELECT schema_version, row_count, core_count, source_files, source_sha256 FROM dataset_meta"
        ).fetchone() == (SCHEMA_VERSION, 5, 5, ",".join(report.source_files), expected_hash)


def test_conflicting_reviewed_alias_keeps_existing_database_unchanged(tmp_path):
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    out_db = tmp_path / "dawai.db"
    _write_csv(
        in_dir / "dawai_core.csv",
        [
            _base_row(product_id="101", name_en="Panadol 500 mg"),
            _base_row(product_id="102", name_en="Panadol 250 mg", strength_key="250mg"),
        ],
    )
    normalize_db.build_database(input_dir=in_dir, out_path=out_db, version="valid")
    original_bytes = out_db.read_bytes()
    _write_csv(
        in_dir / "manual_duplicate_aliases.csv",
        [{"duplicate_product_id": "102", "canonical_product_id": "101", "reason": "INVALID_REVIEW"}],
        columns=("duplicate_product_id", "canonical_product_id", "reason"),
    )
    with pytest.raises(ImporterError, match="conflicting product identity"):
        normalize_db.build_database(input_dir=in_dir, out_path=out_db, version="invalid")
    assert out_db.read_bytes() == original_bytes
    assert not list(tmp_path.glob(".dawai.db.tmp-*"))


def test_empty_safety_csv_warns_and_loads_zero_flags(tmp_path, capsys):
    in_dir = tmp_path / "in"
    safety_dir = tmp_path / "safety"
    in_dir.mkdir()
    safety_dir.mkdir()
    out_db = tmp_path / "dawai.db"

    _write_csv(in_dir / "dawai_core.csv", [_base_row()])
    (safety_dir / "nti_substances.csv").write_text(
        "match_ingredient_key,message_ar,message_en,source,verification_status\n",
        encoding="utf-8-sig",
    )

    rc = normalize_db.main(
        ["--input", str(in_dir), "--out", str(out_db), "--safety-dir", str(safety_dir)]
    )
    assert rc == 0
    captured = capsys.readouterr()
    assert SAFETY_EMPTY_WARNING in captured.out


def test_safety_csv_valid_and_invalid_enum_rejection(tmp_path):
    in_dir = tmp_path / "in"
    safety_dir = tmp_path / "safety"
    in_dir.mkdir()
    safety_dir.mkdir()
    out_db = tmp_path / "dawai.db"

    _write_csv(in_dir / "dawai_core.csv", [_base_row()])

    # Invalid enum -> rejected
    (safety_dir / "nti_substances.csv").write_text(
        "match_ingredient_key,message_ar,message_en,source,verification_status,severity\n"
        "warfarin,تنبيه,Caution,ISMP,UNVERIFIED,CAUTION\n",
        encoding="utf-8-sig",
    )
    with pytest.raises(ImporterError, match="verification_status"):
        normalize_db.build_database(
            input_dir=in_dir, out_path=out_db, version="test", safety_dir=safety_dir
        )

    # Valid safety CSV -> loads cleanly with no warning
    (safety_dir / "nti_substances.csv").write_text(
        "match_ingredient_key,message_ar,message_en,source,verification_status,severity\n"
        "warfarin,تنبيه مهم,Important notice,Team NTI,PHARMACIST_REVIEWED,CAUTION\n",
        encoding="utf-8-sig",
    )
    (safety_dir / "ismp_do_not_crush.csv").write_text(
        "match_ingredient_key,message_ar,message_en,source,verification_status,match_release_type,match_dosage_form,severity\n"
        "paracetamol,لا يسحق,Do not crush,ISMP,PRELIMINARY,EXTENDED,TABLET,INFO\n",
        encoding="utf-8-sig",
    )
    rep = normalize_db.build_database(
        input_dir=in_dir, out_path=out_db, version="test", safety_dir=safety_dir
    )
    assert rep.flags == 2
    assert rep.warnings == []

    ro_engine = make_runtime_engine(f"sqlite:///{out_db.as_posix()}")
    try:
        with sessionmaker(bind=ro_engine)() as session:
            flags = session.scalars(select(SafetyFlag)).all()
            assert {f.flag_type for f in flags} == {"NTI", "DO_NOT_CRUSH"}
    finally:
        ro_engine.dispose()
