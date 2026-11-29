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
| PostgreSQL + pgvector + row-level security (`db/`), backend switch (`backend.py`) | Built; fails closed; matches in-memory on 900/900 |
| Web UI (`web/`): ruling, evidence, drift, time travel, catch-up, handover | Built; browser-tested, including phone width |
| Evidence profile, drift, catch-up (`insights.py`) | Built; API, UI, CLI and MCP; covered by the red-team suite |
| Honest search (`search.py`): BM25 inside the access boundary, every hit labelled | Built; API, UI, CLI and MCP; red-team covered; no score leakage (tested) |
| Fine-tuned FLAN-T5 question parser (`ml/parser_*`) | Built; 99.1% all-slot accuracy on held-out phrasing and projects |
| Naive-RAG baseline (`ml/baseline.py`) | Built; see evaluation |
| Verified rewriting (`ml/verify.py`): Qwen3-4B + HHEM-2.1 + fact lock | Built; see evaluation |
| Learned act classifier (`ml/act_data.py`, `ml/act_model.py`): FLAN-T5-base on LLM paraphrases | Built; opt-in at ingestion (`--act-model`); 12.6% to 99.3% on held-out paraphrases; no change on the real data |
| Dense retrieval | Planned |
| Handover pack (`handover.py`), API and UI tab | Built |
| MCP server (`mcp_server.py`), role fixed at startup | Built; tested in-process and over stdio |
| Red-team leak suite (`tests/test_redteam.py`) | Built; runs in CI on both backends |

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

### PostgreSQL storage and row-level security

Tables: `records` (with a `vector(1024)` column for embeddings and a generated full-text
`tsvector`), `claims` (the extracted act and slots per record), `projects` (with each project's
visibility levels), `people`, `viewer_roles`, `access_rules`, `meta` (data version).

Two database identities:

| Identity | Used by | Rights |
|---|---|---|
| admin | `precedent db setup`, `precedent db ingest` (the Compose `setup` job) | Creates schema, policies and the app role; replaces data in one transaction |
| `precedent_app` | the API | `SELECT` only; no `BYPASSRLS` |

Each request opens a transaction and sets `precedent.viewer_role` with
`set_config(..., true)`, so the setting dies with the transaction. Policies on `records` and
`claims` admit a row only when `access_rules` grants the role that row's visibility. **With no
role set, no row is visible.** The API then builds that role's corpus and ledger from exactly the
rows returned, and the ledger applies the access policy again: two independent layers.

Refusals are decided from project classification (`projects.levels`), which is computed from the
full data at ingestion. A role that can read none of a project's levels is refused, even though
its own view contains no rows from that project.

Per-role views are cached and rebuilt when `meta.data_version` changes after an ingest.

Threat model: row-level security protects against application bugs (a search query missing a
filter, a prompt built from the wrong rows). It does not protect against a fully compromised API
process, which could set any role.

| Viewer role | Records visible | Claims visible |
|---|---|---|
| (none set) | 0 | 0 |
| External | 0 | 0 |
| Staff | 536 | 496 |
| Manager | 670 | 620 |

### Evidence, drift and catch-up (`insights.py`)

Three views over a resolved decision, computed from the same role view as the answer: only
records the role may read, and only those stamped no later than the requested moment. Nothing
here can see more than the answer itself saw.

| View | What it computes | Why it matters |
|---|---|---|
| Evidence profile | Every claim that states a value for the decision, with a *standing* against the decision in force: `in_force`, `agrees`, `superseded`, `outdated` (repeats a replaced value), `unapproved`, `disputed` (conflict) or `unresolved` (nothing approved yet) | Shows what search would return and how little of it can be relied on: 40 of 240 value statements across the dataset |
| Drift | Claims written after a value was replaced that still state it, or that push an unapproved value after the decision; with author and delay | Names who is probably working from the wrong answer. The UI turns it into a correction notice built only from ledger fields |
| Catch-up | For every decision the role may open: the state at `since` and at `until`, the approvals in between, drift and new questions | Someone back from leave sees what changed and why, in one place |

Standing is relative to the moment asked: on 7 August, the Friday 18:00 records *agree*; after the
revision on 8 August, they are *outdated*. A project the role may not open has no evidence, no
drift, and in catch-up is only counted (`not_visible`), never described.

### Honest search (`search.py`)

Okapi BM25 over project name, title and text. The index is built per request from the records
the role may read that existed at `as_of`, so document frequencies, and therefore scores, never
include restricted records; a test compares Staff's results with and without restricted records
in the corpus and requires them to be identical. For each project the hits belong to, the ledger
resolves every topic, and each hit takes its standing from that topic's evidence profile. The
response lists the decisions in force next to the hits, so the answer is always one glance away
from the noise. The UI falls back to search when a question is not about one decision.

### Web UI

Static HTML, CSS and JavaScript shipped inside the package and served by the API at `/`. No
frameworks, CDNs or build step; the fonts (Space Grotesk, Inter and JetBrains Mono, SIL OFL) are
bundled, so the demo runs offline. The visual language is a register: paper and ink, hairline
rules, and colour only where it carries meaning (in force, replaced, never approved, outdated).

- **Ruling:** the value in force, when and by which record, why, what it replaced, confirmations,
  open items and confidence with its reasons. Every record ID opens the record, subject to the
  viewer's access.
- **What a search would have shown you:** the evidence profile as a strip of records, oldest
  first. **Still in circulation:** drift as a table, with a generated correction notice.
- **Catch up:** a window between two dates; each change opens the decision at that moment.
- **Time travel:** each dated record is a marker in one of three lanes (decisions, noise,
  questions), labelled by act. Dragging the slider or clicking a marker re-resolves the ledger
  at that moment. Records after the cursor are dimmed.
- **Role comparison:** the same answer for roles with equal or *narrower* access only
  (`/api/v1/roles`), so a viewer can check what others would see without ever seeing what a more
  privileged role sees.
- **Safety:** all API text is inserted as text nodes, never parsed as HTML. Only the newest
  request may render, so out-of-order responses while dragging cannot show a stale answer.
  Switching project clears the previous answer immediately.

### Authentication (`auth.py`)

| Mode (`PRECEDENT_AUTH`) | Where the role comes from | Use |
|---|---|---|
| `demo` (default) | The `role` parameter | The UI's role picker: shows what each role would see |
| `token` | A signed JWT (HS256) in `Authorization: Bearer` | Any deployment where callers are not trusted |

In token mode, the algorithm is pinned (unsigned `alg=none` and algorithm-confusion tokens are
rejected), `exp`, `sub` and `role` are required, and a `role` parameter that differs from the
token gives 403. A missing or weak signing key (under 32 bytes) makes the API refuse requests
rather than accept unverifiable tokens. `precedent token issue` issues tokens; in production an
identity provider would. The MCP server fixes its role at startup and needs no token.

### Question parser (fine-tuned FLAN-T5)

`parse_question` reads a question into project, attribute and as-of time.

1. **Rules first.** An exact project ID or name, an exact attribute and no unread date phrase
   make the reading *confident*, and the model is not called.
2. **Otherwise the model.** FLAN-T5-base, fine-tuned to output
   `project=<name as written>; attribute=<canonical>; date=<ISO>; intent=<...>`.
3. **Grounding.** The project the model names must occur in the question (exactly or as a close
   match). Words it invented are dropped. A deterministic resolver maps the written name to a
   project: ID, exact name, name inside the span, unique first word, then fuzzy match.
4. **Fallback.** An invalid or missing model reading falls back to the rules, and so does any
   model error. The API loads the model in a background thread at startup; until it is ready,
   questions are parsed by rules (`/ready` reports `question_parser`).

Training data (`ml/parser_data.py`): hand-written and Qwen3-generated templates, attribute
synonyms, eight date formats, typos, IDs and partial names. Every training name, real or
synthetic, is paired with a random attribute, so the model cannot infer the project from the
attribute. Test examples use unseen templates on unseen projects.

### Verified rewriting

`POST /ask` with `"rewrite": true`:

1. The local LLM receives **only the composed answer**, which was already built from records the
   viewer may read, and is asked to restate it with every value, date and ID kept exactly.
2. Any reasoning trace the model emits is stripped.
3. Each sentence is scored by HHEM-2.1 against the composed answer plus the cited records.
   HHEM is rebuilt as a T5 token classifier from local FLAN-T5-base and loaded with the
   published weights, so no `trust_remote_code` and no model-repository code runs.
4. The **fact lock** checks deterministically that the approved value is present and that
   unapproved, stale or superseded values appear only in sentences marking them as such.
5. If any sentence fails either check, the response carries the composed answer and the reason.

Both models load once, in one background thread (concurrent first imports of `transformers`
proved unsafe), and `/ready` reports their state, including any load error.

### Handover pack

For a person, an as-of time and a reader's role, `build_handover` walks the person's records
(authored documents, messages, chaired meetings, owned tasks) through the same classified
claims and ledger used for answers:

| Section | Rule |
|---|---|
| Decisions | Approved documents they authored; *in force* if it is the ledger's current decision, else *superseded* |
| Open tasks | Their tasks with status Open or In progress; flagged if the source document has since been superseded |
| Questions | Their questions, each with the decision that now answers it, or *open* if none exists |
| Ideas never approved | Their proposals and alternatives whose value never appears in the approved history |
| Outdated repeats | Their stale echoes of a value that differs from the approved one |
| Knowledge concentration | Projects where every approved decision visible to the reader was authored by them |

Records the reader may not read, or in projects the reader may not open, are excluded before
any of this is computed, so restricted work leaves no trace, not even a count.

### MCP server

`precedent mcp` exposes the product to AI agents over the Model Context Protocol (stdio). The
agent's role comes from `PRECEDENT_MCP_ROLE`, set by whoever deploys the agent, and is validated at
startup. No tool has a role parameter, so nothing an agent reads or is told can change its access.
The default is External, which can read nothing. Every result carries `viewed_as`.

### Planned components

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
