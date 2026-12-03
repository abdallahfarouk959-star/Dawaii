"""Audit catalog/RAG coverage without changing the source data files.

Run from the repository root with the project environment::

    .venv/Scripts/python.exe scripts/audit_rag_catalog.py \
        --out data/safety/rag_catalog_audit_20261201.json

Only the explicitly requested --out file is written. SQLite inputs are opened
with mode=ro, immutable=1, and query_only=ON. A nonempty WAL is rejected because
an immutable connection would otherwise ignore its uncheckpointed changes.
"""

from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METADATA_FIELDS = (
    "drug_id", "product_id", "name_ar", "name_en", "active_ingredient_key",
    "ingredients", "strength_display", "dosage_form", "release_type", "route",
    "category", "manufacturer", "price_egp", "old_price_egp", "price_updated_at",
    "price_stale", "price_source", "barcode", "dispensing_status",
    "safety_flag_types", "in_core", "image_url", "therapeutic_uses",
    "usage_source", "pharmacology_source",
)


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path.resolve())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint(path: Path) -> dict:
    return {"path": relative(path), "bytes": path.stat().st_size, "sha256": sha256(path)}


def readonly(path: Path) -> sqlite3.Connection:
    wal = Path(str(path) + "-wal")
    if wal.exists() and wal.stat().st_size:
        raise RuntimeError(f"Refusing immutable audit of database with nonempty WAL: {wal}")
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def percentage(count: int, total: int) -> float:
    return round(count * 100 / total, 6) if total else 0.0


def coverage(keys: set[str], product_ingredients: dict[int, set[str]],
             catalog: dict[int, dict]) -> dict:
    any_ids = {drug_id for drug_id, ingredients in product_ingredients.items()
               if ingredients & keys}
    all_ids = {drug_id for drug_id, ingredients in product_ingredients.items()
               if ingredients and ingredients <= keys}
    core_total = sum(bool(row["in_core"]) for row in catalog.values())
    total = len(catalog)
    return {
        "ingredient_key_count": len(keys),
        "products_any_ingredient": len(any_ids),
        "products_any_ingredient_pct_of_catalog": percentage(len(any_ids), total),
        "products_all_known_ingredients": len(all_ids),
        "products_all_known_ingredients_pct_of_catalog": percentage(len(all_ids), total),
        "core_products_any_ingredient": sum(bool(catalog[i]["in_core"]) for i in any_ids),
        "core_products_all_known_ingredients": sum(bool(catalog[i]["in_core"]) for i in all_ids),
        "core_product_denominator": core_total,
        "catalog_product_denominator": total,
        "all_rule_excludes_products_without_ingredient_rows": True,
    }


def audit_jsonl(path: Path, catalog: dict[int, dict], compressed: bool = False) -> dict:
    opener = gzip.open if compressed else open
    ids: collections.Counter = collections.Counter()
    document_drug_ids: collections.Counter = collections.Counter()
    product_ids: collections.Counter = collections.Counter()
    fields: collections.Counter = collections.Counter()
    metadata_fields: collections.Counter = collections.Counter()
    present: collections.Counter = collections.Counter()
    distributions = {key: collections.Counter() for key in (
        "in_core", "usage_source", "pharmacology_source", "dispensing_status")}
    mismatch = collections.Counter({key: 0 for key in METADATA_FIELDS})
    text_hashes: set[str] = set()
    active_keys: set[str] = set()
    invalid: list[dict] = []
    lines = blanks = records = empty_text = empty_metadata = 0
    text_total = 0
    text_min: int | None = None
    text_max = 0
    decoded_bytes = 0
    decompressed_hash = hashlib.sha256()
    with opener(path, "rb") as source:
        for line_number, raw_line in enumerate(source, 1):
            lines += 1
            decoded_bytes += len(raw_line)
            decompressed_hash.update(raw_line)
            if not raw_line.strip():
                blanks += 1
                continue
            try:
                doc = json.loads(raw_line)
                if not isinstance(doc, dict):
                    raise TypeError("record is not an object")
            except (TypeError, ValueError, UnicodeDecodeError) as error:
                invalid.append({"line": line_number, "error": str(error)})
                continue
            records += 1
            fields.update(doc.keys())
            ids[doc.get("id")] += 1
            text = doc.get("text")
            if not isinstance(text, str) or not text.strip():
                empty_text += 1
            if isinstance(text, str):
                text_hashes.add(hashlib.sha256(text.encode("utf-8")).hexdigest())
                length = len(text)
                text_total += length
                text_min = length if text_min is None else min(text_min, length)
                text_max = max(text_max, length)
            metadata = doc.get("metadata")
            if not isinstance(metadata, dict):
                empty_metadata += 1
                continue
            metadata_fields.update(metadata.keys())
            for key, value in metadata.items():
                if value is not None and value != "" and value != []:
                    present[key] += 1
            for key, counter in distributions.items():
                counter[str(metadata.get(key))] += 1
            drug_id = metadata.get("drug_id")
            document_drug_ids[drug_id] += 1
            product_ids[metadata.get("product_id")] += 1
            if metadata.get("active_ingredient_key"):
                active_keys.add(metadata["active_ingredient_key"])
            row = catalog.get(drug_id)
            if row is None:
                continue
            for key in METADATA_FIELDS:
                if key == "safety_flag_types":
                    continue  # This is derived by the exporter, not a direct product column.
                expected = row["id"] if key == "drug_id" else (
                    json.loads(row["active_ingredients"]) if key == "ingredients" else (
                        json.loads(row[key]) if key == "therapeutic_uses" else row[key]))
                if metadata.get(key) != expected:
                    mismatch[key] += 1
            if doc.get("id") != f"drug_{drug_id}":
                mismatch["document_id_format"] += 1
    db_ids = set(catalog)
    doc_ids = set(document_drug_ids)
    db_product_ids = {row["product_id"] for row in catalog.values()}
    return {
        "path": relative(path), "physical_lines": lines, "blank_lines": blanks,
        "valid_records": records, "invalid_records": len(invalid),
        "invalid_record_examples": invalid[:20], "top_level_field_occurrences": dict(fields),
        "unique_document_ids": len(ids), "duplicate_document_ids": sum(v - 1 for v in ids.values()),
        "unique_metadata_drug_ids": len(document_drug_ids),
        "unique_metadata_product_ids": len(product_ids),
        "unique_text_sha256": len(text_hashes), "empty_or_invalid_texts": empty_text,
        "invalid_metadata_objects": empty_metadata,
        "metadata_field_occurrences": dict(metadata_fields),
        "metadata_nonempty_counts": dict(present),
        "metadata_nonempty_pct_of_catalog": {k: percentage(v, len(catalog)) for k, v in present.items()},
        "metadata_distributions": {key: dict(value) for key, value in distributions.items()},
        "metadata_active_ingredient_key_distinct_nonempty": len(active_keys),
        "metadata_direct_field_mismatch_counts": dict(mismatch),
        "safety_flag_types_not_compared_to_direct_product_column": True,
        "missing_catalog_drug_ids": sorted(db_ids - doc_ids),
        "extra_document_drug_ids": sorted(doc_ids - db_ids, key=str),
        "missing_catalog_product_ids": sorted(db_product_ids - set(product_ids)),
        "extra_document_product_ids": sorted(set(product_ids) - db_product_ids, key=str),
        "catalog_product_id_set_exact_match": db_product_ids == set(product_ids),
        "catalog_drug_id_set_exact_match": db_ids == doc_ids,
        "catalog_coverage_pct": percentage(len(db_ids & doc_ids), len(catalog)),
        "text_length_characters": {"min": text_min, "max": text_max,
                                   "mean": round(text_total / records, 6) if records else 0},
        "decompressed_bytes": decoded_bytes,
        "decompressed_sha256": decompressed_hash.hexdigest(),
    }


def build_audit(catalog_path: Path, jsonl_path: Path, gzip_path: Path, rag_path: Path) -> dict:
    inputs = (catalog_path, jsonl_path, gzip_path, rag_path)
    before = {relative(path): fingerprint(path) for path in inputs}
    with closing(readonly(catalog_path)) as connection:
        catalog = {row["id"]: dict(row) for row in connection.execute("SELECT * FROM drugs_normalized")}
        ingredient_rows = connection.execute("SELECT drug_id, ingredient_key FROM drug_ingredients").fetchall()
        distinct_ingredient_count = connection.execute(
            "SELECT COUNT(DISTINCT ingredient_key) FROM drug_ingredients").fetchone()[0]
        total_ingredient_rows = connection.execute("SELECT COUNT(*) FROM drug_ingredients").fetchone()[0]
        catalog_integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        dataset_meta = [dict(row) for row in connection.execute("SELECT * FROM dataset_meta")]
        top = connection.execute(
            "SELECT ingredient_key, COUNT(DISTINCT drug_id) AS product_count "
            "FROM drug_ingredients GROUP BY ingredient_key "
            "ORDER BY product_count DESC, ingredient_key ASC LIMIT 200").fetchall()
    product_ingredients: dict[int, set[str]] = collections.defaultdict(set)
    for row in ingredient_rows:
        if row["drug_id"] not in catalog:
            raise ValueError("drug_ingredients contains a product ID absent from drugs_normalized")
        product_ingredients[row["drug_id"]].add(row["ingredient_key"])
    with closing(readonly(rag_path)) as connection:
        rag_meta = dict(connection.execute("SELECT key, value FROM meta").fetchall())
        rag_keys = {row[0] for row in connection.execute(
            "SELECT DISTINCT ingredient_key FROM chunks WHERE ingredient_key IS NOT NULL")}
        rag_counts = dict(connection.execute(
            "SELECT ingredient_key, COUNT(*) FROM chunks GROUP BY ingredient_key").fetchall())
        chunk_count = connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        fts_count = connection.execute("SELECT COUNT(*) FROM chunks_fts").fetchone()[0]
        unsigned = connection.execute(
            "SELECT COUNT(*) FROM chunks WHERE reviewed_by IS NULL OR trim(reviewed_by) = '' "
            "OR reviewed_at IS NULL OR trim(reviewed_at) = ''").fetchone()[0]
        vector_lengths = [dict(row) for row in connection.execute(
            "SELECT length(vector) AS bytes, COUNT(*) AS chunks FROM chunks GROUP BY length(vector)")]
        rag_integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    jsonl = audit_jsonl(jsonl_path, catalog)
    gz = audit_jsonl(gzip_path, catalog, compressed=True)
    all_catalog_keys = {row["ingredient_key"] for row in ingredient_rows}
    top_keys = {row["ingredient_key"] for row in top}
    top_rows = [{"rank": index, "ingredient_key": row["ingredient_key"],
                 "product_count": row["product_count"],
                 "pct_of_catalog_products": percentage(row["product_count"], len(catalog))}
                for index, row in enumerate(top, 1)]
    after = {relative(path): fingerprint(path) for path in inputs}
    result = {
        "audit_version": 1,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "source_access": {
            "database_uri_options": "mode=ro&immutable=1", "query_only": True,
            "nonempty_wal_policy": "reject to avoid ignoring uncheckpointed changes",
            "source_files_written": False, "source_files_unchanged": before == after,
            "input_fingerprints_before": before, "input_fingerprints_after": after,
        },
        "catalog": {
            "database": relative(catalog_path), "integrity_check": catalog_integrity,
            "product_count": len(catalog),
            "core_product_count": sum(bool(row["in_core"]) for row in catalog.values()),
            "excluded_product_count": sum(not row["in_core"] for row in catalog.values()),
            "drug_ingredients_row_count": total_ingredient_rows,
            "distinct_ingredient_key_count": distinct_ingredient_count,
            "distinct_product_active_ingredient_key_nonnull_count": len({
                row["active_ingredient_key"] for row in catalog.values()
                if row["active_ingredient_key"] is not None}),
            "products_with_ingredient_rows": len(product_ingredients),
            "products_without_ingredient_rows": len(catalog) - len(product_ingredients),
            "dataset_meta": dataset_meta,
        },
        "jsonl": jsonl, "gzip": gz,
        "gzip_payload_equals_jsonl_bytes": (
            gz["decompressed_sha256"] == before[relative(jsonl_path)]["sha256"]
            and gz["decompressed_bytes"] == before[relative(jsonl_path)]["bytes"]),
        "reviewed_knowledge_index": {
            "database": relative(rag_path), "integrity_check": rag_integrity,
            "meta": rag_meta, "chunk_count": chunk_count, "fts_row_count": fts_count,
            "distinct_ingredient_key_count": len(rag_keys),
            "ingredient_chunk_counts": dict(sorted(rag_counts.items())),
            "unsigned_chunks": unsigned, "vector_byte_lengths": vector_lengths,
            "catalog_ingredient_keys_present": len(rag_keys & all_catalog_keys),
            "ingredient_keys_absent_from_catalog": sorted(rag_keys - all_catalog_keys),
            "pct_of_catalog_distinct_ingredient_keys": percentage(
                len(rag_keys & all_catalog_keys), distinct_ingredient_count),
            "product_coverage_by_ingredient_key": coverage(rag_keys, product_ingredients, catalog),
        },
        "top_200": {
            "ordering": "COUNT(DISTINCT drug_id) DESC, ingredient_key ASC",
            "denominator": "all drugs_normalized products, including non-core products",
            "rows": top_rows, "product_coverage": coverage(top_keys, product_ingredients, catalog),
        },
        "interpretation": {
            "catalog_coverage": "JSONL document-ID/product-ID coverage of catalog rows; not clinical completeness.",
            "knowledge_coverage": (
                "Exact ingredient-key presence in existing rag.db chunks; "
                "not proof of full clinical review or suitability for an individual product."
            ),
            "any_rule": "Product has at least one ingredient row whose exact key exists in the selected key set.",
            "all_rule": (
                "Product has at least one ingredient row and every known ingredient key "
                "exists in the selected key set."
            ),
            "top_200_percentages_overlap": (
                "A combination product can occur under several keys, "
                "so row percentages must not be summed."
            ),
            "active_ingredient_key_warning": (
                "Product-level composite keys differ from atomic drug_ingredients.ingredient_key; "
                "counts are intentionally separate."
            ),
            "merge_policy": (
                "Audit only; no import into rag.db. "
                "Catalog descriptions must not inherit reviewed clinical-card status."
            ),
        },
    }
    if not result["source_access"]["source_files_unchanged"]:
        raise RuntimeError("An input file changed during the audit; rerun against a stable snapshot")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-db", type=Path, default=ROOT / "data/dawai.db")
    parser.add_argument("--jsonl", type=Path, default=ROOT / "data/processed/rag_documents.jsonl")
    parser.add_argument("--gzip", type=Path, default=ROOT / "data/processed/rag_documents.jsonl.gz")
    parser.add_argument("--rag-db", type=Path, default=ROOT / "backend/rag.db")
    parser.add_argument("--out", type=Path, help="Write the audit JSON here; otherwise print it")
    args = parser.parse_args()
    inputs = [args.catalog_db.resolve(), args.jsonl.resolve(), args.gzip.resolve(), args.rag_db.resolve()]
    if args.out and args.out.resolve() in inputs:
        parser.error("--out must not overwrite any input file")
    result = build_audit(*inputs)
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8", newline="\n")
        print(json.dumps({"output": relative(args.out),
                          "source_files_unchanged": result["source_access"]["source_files_unchanged"],
                          "catalog_products": result["catalog"]["product_count"],
                          "distinct_ingredient_keys": result["catalog"]["distinct_ingredient_key_count"],
                          "jsonl_records": result["jsonl"]["valid_records"],
                          "rag_chunks": result["reviewed_knowledge_index"]["chunk_count"],
                          "rag_ingredients": result["reviewed_knowledge_index"]["distinct_ingredient_key_count"]}))
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
