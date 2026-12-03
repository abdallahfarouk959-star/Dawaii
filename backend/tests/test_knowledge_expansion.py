import csv
import hashlib
import json
import re

import pytest
import yaml

from app.rag.cards import parse_card
from app.rag.policy import lint_text
from scripts import expand_knowledge_cards as expansion


def test_expansion_sources_are_specific_official_pages():
    _document, sources, cards = expansion.load_definitions()
    assert cards
    for card in cards.values():
        source = sources[card["source_id"]]
        assert expansion.official_url(source["url"])
        assert len(source["url"].rstrip("/").split("/")) > 3


@pytest.mark.parametrize("key", expansion.load_definitions()[2])
def test_generated_card_is_complete_policy_clean_and_unreviewed(tmp_path, key):
    _document, sources, cards = expansion.load_definitions()
    card = cards[key]
    rendered = expansion.render_card(card, sources[card["source_id"]])
    path = tmp_path / f"{key}.md"
    path.write_text(rendered, encoding="utf-8")
    front, body = rendered.split("---\n", 2)[1:]
    metadata = yaml.safe_load(front)
    assert metadata["status"] == "DRAFT"
    assert metadata["reviewed_by"] == metadata["reviewed_at"] == ""
    assert metadata["requested_reviewer"] == "Ahmed Mostafa"
    assert metadata["information_scope"] == "NAME_ONLY_INFORMATION"
    assert metadata["symptom_recommendation_allowed"] is False
    assert not lint_text(body)
    assert all(heading in body for heading in expansion.HEADINGS)
    assert expansion.SCOPE_SENTENCE in body
    assert len(re.findall(r"^## ", body, re.M)) == 4
    reviewed_chunks, errors, skipped = parse_card(path)
    assert not reviewed_chunks and not errors and skipped
    preview_chunks, errors, skipped = parse_card(path, allow_unreviewed=True)
    assert preview_chunks and not errors and not skipped
    assert all(chunk.reviewed_by == "UNREVIEWED" for chunk in preview_chunks)


def test_expansion_manifest_covers_each_input_key_once_and_preserves_reviewed_cards():
    manifest = json.loads(expansion.MANIFEST.read_text(encoding="utf-8"))
    assert len(manifest["rows"]) == 200
    assert len({row["ingredient_key"] for row in manifest["rows"]}) == 200
    with expansion.CSV_PATH.open(encoding="utf-8-sig", newline="") as handle:
        expected_keys = {row["ingredient_key"] for row in csv.DictReader(handle)}
    assert {row["ingredient_key"] for row in manifest["rows"]} == expected_keys
    assert sum(manifest["classification_counts"].values()) == 200
    assert "SOURCE_RESEARCH_PENDING" not in manifest["classification_counts"]
    assert manifest["baseline_reviewed_cards"] == 58
    assert manifest["baseline_reviewed_cards_unchanged"]
    assert manifest["review_completed"] is False
    assert not manifest["production_card_eligibility_changed"]
    assert not manifest["otc_or_triage_eligibility_changed"]
    assert "comingsoon" in manifest["excluded_keys"]
    for name, expected in manifest["baseline_hashes_before"].items():
        actual = hashlib.sha256((expansion.CARDS / name).read_bytes()).hexdigest()
        assert actual == expected


def test_approved_expansion_matches_researched_content_and_explicit_approval():
    _document, sources, definitions = expansion.load_definitions()
    manifest = json.loads(expansion.MANIFEST.read_text(encoding="utf-8"))
    evidence = json.loads(expansion.SOURCE_EVIDENCE.read_text(encoding="utf-8"))
    approval = json.loads((expansion.SAFETY / "knowledge_expansion_approval_20261202.json").read_text(encoding="utf-8"))
    assert approval["reviewed_by"] == "Ahmed Mostafa"
    assert approval["reviewed_at"] == "2026-12-02"
    assert approval["approved_expansion_cards"] == 63
    assert approval["clinical_card_bodies_unchanged"] is True
    assert approval["symptom_recommendation_eligibility_granted"] is False
    approved_by_key = {row["ingredient_key"]: row for row in approval["cards"]}
    by_source = {row["source_id"]: row for row in evidence["sources"]}
    rows = [row for row in manifest["rows"] if row["decision"] == "DRAFT_PENDING_PHARMACIST_REVIEW"]
    assert rows and len(rows) == manifest["new_draft_cards"]
    assert manifest["total_cards_after_batch"] == manifest["baseline_reviewed_cards"] + len(rows)
    for row in rows:
        card = definitions[row["ingredient_key"]]
        source = sources[card["source_id"]]
        assert expansion.verified_source_matches(source, by_source[card["source_id"]])
        actual = (expansion.CARDS / f"{row['ingredient_key']}.md").read_text(encoding="utf-8")
        generated = expansion.render_card(card, source)
        front, body = actual.split("---\n", 2)[1:]
        metadata = yaml.safe_load(front)
        assert body == generated.split("---\n", 2)[2]
        assert metadata["status"] == "PHARMACIST_REVIEWED"
        assert metadata["reviewed_by"] == approval["reviewed_by"]
        assert metadata["reviewed_at"] == approval["reviewed_at"]
        assert metadata["information_scope"] == "NAME_ONLY_INFORMATION"
        assert metadata["symptom_recommendation_allowed"] is False
        assert metadata["egypt_otc_status"] == "NOT_ESTABLISHED"
        assert not lint_text(body)
        approved = approved_by_key[row["ingredient_key"]]
        assert hashlib.sha256(actual.encode("utf-8")).hexdigest() == approved["after_sha256"]
        assert hashlib.sha256(body.encode("utf-8")).hexdigest() == approved["body_sha256"]
        chunks, errors, skipped = parse_card(expansion.CARDS / f"{row['ingredient_key']}.md")
        assert chunks and not errors and not skipped


def test_nonofficial_or_insecure_sources_are_rejected():
    for url in (
        "http://www.nhs.uk/medicines/metformin/",
        "https://nhs.uk.attacker.example/drug/",
        "https://user:password@www.nhs.uk/medicines/metformin/",
        "https://example.com/drug/",
    ):
        assert not expansion.official_url(url)


@pytest.mark.parametrize("title", [
    "Medicine page no longer available - NHS", "Page not found - NHS",
    "404 Not Found", "Access denied", "Just a moment...", "Verify you are human",
])
def test_soft_error_and_challenge_titles_are_rejected(title):
    assert expansion.unavailable_source_title(title)


def test_successful_http_status_does_not_verify_soft_error_page(monkeypatch):
    class SoftErrorResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return b"<title>Medicine page no longer available - NHS</title>"

        def geturl(self):
            return "https://www.nhs.uk/medicines/glimepiride/"

    monkeypatch.setattr(expansion, "urlopen", lambda *_args, **_kwargs: SoftErrorResponse())
    result = expansion.fetch_source(("glimepiride", {
        "url": "https://www.nhs.uk/medicines/glimepiride/",
    }))
    assert result["http_status"] == 200
    assert result["verified"] is False
    assert "unavailable" in result["error"]


@pytest.mark.parametrize("change", [
    {"requested_url": "https://www.nhs.uk/medicines/another-medicine/"},
    {"final_url": "https://example.com/medicine/"},
    {"http_status": 404},
    {"verified": False},
    {"page_title": "Medicine page no longer available - NHS"},
])
def test_stale_or_unavailable_source_evidence_cannot_emit_drafts(change):
    source = {"url": "https://www.nhs.uk/medicines/metformin/"}
    evidence = {
        "requested_url": source["url"], "final_url": source["url"],
        "http_status": 200, "verified": True, "page_title": "Metformin - NHS",
    }
    assert expansion.verified_source_matches(source, evidence)
    assert not expansion.verified_source_matches(source, {**evidence, **change})
