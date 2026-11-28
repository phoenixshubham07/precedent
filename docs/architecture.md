# Architecture

## What the system guarantees

1. **Access before retrieval.** A viewer's role decides which records exist for that request.
   Nothing downstream (search, models, answer text) can see past that boundary.
2. **Time-correct answers.** Every answer is computed as of a requested time from records that
   existed then.
3. **Authority over recency.** Approved decisions outrank meetings, proposals, rumours and stale
   echoes, however recent or similar those are.
4. **Evidence for every claim.** Answers cite record IDs, give the rationale, and say what was
   superseded and what is still circulating but unapproved.
5. **Honest uncertainty.** When nothing is approved yet, or approved records conflict, the system
   says so instead of guessing.

## System diagram

```mermaid
flowchart LR
  subgraph SRC["Organizational records"]
    DOC["Documents<br/>status, supersedes"]
    MSG["Messages<br/>chat, email, tickets"]
    MTG["Meetings"]
    TSK["Tasks"]
  end

  subgraph INGEST["Ingestion (offline)"]
    NORM["Normalise + validate"]
    ACT["Act classifier<br/>rules + DeBERTa NLI"]
    EMB["Embed<br/>Qwen3-Embedding"]
  end

  subgraph DB["PostgreSQL 17"]
    REC[("records")]
    CLM[("claims<br/>act, attribute, value,<br/>reason, time")]
    VEC[("pgvector +<br/>full-text index")]
    RLS{{"Row-level security<br/>per viewer role"}}
  end

  subgraph QUERY["Question time"]
    PARSE["Parse question<br/>project, attribute, as-of"]
    LEDGER["Decision ledger<br/>replay as of T"]
    HYB["Hybrid retrieval<br/>dense + keyword + rerank"]
    COMP["Compose answer<br/>cited, deterministic"]
    LLM["Rewrite<br/>Qwen3-8B"]
    HHEM["Verify each sentence<br/>HHEM-2.1"]
  end

  subgraph SURF["Surfaces"]
    UI["Web UI<br/>time-travel timeline"]
    CLI["CLI + benchmark"]
    MCP["MCP server<br/>for AI agents"]
    HAND["Handover pack<br/>departing employee"]
  end

  DOC --> NORM
  MSG --> NORM
  MTG --> NORM
  TSK --> NORM
  NORM --> ACT --> CLM
  NORM --> REC
  NORM --> EMB --> VEC
  REC --- RLS
  CLM --- RLS
  VEC --- RLS
  RLS --> LEDGER
  RLS --> HYB
  PARSE --> LEDGER
  PARSE --> HYB
  LEDGER --> COMP
  HYB --> COMP
  COMP --> LLM --> HHEM
  HHEM -- "all sentences supported" --> SURF
  COMP -- "fallback" --> SURF
```

## Build status

| Part | Status |
|---|---|
| Workbook loader with schema and reference checks (`data.py`) | Built |
| Unified records and access policy from the workbook (`corpus.py`) | Built |
| Rule-based act classifier and slot extraction (`acts.py`) | Built; agrees with status metadata on all 100 documents |
| Decision ledger (`ledger.py`) | Built; 900/900 on the metadata-derived suite |
| Question parsing and cited answer composition (`answer.py`) | Built |
| Benchmark harness, metadata self-check suite (`benchmark.py`) | Built |
| CLI, REST API v1 | Built |
| PostgreSQL + pgvector + row-level security | Next |
| Web UI with time-travel timeline | Planned |
| Hybrid retrieval, NLI classifier, LLM rewrite with HHEM verification | Planned |
| Naive-RAG baseline and comparison | Planned |
| Handover pack, MCP server, red-team leak suite | Planned |

## Components

### Records and access policy

Documents, messages, meetings and tasks are normalised into one `Record` shape: ID, kind,
project, timestamp, author, visibility, text, plus kind-specific fields (document status and
`supersedes`, message channel, task status and source document). The access policy is read from
the workbook's `Access_Rules` sheet, so a changed policy needs no code change. Unknown roles are
rejected before any work is done.

### Act classifier

The same value can appear as a decision, a rumour, a stale echo or a question. Each record is
classified into one **epistemic act**:

| Act | Meaning | Example |
|---|---|---|
| proposal | suggested, subject to review | "Initial proposal: release window = Friday 18:00" |
| decision | approved | "release window approved as Friday 18:00" |
| revision | approved, replacing an earlier decision, with reason | "Final revision: … is Tuesday 10:00, replacing Friday 18:00; reason: …" |
| confirmation | meeting confirms a value and records why | "The manager confirmed Tuesday 10:00 for release window" |
| alternative | explicitly not approved | "We should consider Friday 20:00, but it is not signed off" |
| stale | repeats an old value and defers to the latest | "Pilot notes mention Friday 18:00; check the approved decision" |
| question / pointer / other | asks, points elsewhere, or unrelated | |

The rule layer extracts the act and its slots (attribute, value, previous value, reason,
alternative). Document status metadata is authoritative: a document's text act must agree with
its status, and any disagreement is reported. A learned zero-shot classifier (planned) acts as a
second opinion and covers text no rule matches.

### Decision ledger

`resolve(project, as_of, role, attribute)`:

1. **Access:** keep only records the role may read. If none exist for the project, refuse
   without revealing anything.
2. **Time:** keep only records stamped at or before `as_of` (inclusive).
3. **Authority:** only approved *documents* make decisions. A chat message claiming approval is
   hearsay.
4. **Supersession:** explicit `supersedes` links first; otherwise a later approved revision
   replaces earlier decisions. Two live approved decisions that disagree, with neither
   superseding the other, produce a `conflict` status rather than a silent pick.
5. **Evidence:** the current decision, agreeing meeting confirmations, the rationale and its
   source, superseded history, unapproved alternatives in circulation, stale echoes of old
   values, open questions and open tasks.
6. **Confidence:** starts at 0.6 for an approved record, rises with a confirming meeting and a
   recorded rationale, and falls if a later meeting contradicts the decision. These weights are
   heuristic for now; calibrating them is planned.

The attribute vocabulary (release window, retention period, …) is learned from the corpus, not
hard-coded.

### Question parsing and answer composition

The project is found by ID, by name, or by fuzzy match, so typos are tolerated. The attribute is
matched against the learned vocabulary, and an as-of date can come from the question text. The
answer text is composed from the resolved state and cites every record it relies on.

### Planned components

- **PostgreSQL + row-level security:** records, claims and embeddings in one database; each
  request runs under a database role matching the viewer.
- **Hybrid retrieval:** for open-ended questions, Qwen3-Embedding vectors and full-text search,
  fused with reciprocal rank fusion and reranked by bge-reranker-v2-m3, inside the viewer's
  access boundary.
- **Verified rewriting:** Qwen3-8B rewrites the composed answer; HHEM-2.1 scores each sentence
  against the cited records, and any unsupported sentence returns the composed text instead.
- **Handover pack:** for a departing employee, the decisions they authored, questions they asked
  that remain open, tasks they own, and outdated values they repeated.
- **MCP server:** the same `ask`, `timeline` and `handover` operations for AI agents, with the
  caller's role enforced on every call.

## Technology

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | ML ecosystem; one language for API, pipeline and evaluation |
| API | FastAPI | Typed, documented, fast |
| Database | PostgreSQL 17 + pgvector | Relational ledger, vectors, full-text and row-level security in one store ([ADR 0007](decisions/0007-data-and-model-stack.md)) |
| Models | Qwen3-8B, Qwen3-Embedding-0.6B, bge-reranker-v2-m3, DeBERTa-v3-large zero-shot, HHEM-2.1 | Best available open models that fit an 8 GB GPU ([ADR 0007](decisions/0007-data-and-model-stack.md)) |
| Model serving | Ollama or Docker Model Runner (OpenAI-compatible) | Local, GPU-accelerated, swappable |
| Packaging | Docker, Compose v2, NVIDIA runtime | One-command local stack with GPU access |
| CI/CD | GitHub Actions, GHCR | Tests, container smoke test, multi-arch images with SBOM and provenance |
