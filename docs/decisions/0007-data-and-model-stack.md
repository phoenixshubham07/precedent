# ADR 0007: PostgreSQL with pgvector and row-level security; local models on the GPU

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

Hardware: NVIDIA RTX 5050 laptop GPU (8 GB VRAM), Intel i7-14700HX (28 threads); WSL 2 is
capped at 6 GB RAM by design. Docker Engine in WSL has the NVIDIA runtime. Ollama is
installed. No paid APIs are allowed. The corpus is about 720 records.

## Decision: database

**PostgreSQL 17 with pgvector**, on host port 5433 (5432 is used by another local project).

One database provides everything the product needs:

- relational tables for records, extracted claims and the ledger, with SQL for time-bounded
  queries;
- vector search (pgvector) and keyword search (built-in full-text search), fused for hybrid
  retrieval;
- **row-level security**: the API opens each request under a database role matching the viewer,
  so restricted rows are invisible to every query, including retrieval.

Rejected: a separate vector database (Qdrant, Weaviate). It would add a second store that does
not enforce our access policy, and pays off only at a scale far above 720 records. Rejected: a
graph database (Neo4j). Supersession and references are a handful of edges per project and fit
in relational tables with recursive queries; a JVM database would use RAM that WSL cannot spare.

## Decision: models

| Role | Model | Why |
|---|---|---|
| Answer rewriting | Qwen3-8B (Q4) via an OpenAI-compatible local server; `qwen3:4b` as the fast fallback | Strongest "answer only from context" behaviour in its size class; fits in 8 GB VRAM |
| Embeddings | Qwen3-Embedding-0.6B | Top open model under 1B parameters on MTEB English; Apache 2.0 |
| Reranking | BAAI bge-reranker-v2-m3 | Well-tested cross-encoder with direct library support |
| Record classification (second opinion) | MoritzLaurer deberta-v3-large-zeroshot-v2.0 | Strong NLI-based zero-shot classifier; extends the DeBERTa approach used in Ingredio |
| Answer verification | Vectara HHEM-2.1-open | Built specifically to score whether a sentence is supported by its source |

The LLM client speaks the OpenAI-compatible API, so it works unchanged with Ollama or Docker
Model Runner.

## Consequences

- All inference is local; no data leaves the machine.
- Model choices are configuration, so newer models can be swapped in without code changes.
- Heavy models run at ingestion time where possible (classification, document embeddings), so
  query-time work is one embedding, one rerank and, optionally, one generation with
  verification.
