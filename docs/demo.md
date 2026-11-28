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
| Slides | `http://localhost:8000/deck.html` in a second tab | Arrow keys move; slide 2 is the problem, slide 3 the architecture |
| Fallback | `docs/img/*.png` open in a tab | If anything fails live, narrate from screenshots |

The demo needs no internet. The UI has no external assets and all models are local.

## The 8 minutes

### 1. Problem (1 min)

> "When someone leaves, their decisions stay behind in documents, chats and meetings. Search finds
> them, but can't tell approved from draft, rumour or outdated copy. In this dataset, 240 records
> state a decision value, and only 40 of them are right today. On every project, the newest one is
> wrong. 80 records contradicted a decision after it was made: people working from the old answer.
> A typical RAG system answers from exactly those records. And one leaked restricted answer
> scores zero."

Slide 2 of `/deck.html`, then the RAG shoot-out (slide 4): RAG 10/20 current, 4/20 historical, 8 of 8
restricted cases leaked, even when the prompt tells it the user's role.

### 2. Architecture (1 min)

Slide 3 of `/deck.html` (the README diagram is the backup). Four sentences:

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
| 1 | Atlas checkout, reading as Staff | "The ruling: Tuesday 10:00, in force since 8 August, set by D003. Why, what it replaced, who confirmed it." |
| 2 | Scroll to **What a search would have shown you** | "Twelve records state a release window. Two are right. The newest is a suggestion nobody approved, and that is what a RAG system answers from." |
| 3 | **Still in circulation** | "Six people kept saying something else after the change. Precedent names them and drafts the correction, from the record, not from a model." |
| 4 | Timeline: click **D**, then **P** | "Time travel: on 5 August it was Friday 18:00. Before that, nothing approved, and it says so instead of guessing." |
| 5 | **Now**, Ember mobile, then **Manager** | "Restricted: Staff get a refusal with nothing inside it, enforced by the database. Manager gets the answer." |
| 6 | **Catch up** tab, Staff | "Back from leave, 7 to 12 August: what changed, why, and how many people are still on the old value." |
| 7 | Decisions, tick **Plain English (verified)**, ask *why did the launch window for atlas chekout change?* | "Typo and synonym: the fine-tuned FLAN-T5 read it. The rewrite is shown only because every sentence passed verification." |
| 8 | If time: **Handover**, Manager, Staff 01 | "Someone leaves: four projects where only they made decisions, tasks to reassign." |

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

**"Your act classifier is regex. Won't real text break it?"**
Yes, and we measured it: on LLM paraphrases of held-out projects the rules get 12.6%. A
fine-tuned FLAN-T5-base reads what they miss: 99.3%, with no change at all on the real data, and
the rewritten-project suite goes from 206/270 to 270/270. Caveat we state ourselves: the test
holds out projects, not writers.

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

**"How do you know who is out of date? Isn't that just keyword matching?"**
Every record is classified by what it does (decision, revision, outdated repeat, unapproved
suggestion), and the ledger knows when each value was replaced. Drift is a record written after
the replacement that still states the old value. It is evidence of disagreement, not proof the
person saw the decision, so the UI says "may be working from the old answer".

**"Could the correction notice be wrong?"**
It is assembled from ledger fields: value, record, time, reason, replaced and unapproved values.
No model writes it.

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
| Value statements that are right today | 40 of 240; newest is wrong on 20/20 projects |
| Records contradicting a decision after it was made | 80 |
| Independent metadata suite | 900/900 |
| Practice queries | 14/14 |
| RAG baseline | 10/20 current, 4/20 historical, 8/8 leaks |
| Parser | rules 68.0% → hybrid 99.1% (456 held-out questions) |
| Verifier, wrong values accepted | HHEM 29/30 → with fact lock 0/30 |
| Act classifier on rewritten records | rules 12.6% → hybrid 99.3%; suite 206/270 → 270/270 |
| Red-team | 0 leaks, every surface, both backends |
| Tests | 247 (238 + 9 PostgreSQL), plus CI on every push |
