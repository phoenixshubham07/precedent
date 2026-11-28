# Roadmap

Solo developer with AI assistance, so the work runs as one ordered sequence. Every step ships
working and tested. **Cut lines** mark what remains complete if time runs out there.

## Positioning

Most PS-01 entries will be a retrieval-augmented chatbot. On this dataset that design fails the
jury's own benchmark: the newest and most similar records are unapproved notes and stale echoes,
and any leak of restricted content scores zero. Precedent wins on correctness by construction
and shows it, then adds depth that a chatbot does not have.

| Typical entry | Precedent |
|---|---|
| Returns the answer | Returns the answer, and which of the other records to ignore, and who is still repeating the old one |
| Retrieves similar text, lets an LLM decide | Ledger decides from authority, time and supersession; models assist |
| Filters access in the prompt, if at all | Row-level security in the database, before retrieval |
| Answers from the latest data | Answers as of any point in time; time-travel timeline |
| Confident even when wrong | Reports "no decision yet" and conflicts; calibrated confidence |
| Trusts the LLM's wording | Every generated sentence verified against cited sources |
| Claims accuracy | Independent 900-case suite, plus a measured naive-RAG baseline for comparison |

## Steps

| # | Item | Status |
|---|---|---|
| 1 | Loader, records, access policy from the workbook | ✅ |
| 2 | Act classifier and slot extraction (rules) | ✅ 100/100 documents agree with status |
| 3 | Decision ledger: time, authority, supersession, conflicts, evidence, confidence | ✅ 900/900 suite |
| 4 | Question parsing, cited answers, benchmark harness, CLI, REST API | ✅ |
| 5 | PostgreSQL 17 + pgvector: schema, ingestion, row-level security per role; API runs each request under the viewer's role | ✅ fails closed; Postgres = in-memory on 900/900 |
| 6 | Web UI: ask box with role and as-of; **time-travel timeline** per project; evidence panel; rumour and stale flags | ✅ offline, no dependencies; 5 browser tests in CI |
| **A** | **Cut line A: complete, correct, demo-able product** | ✅ reached |
| 7 ✅ | **Fine-tuned FLAN-T5 question parser**: any phrasing → structured ledger query (project, attribute, as-of, intent). Trained on generated paraphrases; evaluated on held-out phrasing families against the rule parser. Guards the jury's unseen queries | |
| 8 | Hybrid retrieval: Qwen3-Embedding + full-text, reciprocal rank fusion, bge-reranker; for open-ended questions, inside the access boundary | ◐ honest keyword search (BM25 per role, every hit labelled with its standing); dense retrieval not built |
| 9 | Learned act classifier: DeBERTa-v3-large zero-shot; accuracy against status labels; agreement report with the rules | ✅ fine-tuned FLAN-T5-base on 574 Qwen3 paraphrases instead (zero-shot download was impractical); held-out projects: rules 12.6%, hybrid 99.3%; rewritten-project suite 206/270 to 270/270 |
| 10 | Verified rewriting: Qwen3-8B rewrite plus per-sentence check by HHEM-2.1 (itself a fine-tuned FLAN-T5), with fallback | ✅ Qwen3-4B + HHEM-2.1 + fact lock; wrong values 29/30 → 0/30 accepted |
| 11 | Naive-RAG baseline and comparison table | ✅ RAG: 10/20 current, 4/20 historical, 8 leaks; Precedent 48/48 |
| **B** | **Cut line B: full ML story with measurements** | |
| 12 | Handover pack for a departing employee | ✅ API, UI tab, MCP tool |
| 13 | MCP server (`ask`, `timeline`, `handover`) with the caller's role enforced | ✅ role fixed at startup; prompt-injection test |
| 13b | Signed role tokens: the API derives the role from a verified token, not a request parameter (demo mode keeps the picker) | ✅ JWT HS256; 8 tests incl. forged, tampered, expired, alg=none |
| 14 | Red-team leak suite in CI | ✅ 39 attacks x every surface; in-memory and PostgreSQL; 0 leaks |
| 14b | **Show the noise**: evidence profile, drift (who still contradicts a decision), catch-up between two dates; register-style UI redesign | ✅ API, UI, CLI, MCP; red-team covered; ADR 0009 |
| 15 | Compose stack with GPU profile for models; confidence calibration | |
| 16 | Submission: docs updated with measured numbers, release `v1.0.0`, demo rehearsed twice | |

## Mapping to judging

| Stage | Marks | What covers it |
|---|---|---|
| Checkpoint 1 | 10 | This documentation set, system diagram, interpretation and open questions, ADRs |
| Checkpoint 2 | 20 | Steps 1–5 working, 50+ tests, CI green |
| Functional completeness | 15 | Steps 1–6 end to end |
| Engineering quality | 15 | Tests, independent suite, CI/CD, versioned API, hardened container, ADRs |
| Innovation | 10 | Epistemic act classification, time-travel ledger, evidence profile and drift, catch-up, database-level access control, fine-tuned FLAN-T5 parser, verified generation, handover pack, MCP |
| Live benchmark | 10 | `precedent benchmark --queries` on the jury sheet |
| Industry applicability | 5 | Handover pack; MCP for AI agents; access model matching real RBAC |
| Reliability and security | 5 | Row-level security, leak suite, refusals that disclose nothing, fallbacks |
| User experience | 5 | Time-travel timeline and evidence panel |
| Technical defence | 5 | Baseline comparison, ablations, limitations stated |

## Demo plan (8 minutes)

| Time | Segment |
|---|---|
| 1 min | Problem: the newest, most similar record is the wrong one |
| 1 min | Architecture: access first, classify, replay, verify |
| 3 min | Live: drag the timeline on Atlas checkout and watch the answer change; Staff vs Manager vs External on a restricted project; naive RAG answering the same question wrongly |
| 1 min | Unseen test: the jury sheet through `precedent benchmark` |
| 2 min | Questions |
