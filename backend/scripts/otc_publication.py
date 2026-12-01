"""Publish only approved OTC tables onto a copied catalog, then replace atomically.

No catalog rebuild, runtime write engine, global create_all, or medical sign-off occurs here.
"""

import hashlib
import json
import math
import os
import shutil
import sqlite3
import tempfile
import uuid
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import delete, or_, select, tuple_
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.schema import CreateTable

from app.chat.triage.otc_identity import identity_digest
from app.database import make_write_engine
from app.models import OtcLink, OtcProduct

from .otc_import_validation import (
    LINK_COLUMNS,
    PRODUCT_COLUMNS,
    boolean,
    file_sha256,
    number,
    read_csv,
    text,
    validate,
)

_OTC_TABLES = {"otc_products", "otc_links"}


def _quote(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _readonly(path: Path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _guard_journals(path: Path) -> None:
    for suffix in ("-wal", "-journal", "-shm"):
        sidecar = Path(str(path) + suffix)
        if sidecar.exists() and sidecar.stat().st_size:
            raise RuntimeError("Active SQLite journal detected; stop writers/checkpoint before offline publication")


def _core_snapshot(path: Path) -> dict:
    """Hash every non-OTC row and retain every original schema object exactly."""
    with closing(_readonly(path)) as connection:
        connection.execute("PRAGMA temp_store=MEMORY")
        schema = connection.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
        ).fetchall()
        schema = [row for row in schema if row[2] not in _OTC_TABLES]
        tables = {}
        for kind, name, _, _ in schema:
            if kind != "table":
                continue
            columns = [r[1] for r in connection.execute("PRAGMA table_xinfo(" + _quote(name) + ")") if not r[6]]
            digest = hashlib.sha256()
            query = "SELECT * FROM " + _quote(name)
            if columns:
                query += " ORDER BY " + ",".join(_quote(c) for c in columns)
            cursor = connection.execute(query)
            count = 0
            for row in cursor:
                values = [{"blob_hex": v.hex()} if isinstance(v, bytes) else v for v in row]
                digest.update(json.dumps(values, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode())
                digest.update(b"\n")
                count += 1
            tables[name] = {"count": count, "sha256": digest.hexdigest()}
        return {"schema": schema, "tables": tables}


def _float(value: str) -> float | None:
    parsed = number(value)
    if parsed is None:
        return None
    result = float(parsed)
    if not math.isfinite(result):
        raise ValueError("OTC numeric value cannot be represented safely")
    return result


def _product(row: dict) -> dict:
    required = ("otc_id", "trade_name", "ingredient_names", "form_group", "release_hint", "strength_raw", "source")
    if any(not text(row[key]) for key in required):
        raise ValueError("Reviewed OTC product has incomplete required source identity")
    value = {key: text(row[key]) for key in required}
    value.update({key: boolean(row[key]) for key in ("adult_ok", "pediatric_only", "as_in_leaflet", "needs_review")})
    value.update({key: _float(row[key]) for key in ("min_age_years", "max_age_years", "weight_min_kg")})
    duration = number(row["max_duration_days"])
    if duration is not None and (duration <= 0 or duration != duration.to_integral_value()):
        raise ValueError("OTC duration must be a positive integer when supplied")
    value["max_duration_days"] = int(duration) if duration is not None else None
    for key in ("sex_restriction", "review_reasons", "duplicate_of", "reviewed_by"):
        value[key] = text(row[key]) or None
    value["verification_status"] = row["verification_status"]
    value["reviewed_at"] = date.fromisoformat(row["reviewed_at"])
    return value


def _upsert(connection, table, values: list[dict], *, preserve_provenance: bool = False) -> None:
    keys = {c.name for c in table.primary_key.columns}
    update_columns = [c.name for c in table.columns if c.name not in keys]
    compared = [name for name in update_columns if name != "validated_catalog_sha256" or not preserve_provenance]
    for value in values:
        statement = insert(table).values(**value)
        statement = statement.on_conflict_do_update(
            index_elements=[c.name for c in table.primary_key.columns],
            set_={name: getattr(statement.excluded, name) for name in update_columns},
            where=or_(*(
                getattr(table.c, name).is_distinct_from(getattr(statement.excluded, name)) for name in compared
            )),
        )
        connection.execute(statement)


def publish_otc(products_path: Path, links_path: Path, database: Path, today: date | None = None) -> dict:
    """Apply approved CSV rows offline, preserving all non-OTC objects and data."""
    today = today or date.today()
    database = database.resolve(strict=True)
    _guard_journals(database)
    report = validate(products_path, links_path, database, today)
    before_hash = report["database_sha256_before"]
    products_source = read_csv(products_path, PRODUCT_COLUMNS)
    links_source = read_csv(links_path, LINK_COLUMNS)
    if not products_source or not links_source:
        raise ValueError("Empty OTC source files require explicit investigation; publication aborted")
    products = [_product(products_source[x["row_number"] - 2]) for x in report["products"] if x["publication_eligible"]]
    source_snapshot = _core_snapshot(database)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{database.name}.otc-", suffix=".db", dir=database.parent)
    os.close(descriptor)
    stage = Path(temporary)
    backup = database.with_name(
        f"{database.stem}.before-otc-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.db"
    )
    engine = None
    published = False
    try:
        with closing(_readonly(database)) as source, closing(sqlite3.connect(stage)) as destination:
            source.backup(destination)
        if file_sha256(database) != before_hash:
            raise RuntimeError("Catalog changed after validation; no publication occurred")
        if _core_snapshot(stage) != source_snapshot:
            raise RuntimeError("SQLite backup does not match validated catalog")
        shutil.copy2(stage, backup)
        with closing(_readonly(stage)) as connection:
            connection.row_factory = sqlite3.Row
            drugs = {r["id"]: dict(r) for r in connection.execute("SELECT * FROM drugs_normalized")}
        links = []
        for result in report["links"]:
            if not result["publication_eligible"]:
                continue
            row = links_source[result["row_number"] - 2]
            links.append({
                "otc_id": row["otc_id"], "product_id": result["drug_id"], "match_class": row["match_class"],
                "source": text(row["source"]), "verification_status": row["verification_status"],
                "needs_review": boolean(row["needs_review"]), "review_reasons": text(row["review_reasons"]) or None,
                "reviewed_by": text(row["reviewed_by"]), "reviewed_at": date.fromisoformat(row["reviewed_at"]),
                "catalog_identity_sha256": identity_digest(drugs[result["drug_id"]]),
                "validated_catalog_sha256": before_hash,
            })
        engine = make_write_engine(f"sqlite:///{stage.as_posix()}")
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            for model in (OtcProduct, OtcLink):
                model.__table__.create(connection, checkfirst=True)
                actual = connection.exec_driver_sql(
                    "SELECT sql FROM sqlite_schema WHERE type='table' AND name=?", (model.__tablename__,),
                ).scalar_one()
                expected = str(CreateTable(model.__table__).compile(dialect=engine.dialect))
                if " ".join(actual.split()) != " ".join(expected.split()):
                    raise RuntimeError(f"Existing {model.__tablename__} schema needs an explicit migration")
            _upsert(connection, OtcProduct.__table__, products)
            _upsert(connection, OtcLink.__table__, links, preserve_provenance=True)
            pairs = [(r["otc_id"], r["product_id"]) for r in links]
            if pairs:
                stale_links = delete(OtcLink).where(~tuple_(OtcLink.otc_id, OtcLink.product_id).in_(pairs))
            else:
                stale_links = delete(OtcLink)
            removed_links = connection.execute(stale_links).rowcount
            identifiers = [r["otc_id"] for r in products]
            stale_products = delete(OtcProduct).where(OtcProduct.otc_id.not_in(identifiers))
            removed_products = connection.execute(stale_products).rowcount
            counts = {
                "otc_products": connection.execute(select(OtcProduct.otc_id)).fetchall(),
                "otc_links": connection.execute(select(OtcLink.otc_id, OtcLink.product_id)).fetchall(),
            }
            if len(counts["otc_products"]) != len(products) or len(counts["otc_links"]) != len(links):
                raise RuntimeError("Published OTC counts differ from validated source rows")
        engine.dispose()
        engine = None
        with closing(_readonly(stage)) as connection:
            integrity = [r[0] for r in connection.execute("PRAGMA integrity_check")]
            foreign = connection.execute("PRAGMA foreign_key_check").fetchall()
        if integrity != ["ok"] or foreign:
            raise RuntimeError("Staged database failed integrity/foreign-key checks")
        if _core_snapshot(stage) != source_snapshot:
            raise RuntimeError("Non-OTC catalog data or schema changed; publication aborted")
        expected_sources = report["source_sha256"]
        if expected_sources != {"products": file_sha256(products_path), "links": file_sha256(links_path)}:
            raise RuntimeError("OTC source files changed during publication")
        _guard_journals(database)
        if file_sha256(database) != before_hash:
            raise RuntimeError("Catalog changed before atomic replacement; publication aborted")
        os.replace(stage, database)
        published = True
        with closing(_readonly(database)) as connection:
            actual_counts = {name: connection.execute('SELECT count(*) FROM ' + _quote(name)).fetchone()[0]
                             for name in sorted(_OTC_TABLES)}
            if actual_counts != {'otc_products': len(products), 'otc_links': len(links)}:
                raise RuntimeError('Published OTC counts changed during verification; inspect the backup and live DB')
        report.update({
            "mode": "atomic_offline_apply", "models_approval_pending": False, "published": True,
            "database": str(database), "backup": str(backup), "backup_sha256": file_sha256(backup),
            "database_sha256_after": file_sha256(database), "preserved_non_otc": source_snapshot,
            "integrity_check": integrity, "foreign_key_check": foreign,
            "loaded_products": len(products), "loaded_links": len(links),
            "removed_stale_otc_products": removed_products, "removed_stale_otc_links": removed_links,
            "schema_version": 2, "otc_schema_version": 1,
            "runtime_blockers": ["TRIAGE_REQUIRES_ACTUAL_PHARMACIST_REVIEW"],
        })
        return report
    finally:
        if engine is not None:
            engine.dispose()
        if not published:
            for suffix in ("", "-journal", "-wal", "-shm"):
                Path(str(stage) + suffix).unlink(missing_ok=True)
