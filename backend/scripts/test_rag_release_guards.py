"""Behavioral checks for draft isolation and safe index publication.

Run alongside the entire suite: python -m pytest tests scripts/test_rag_release_guards.py.
These checks live in the explicitly owned scripts scope; existing tests are untouched.
"""

import hashlib
import sys
from pathlib import Path

import pytest

from app.config import Settings
from app.rag.bootstrap import build_retriever
from app.rag.cards import load_cards, parse_card
from app.rag.policy import lint_text
from app.rag.store import SqliteStore
from scripts.build_index import main as build_index


def _card(path: Path, *, status: str = "DRAFT", body: str = "Plain general information.") -> Path:
    path.write_text(
        "---\nactive_ingredient_key: example\nstatus: " + status
        + '\nreviewed_by: "test reviewer"\nreviewed_at: "2026-12-01"\n'
        + 'sources:\n  - name: "synthetic test only"\n---\n## What it is used for\n' + body + "\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("text", [
    "Information 7", "Information \u0667", "Information \u06f7", "Information mg",
    "Information ml", "\u0645\u062c\u0645", "\u0645\u0644", "twice daily",
    "pregnancy advice", "breastfeeding advice", "children advice", "dosage guidance",
    "\u062c\u0631\u0639\u0629", "\u0644\u0648 \u062d\u0627\u0645\u0644",
    "\u0627\u0644\u062d\u0648\u0627\u0645\u0644", "\u0644\u0644\u0631\u0636\u0627\u0639\u0629",
    "\u0627\u0644\u062a\u062f\u0627\u062e\u0644\u0627\u062a", "\u0628\u0627\u0644\u062c\u0631\u0639\u0629",
    "\u0645\u0639\u0644\u0648\u0645\u0627\u062a \u0644\u0637\u0641\u0644\u0643",
])
def test_restricted_patient_text_is_rejected(text):
    assert lint_text(text)


def test_draft_cannot_publish_even_with_reviewer_fields(tmp_path):
    card = _card(tmp_path / "example.md")
    chunks, errors, skipped = parse_card(card)
    assert skipped and not chunks and not errors
    chunks, errors, skipped = parse_card(card, allow_unreviewed=True)
    assert chunks and not errors and not skipped
    assert all(c.reviewed_by == "UNREVIEWED" and c.reviewed_at == "" for c in chunks)


def test_draft_in_either_review_field_blocks_publication(tmp_path):
    path = _card(tmp_path / "example.md", status='""\nreview_status: DRAFT')
    chunks, errors, skipped = parse_card(path)
    assert skipped and not errors and not chunks


def test_readme_is_documentation_not_a_card(tmp_path):
    (tmp_path / "README.md").write_text("Documentation, without front matter.", encoding="utf-8")
    _card(tmp_path / "example.md", status="REVIEWED")
    loaded = load_cards(tmp_path)
    assert not loaded.errors and len(loaded.chunks) == 1


@pytest.mark.parametrize("front", ["[wrong, shape]", "sources: [", "sources: [null]"])
def test_malformed_metadata_fails_closed(tmp_path, front):
    path = tmp_path / "example.md"
    path.write_text("---\n" + front + "\n---\n## Uses\nGeneral information.\n", encoding="utf-8")
    chunks, errors, _ = parse_card(path, allow_unreviewed=True)
    assert not chunks and errors


def test_invalid_build_preserves_existing_index(tmp_path, monkeypatch):
    cards = tmp_path / "cards"
    cards.mkdir()
    _card(cards / "bad.md", status="REVIEWED", body="Forbidden 500 mg.")
    target = tmp_path / "rag.db"
    target.write_bytes(b"existing index remains untouched")
    original = hashlib.sha256(target.read_bytes()).hexdigest()
    monkeypatch.setattr(sys, "argv", ["build_index", "--cards", str(cards), "--out", str(target)])
    assert build_index() == 1
    assert hashlib.sha256(target.read_bytes()).hexdigest() == original


def test_all_draft_default_build_preserves_existing_index(tmp_path, monkeypatch):
    cards = tmp_path / "cards"
    cards.mkdir()
    _card(cards / "draft.md")
    target = tmp_path / "rag.db"
    target.write_bytes(b"existing index remains untouched")
    monkeypatch.setattr(sys, "argv", ["build_index", "--cards", str(cards), "--out", str(target)])
    assert build_index() == 1
    assert target.read_bytes() == b"existing index remains untouched"


def test_draft_preview_needs_explicit_development_opt_in(tmp_path):
    path = tmp_path / "rag.db"
    store = SqliteStore(path)
    store.reset("hash-1024", 1024)
    store.conn.execute("INSERT INTO meta VALUES ('has_unreviewed', '1')")
    store.conn.commit()
    store.conn.close()
    default = Settings(_env_file=None, env="development", rag_db_path=str(path))
    assert build_retriever(default) is None
    explicit = Settings(_env_file=None, env="development", rag_db_path=str(path), allow_unreviewed_rules=True)
    retriever = build_retriever(explicit)
    assert retriever is not None
    retriever.store.conn.close()
    production = Settings(_env_file=None, env="production", rag_db_path=str(path), allow_unreviewed_rules=True)
    with pytest.raises(RuntimeError, match="unreviewed"):
        build_retriever(production)


@pytest.mark.parametrize("marker", [None, "true", "unknown"])
def test_invalid_index_review_marker_does_not_enable_rag(tmp_path, marker):
    path = tmp_path / "rag.db"
    store = SqliteStore(path)
    store.reset("hash-1024", 1024)
    if marker is not None:
        store.conn.execute("INSERT INTO meta VALUES ('has_unreviewed', ?)", (marker,))
        store.conn.commit()
    store.conn.close()
    assert build_retriever(Settings(_env_file=None, rag_db_path=str(path))) is None


def test_reviewed_marker_cannot_override_unsigned_chunk(tmp_path):
    path = tmp_path / "rag.db"
    store = SqliteStore(path)
    store.reset("hash-1024", 1024)
    store.conn.execute("INSERT INTO meta VALUES ('has_unreviewed', '0')")
    store.conn.execute("INSERT INTO chunks (id, reviewed_by, reviewed_at) VALUES ('draft', 'UNREVIEWED', '')")
    store.conn.commit()
    store.conn.close()
    assert build_retriever(Settings(_env_file=None, rag_db_path=str(path))) is None
    with pytest.raises(RuntimeError, match="unreviewed"):
        build_retriever(Settings(_env_file=None, rag_db_path=str(path), env="production"))
