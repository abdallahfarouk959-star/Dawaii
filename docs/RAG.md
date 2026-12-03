# RAG design

## What it answers
Specific drug questions (uses, common side effects, who should ask a pharmacist first, general
instructions) from **reviewed knowledge cards**. Facts about the product (name, price, equivalents,
safety flags) still come from the database, not from RAG.

## Pipeline
```
question -> input gate (dose/pregnancy/children/interaction/... refused, never reaches RAG)
         -> resolve the drug (matcher) -> its active ingredients
         -> sub-intent (uses | side_effects | ask_first | general_instructions)
         -> retrieve ONLY inside those ingredients' cards
              known section: deterministic fetch   |   free text: BM25 + dense -> RRF (-> reranker)
         -> facts with sources (name, reviewer, date) -> composer -> verifier -> answer
         no card / no evidence -> "not available, ask the pharmacist". Never a guess.
```

## Content policy (`app/rag/policy.py`, `app/rag/cards.py`)
- Four sections only. Dosing, pregnancy, children, interactions, overdose headings are rejected.
- Dose-like text is linted out; one violation rejects the whole card (never half-index a card).
- Unreviewed cards are skipped; the index records if it contains any and production refuses to start.
- Retrieval is always scoped to the drug's ingredients: a question about A can never return B.

## Embeddings
- `hash` (default): offline, deterministic, no model. **Development and tests only.**
- `BAAI/bge-m3` (production): multilingual, strong on Arabic, self-hosted. `pip install -r requirements-rag.txt`,
  set `RAG_EMBEDDER=BAAI/bge-m3`, rebuild the index. The index stores the embedder name; a mismatch
  disables RAG at startup (logged) instead of returning garbage.
- Tune `RAG_MIN_DENSE` with the golden set of the real cards (tests/fixtures/rag/golden.yaml is the format).

## Commands
```powershell
cd backend
python -m scripts.build_index --cards ../data/knowledge_cards --out rag.db --embedder hash
pytest tests/test_rag.py
```

## LLM (optional, off by default)
`app/chat/llm.py` wires an optional OpenAI-compatible Chat Completions provider.
It returns a permutation of every supplied fact ID, never new patient-facing text.
Missing, repeated, foreign IDs, extra fields, malformed output, provider errors,
and timeouts trigger the local extractive answer silently. Number/Latin checks
alone cannot prove Arabic clinical paraphrases grounded, so arbitrary paraphrasing
is not enabled. No raw question, profile, triage answers, or transcript reaches
the provider. Egyptian catalog-query cleanup is local and follows the original
input gate and intent classifier. See `CHAT_RAG_HANDOFF_AR.md` and `.env.example`.

New generated cards remain `DRAFT` until an actual pharmacist review. They do
not inherit the existing batch's reviewer or approval date. A separate explicit
draft-preview index may be used in development; it must never replace the reviewed
index or change OTC eligibility. Exact filtered counts are recorded in the latest
Arabic report and knowledge-expansion manifest.

## Not done yet
Reranker (bge-reranker-v2-m3 plugs into `HybridRetriever(reranker=...)`), pgvector store for a larger
corpus, free-text questions without a detected sub-intent, expanded-card clinical sign-off,
and a clinically reviewed evaluation set. The local hash embedder is still a development tool.
