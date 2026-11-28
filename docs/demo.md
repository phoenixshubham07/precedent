# Demo playbook

The final assessment gives 8 minutes: 1 problem, 1 architecture, 3 live demo, 1 unseen test,
2 questions. Ties are broken by functionality, engineering quality, then live benchmark.

## Before the jury arrives (15 minutes earlier)

| Step | Command or action | Check |
|---|---|---|
| Keep WSL running | Open a WSL terminal and leave it open (WSL stops Docker when idle) | `docker ps` works |
| Database stack | `docker compose up -d --wait` | `docker compose exec api precedent db check --url postgresql://precedent_app:precedent-app-dev@postgres:5432/precedent` prints 0 / 0 / 670 / 536 |
| Local LLM | Ollama running in WSL with `qwen3:4b` | `curl localhost:11434/api/version` |
| App with models | `precedent serve --port 8000` (venv) | `curl localhost:8000/ready` shows `question_parser: ready`, `answer_verifier: ready` (about 1 minute after start) |
| Browser | Open `http://localhost:8000`, zoom 110% | Atlas checkout shows Tuesday 10:00 |
| Terminal for the unseen test | Venv active, in the repo | `precedent benchmark --self-check` prints 900/900 |
| Fallback | `docs/img/*.png` open in a tab | If anything fails live, narrate from screenshots |

The demo needs no internet. The UI has no external assets and all models are local.

## The 8 minutes

### 1. Problem (1 min)

> "When someone leaves, their decisions stay behind in documents, chats and meetings. Search finds
> them, but can't tell approved from draft, rumour or outdated copy. In this dataset, the newest
> record on every project is an unapproved note, and old values are repeated more often than the
> current decision. A typical RAG system answers from exactly those records. And one leaked
> restricted answer scores zero."

Show the RAG shoot-out table (README, *Results*): RAG 10/20 current, 4/20 historical, 8 of 8
restricted cases leaked, even when the prompt tells it the user's role.

### 2. Architecture (1 min)

Show the system diagram (README). Four sentences:

1. Access first: PostgreSQL row-level security returns only rows the viewer may read; with no role
   set, zero rows.
2. Every record is classified by what it does to knowledge: decision, revision, proposal, rumour,
   stale echo, question.
3. A time-aware ledger replays what existed at the requested moment: authority, then supersession.
4. Models assist and are verified: a fine-tuned FLAN-T5 reads questions; a local LLM rewrites
   answers only if every sentence passes HHEM-2.1 and a fact lock.

### 3. Live demo (3 min)

| # | Do | Say |
|---|---|---|
| 1 | Atlas checkout, viewing as Staff | "Approved value, why it changed, the records that prove it. Friday 20:00 is flagged: newest record, never approved." |
| 2 | Click the **D** marker (first approval) on the timeline | "Time travel: on 5 August the answer was Friday 18:00." |
| 3 | Click **P** (proposal) | "Before approval: nothing approved, and it says so instead of guessing." |
| 4 | Click **Now**, then Ember mobile | "Restricted. Staff get a refusal with nothing inside it." |
| 5 | Switch to **Manager** | "Same question, Manager role: the answer. Comparison panel only ever shows roles with less access." |
| 6 | Back to Staff, tick **Plain English (verified)**, ask *why did the launch window for atlas chekout change?* | "Typo and synonym: the fine-tuned FLAN-T5 read it. The rewrite is shown because every sentence was verified." |
| 7 | **Handover** tab, Manager, Staff 01 | "Someone leaves: four projects where only they made decisions, tasks to reassign, questions with their answers." |

If time remains: `docker compose exec api precedent db check …` to show 0 rows without a role.

### 4. Unseen test (1 min)

```bash
precedent benchmark --queries <jury file> --out runs/jury
```

Open `runs/jury/answers.csv`. If the jury asks to change an interpretation (see `docs/rules.md`),
it is a one-line config change.

### 5. Questions (2 min): see below

## Questions to expect, with answers

**"Isn't this just rules? Where is the ML?"**
The ledger is deliberately deterministic: answers must be auditable and exact. ML is where text
is open-ended. The FLAN-T5-base parser reads unseen phrasing at 99.1% versus 68.0% for rules, on
held-out templates *and* held-out projects. HHEM-2.1 verifies generated text. We measured both,
including where they fail.

**"How do you know the parser isn't overfitting?"**
The test split uses phrasing templates never seen in training, about projects never seen in
training. The first model scored 8.5% on projects because it learned "attribute means project"
(shortcut learning). We found it from the failures, decorrelated the data, added synthetic names
and grounding, and only then reached 99%. Best checkpoint by validation; it overfit after epoch 2.

**"Why not just use an LLM for everything?"**
We tested that design: 10/20 current, 4/20 historical, 8 leaks out of 8. LLMs answer from what
looks relevant and recent; this task needs authority and time.

**"HHEM is a published model; what did you add?"**
We measured it on our domain: it accepted 29 of 30 wrong values, because the wrong value is
*mentioned* in the evidence. The fact lock brought that to 0/30 without losing faithful sentences.
We also load it without `trust_remote_code`.

**"Why PostgreSQL and not a vector database?"**
At 670 records, a separate vector store adds a second copy of the data that does not enforce
access. PostgreSQL gives relational queries, pgvector, full-text and row-level security in one
place, so a buggy query cannot return a restricted row.

**"Can't the API just claim to be Manager?"**
In demo mode, yes: that is how the UI shows each role. In token mode the role comes only from a
signed JWT; mismatched claims get 403, and forged, expired and `alg=none` tokens get 401. The MCP
server fixes the agent's role at startup.

**"How do you test for leaks?"**
A red-team suite derives secrets from the data (134 restricted IDs, 6 restricted-only values) and
attacks every surface with injection, homoglyphs, enumeration and value guessing. 0 leaks, on both
backends, in CI.

**"What about real company data?"**
Real text is messier, so more questions would go to the parser and more classification to a
learned model (planned). The access model, ledger and verification are designed for that: rules
where certainty matters, models where language varies, measurements for both.

**"What would you do next?"**
A faster parser runtime (CTranslate2; Windows GPU launch overhead makes it 1.8 s now, 0.66 s in a
Linux container); hybrid retrieval for open questions; a learned act classifier; an identity
provider for tokens.

**"What did you build versus reuse?"**
See `docs/contributions.md`: every library, model and tool, and AI assistance, is listed.

## Numbers to remember

| Claim | Number |
|---|---|
| Independent metadata suite | 900/900 |
| Practice queries | 14/14 |
| RAG baseline | 10/20 current, 4/20 historical, 8/8 leaks |
| Parser | rules 68.0% → hybrid 99.1% (456 held-out questions) |
| Verifier, wrong values accepted | HHEM 29/30 → with fact lock 0/30 |
| Red-team | 0 leaks, every surface, both backends |
| Tests | 164, plus CI on every push |
