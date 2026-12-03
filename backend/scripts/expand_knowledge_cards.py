"""Prepare source-grounded DRAFT cards; never invent pharmacist approval.

Run from the repository root:
  .venv/Scripts/python.exe -B backend/scripts/expand_knowledge_cards.py --write-drafts

The input definitions are a human-readable research work product, not approval.
No database, existing reviewed card, triage rule, or OTC eligibility is changed.
Use --verify-sources separately to refresh official-page reachability evidence.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))

from app.rag.cards import parse_card  # noqa: E402
from app.rag.policy import lint_text  # noqa: E402

SAFETY = REPO / "data/safety"
CARDS = REPO / "data/knowledge_cards"
DEFINITIONS = SAFETY / "knowledge_expansion_definitions_20261201.json"
ADDITIONAL = SAFETY / "knowledge_expansion_additional_definitions_20261201.json"
SOURCE_EVIDENCE = SAFETY / "knowledge_expansion_source_evidence_20261201.json"
CSV_PATH = SAFETY / "catalog_ingredient_top200_20261201.csv"
MANIFEST = SAFETY / "knowledge_expansion_20261201.json"
REVIEW_CSV = SAFETY / "knowledge_expansion_review_20261201.csv"
SCOPE_SENTENCE = "للمعلومات العامة والتوعية الدوائية عند السؤال بالاسم فقط، ولا تُرشّح للأعراض."
HEADINGS = (
    "What it is used for", "Common side effects",
    "Who should ask a pharmacist first", "General instructions",
)
EXCLUSIONS = {
    "comingsoon": "Placeholder, not an ingredient identity.",
    "sunprotectionformula": "Marketing/formulation label, not a single identified substance.",
    "vitamins": "Unspecified ingredient group.",
    "minerals": "Unspecified ingredient group.",
    "multivitamins": "Unspecified mixture, not one ingredient identity.",
    "vitaminbcomplex": "Unspecified multi-ingredient mixture.",
    "sucralose": "Sweetener/excipient; no therapeutic ingredient indication established here.",
    "triethanolamine": "Formulation excipient; no therapeutic ingredient indication established here.",
    "stearicacid": "Formulation excipient; no therapeutic ingredient indication established here.",
    "methylparaben": "Preservative/excipient; no therapeutic ingredient indication established here.",
    "cyclopentasiloxane": "Cosmetic/formulation excipient; no therapeutic indication established here.",
}
IDENTITY_HOLDS = {
    "c": "Ambiguous short key; do not assume vitamin C.",
    "e": "Ambiguous short key; do not assume vitamin E.",
    "b1": "Short key; confirm exact vitamin/chemical identity before aliasing.",
    "b2": "Short key; confirm exact vitamin/chemical identity before aliasing.",
    "b3": "Short key; distinguish nicotinic acid from nicotinamide.",
    "b6": "Short key; confirm exact chemical identity before aliasing.",
    "b12": "Short key; confirm exact cobalamin identity before aliasing.",
    "d3": "Short key; confirm exact product identity before aliasing.",
    "vitaminsa": "Possibly malformed key; no automatic correction.",
    "vitamind": "Vitamin family; confirm chemical form before mapping to cholecalciferol.",
    "vitaminb3": "Vitamin family; distinguish nicotinic acid from nicotinamide.",
    "retinol": "Related to vitamin A; formulation and route must be resolved.",
    "tocopherol": "Vitamin E family/form; do not silently merge identities.",
    "folate": "Folate family; do not silently equate every folate form with folic acid.",
    "niacinamide": "Confirm identity and route; related names are not merged automatically.",
    "nicotinamide": "Confirm identity and route; related names are not merged automatically.",
    "dpanthenol": "Resolve stereochemistry and formulation before assigning a card/alias.",
    "mentholcrystals": "Resolve product/formulation scope before sharing a menthol card.",
    "sodiumhyaluronate": "Salt/formulation/route must be distinguished from hyaluronic acid.",
}
FORMULATION_HOLDS = {
    "panthenol", "oliveoil", "zincoxide", "teatreeoil", "hyaluronicacid", "aloevera",
    "chamomile", "camphor", "allantoin", "lactoferrin", "jojobaoil", "eucalyptusoil",
    "cloveoil", "collagen", "eucalyptus", "honey", "almondoil", "wheatgermoil",
    "aloeveraextract", "thyme", "beeswax", "chamomileextract", "omega3", "sheabutter",
    "camphoroil", "arganoil", "glucosamine", "alphalipoicacid", "propolis", "triclosan",
    "kojicacid", "lcarnitine", "propyleneglycol", "titaniumdioxide", "citricacid", "keratin",
    "liquorice", "larginine", "thymol", "bromelain", "castoroil", "glycolicacid",
    "thymeextract", "lacticacid", "msm", "chondroitin", "thymeoil", "methylsalicylate",
    "trypsin", "lanolin", "paraffinoil", "sawpalmetto", "coconutoil", "rosemary",
    "coenzymeq10", "alphaamylase", "royaljelly", "vitamink2", "citicoline", "peppermint",
    "ginseng", "calendula", "cetrimide", "ginger", "lavenderoil", "emuoil",
    "greenteaextract", "avocadooil", "licoriceextract", "seawater", "chamomileoil",
    "fennel", "gelatincollagenhydrolysate", "wheyprotein", "ginkgobiloba", "sesameoil",
    "alphaarbutin", "anise", "rosemaryoil", "greentea",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_metadata(path: Path) -> dict:
    text = path.read_text(encoding="utf-8-sig")
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n", text, re.S)
    return yaml.safe_load(match.group(1)) if match else {}


def load_definitions() -> tuple[dict, dict[str, dict], dict[str, dict]]:
    document = json.loads(DEFINITIONS.read_text(encoding="utf-8"))
    sources = dict(document["sources"])
    cards = {card["ingredient_key"]: card for card in document["cards"]}
    if len(cards) != len(document["cards"]):
        raise ValueError("Duplicate primary definition keys")
    if ADDITIONAL.exists():
        extra = json.loads(ADDITIONAL.read_text(encoding="utf-8"))
        document["source_limitations"] = list(dict.fromkeys(
            [*document.get("source_limitations", []), *extra.get("source_limitations", [])]
        ))
        document["research_holds"] = extra.get("holds", {})
        for key, source in extra.get("sources", {}).items():
            if key in sources and sources[key] != source:
                raise ValueError(f"Conflicting source identifier: {key}")
            sources[key] = source
        for card in extra.get("cards", []):
            key = card["ingredient_key"]
            if key in cards:
                raise ValueError(f"Additional definitions overlap primary key: {key}")
            cards[key] = card
        if set(document["research_holds"]) & cards.keys():
            raise ValueError("Research holds must not overlap card definitions")
    return document, sources, cards


def official_url(url: str) -> bool:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (
        host == "nhs.uk" or host.endswith(".nhs.uk")
        or host == "bnf.nice.org.uk" or host == "edaegypt.gov.eg"
    ) and not parsed.username and not parsed.password


def unavailable_source_title(title: str) -> bool:
    """Reject soft error pages; HTTP success alone is not source evidence."""
    return bool(re.search(
        r"\b404\b|(?:page|content|medicine).*?(?:not found|no longer available|unavailable)|"
        r"access denied|just a moment|verify.*?human",
        title, re.I,
    ))


def verified_source_matches(source: dict, evidence: dict) -> bool:
    """Bind cached reachability evidence to the exact current official URL."""
    return (
        evidence.get("verified") is True
        and evidence.get("requested_url") == source["url"]
        and evidence.get("http_status") == 200
        and official_url(evidence.get("final_url") or "")
        and not unavailable_source_title(evidence.get("page_title") or "")
    )


def fetch_source(item: tuple[str, dict]) -> dict:
    key, source = item
    url = source["url"]
    result = {"source_id": key, "requested_url": url, "fetched_at_utc": datetime.now(UTC).isoformat()}
    if not official_url(url):
        return {**result, "verified": False, "error": "Non-official or non-HTTPS URL"}
    try:
        request = Request(url, headers={"User-Agent": "Dawaii-source-review/1.0"})
        with urlopen(request, timeout=15) as response:
            body = response.read(5 * 1024 * 1024 + 1)
            final_url = response.geturl()
            if len(body) > 5 * 1024 * 1024:
                raise ValueError("Source exceeds bounded response size")
            html = body.decode("utf-8", errors="replace")
            title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
            page_title = re.sub(r"\s+", " ", title.group(1)).strip() if title else ""
            unavailable = unavailable_source_title(page_title)
            result.update(
                http_status=response.status, final_url=final_url,
                verified=response.status == 200 and official_url(final_url) and not unavailable,
                sha256=hashlib.sha256(body).hexdigest(), bytes=len(body),
                page_title=page_title,
            )
            if unavailable:
                result["error"] = "Official site returned an unavailable page or access challenge"
    except (HTTPError, URLError, OSError, ValueError) as error:
        result.update(verified=False, error=str(error))
    return result


def render_card(card: dict, source: dict) -> str:
    key = card["ingredient_key"]
    metadata = {
        "active_ingredient_key": key, "display_name_ar": card["display_name_ar"],
        "language": "ar", "status": "DRAFT",
        "information_scope": "NAME_ONLY_INFORMATION",
        "symptom_recommendation_allowed": False, "egypt_otc_status": "NOT_ESTABLISHED",
        "source_evidence_scope": card.get("evidence_scope", "INGREDIENT_GENERAL_INFORMATION"),
        "adverse_frequency_review_required": card.get("adverse_frequency_review_required", False),
        "sources": [{"name": source["name"], "url": source["url"], "retrieved_at": "2026-12-01"}],
        "reviewed_by": "", "reviewed_at": "",
        "requested_reviewer": "Ahmed Mostafa", "requested_review_date": "2026-12-01",
        "review_attestation": "NOT_REVIEWED; generated research draft awaiting actual pharmacist review",
    }
    blocks = (
        [card["uses"], SCOPE_SENTENCE],
        [card["side_effects"]],
        [card["ask_first"], "اذكر للصيدلي أي حساسية معروفة وكل علاج أو مكمل بتستخدمه."],
        ["اتبع النشرة الخاصة بالمنتج ووصفة المختص، ولا تبدأ علاجًا أو تغيّره اعتمادًا على هذه البطاقة.",
         "لو ظهرت أعراض جديدة أو استمرت المشكلة، راجع الطبيب أو الصيدلي."],
    )
    body = "\n\n".join(
        f"## {heading}\n" + "\n".join(f"- {text}" for text in entries)
        for heading, entries in zip(HEADINGS, blocks, strict=True)
    ) + "\n"
    violations = lint_text(body)
    if violations:
        raise ValueError(f"{key}: prohibited draft body content: {violations}")
    return "---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False) + "---\n\n" + body


def build(write: bool = False) -> dict:
    document, sources, definitions = load_definitions()
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as handle:
        top = list(csv.DictReader(handle))
    if len(top) != 200 or len({row["ingredient_key"] for row in top}) != 200:
        raise ValueError("Expected exactly 200 distinct input keys")
    evidence = json.loads(SOURCE_EVIDENCE.read_text(encoding="utf-8")) if SOURCE_EVIDENCE.exists() else {}
    verified_sources = {
        row["source_id"]: row for row in evidence.get("sources", [])
        if row.get("source_id") in sources and verified_source_matches(sources[row["source_id"]], row)
    }
    baseline = {
        path.name: sha256(path) for path in sorted(CARDS.glob("*.md"))
        if read_metadata(path).get("status") == "PHARMACIST_REVIEWED"
    }
    rows = []
    created = []
    for row in top:
        key = row["ingredient_key"]
        path = CARDS / f"{key}.md"
        item = {**row, "decision": "", "reason": "", "source_urls": [],
                "card_path": "", "status": ""}
        if path.name in baseline:
            item.update(decision="EXISTING_REVIEWED", reason="Preserved existing reviewed card.",
                        card_path=path.relative_to(REPO).as_posix(), status="PHARMACIST_REVIEWED")
        elif key in definitions:
            definition = definitions[key]
            source_id = definition["source_id"]
            source = sources[source_id]
            if source_id not in verified_sources:
                item.update(decision="SOURCE_ACCESS_HOLD",
                            reason="Official source was not successfully fetched; draft not emitted.",
                            source_urls=[source["url"]])
            else:
                rendered = render_card(definition, source)
                if path.exists() and path.read_text(encoding="utf-8") != rendered:
                    raise ValueError(f"Refusing to overwrite a differing existing card: {path}")
                if write and not path.exists():
                    path.write_text(rendered, encoding="utf-8", newline="\n")
                if write:
                    chunks, errors, skipped = parse_card(path, allow_unreviewed=True)
                    if errors or skipped or not chunks:
                        raise ValueError(f"Generated card failed parser: {key}: {errors}")
                item.update(decision="DRAFT_PENDING_PHARMACIST_REVIEW",
                            reason="Source-grounded research draft; not reviewed or production-indexable.",
                            source_urls=[source["url"]], card_path=path.relative_to(REPO).as_posix(),
                            status="DRAFT")
                created.append(key)
        elif key in EXCLUSIONS:
            item.update(decision="EXCLUDED_NOT_THERAPEUTIC_INGREDIENT", reason=EXCLUSIONS[key])
        elif key in IDENTITY_HOLDS:
            item.update(decision="IDENTITY_REVIEW_HOLD", reason=IDENTITY_HOLDS[key])
        elif key in FORMULATION_HOLDS:
            item.update(
                decision="FORMULATION_AND_SOURCE_HOLD",
                reason=("Specific botanical/excipient/formulation or route requires "
                        "clinical identity and source review."),
            )
        elif key in document.get("research_holds", {}):
            item.update(
                decision="OFFICIAL_SOURCE_OR_FORMULATION_REVIEW_HOLD",
                reason=document["research_holds"][key],
            )
        else:
            item.update(
                decision="SOURCE_RESEARCH_PENDING",
                reason=("Research not completed in this batch; this is not a declaration "
                        "that the ingredient is non-medicinal."),
            )
        rows.append(item)
    after = {name: sha256(CARDS / name) for name in baseline}
    if after != baseline:
        raise RuntimeError("A reviewed baseline card changed")
    counts = {decision: sum(row["decision"] == decision for row in rows)
              for decision in sorted({row["decision"] for row in rows})}
    manifest = {
        "date": "2026-12-01", "requested_reviewer": document["requested_reviewer"],
        "requested_review_date": document["requested_review_date"], "review_completed": False,
        "input_csv": CSV_PATH.relative_to(REPO).as_posix(), "input_csv_sha256": sha256(CSV_PATH),
        "baseline_reviewed_cards": len(baseline), "new_draft_cards": len(created),
        "total_cards_after_batch": len(baseline) + len(created),
        "classification_counts": counts, "new_draft_keys": created,
        "baseline_hashes_before": baseline, "baseline_hashes_after": after,
        "baseline_reviewed_cards_unchanged": baseline == after,
        "production_card_eligibility_changed": False, "otc_or_triage_eligibility_changed": False,
        "source_limitations": document["source_limitations"],
        "source_evidence_file": SOURCE_EVIDENCE.relative_to(REPO).as_posix(),
        "excluded_keys": [row["ingredient_key"] for row in rows if row["decision"].startswith("EXCLUDED")],
        "held_keys": [row["ingredient_key"] for row in rows
                      if row["decision"].endswith("HOLD") or row["decision"] == "SOURCE_RESEARCH_PENDING"],
        "rows": rows,
    }
    if write:
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8", newline="\n")
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({**row, "source_urls": " | ".join(row["source_urls"])} for row in rows)
        REVIEW_CSV.write_text(buffer.getvalue(), encoding="utf-8-sig", newline="")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-drafts", action="store_true")
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    if args.verify_sources:
        _document, sources, cards = load_definitions()
        needed = {card["source_id"] for card in cards.values()}
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(fetch_source, [(key, sources[key]) for key in sorted(needed)]))
        evidence = {"checked_on": "2026-12-01", "purpose": "Official source reachability; not clinical review",
                    "sources": results}
        SOURCE_EVIDENCE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8", newline="\n")
        print(json.dumps({"verified": sum(row["verified"] for row in results),
                          "total": len(results), "failed": [
                              row["source_id"] for row in results if not row["verified"]]}))
    result = build(write=args.write_drafts)
    print(json.dumps({key: result[key] for key in (
        "baseline_reviewed_cards", "new_draft_cards", "total_cards_after_batch",
        "classification_counts", "baseline_reviewed_cards_unchanged",
    )}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
