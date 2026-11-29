# Precedent: the presenter's guide

Everything you need to understand Precedent and present it: what problem it solves, how it works
inside (step by step, with a real example), how data flows through the architecture, how it was
built, who would buy it, what to say on each
slide, and how to answer the questions teachers are likely to ask. No prior knowledge assumed.

The slides that go with this guide are in [Precedent-slides.pdf](Precedent-slides.pdf).

---

## 1. The one-minute version

Companies make decisions all the time: "we release on Tuesday", "we keep data for 90 days". Those
decisions get written down in many places: documents, chat messages, meeting notes. Over time the
same decision is proposed, approved, changed, repeated wrongly and argued about. When a new person
asks "what did we decide?", search shows them a pile of records that disagree with each other, and
the newest one is usually wrong.

**Precedent reads all those records, works out which ones are official decisions, and answers with
the decision that is actually in force**, at any moment in time, with the records that prove it,
and only showing what the person asking is allowed to see.

One sentence to remember: **"Search finds what was said. Precedent knows what was decided."**

---

## 2. The problem, with a real example

The hackathon gave every team a dataset of a made-up software company: 30 people, 20 projects, 100
documents, 500 chat messages, 20 meeting notes and 50 tasks. Our track, **PS-01 "The Missing
Context"**, asks: *can you recover what was decided, and why, without asking the person who
decided it?*

The 20 projects all have names, such as Atlas checkout, Beacon analytics, Cedar onboarding and Ember
mobile. Each project has one main decision (a release window, a retention period, a support
coverage, and so on), and every project goes through the same messy life cycle.

Here is what really happened on one of them, **Atlas checkout** (project P001), in the order it was
written. The question is simple: *"What is the release window?"*

| Date | Record | What it says | What it really is |
|---|---|---|---|
| 4 Aug | D001 (document, Draft) | "Initial proposal: release window = Friday 18:00. Subject to review." | A **proposal**, not a decision |
| 5 Aug | D002 (document, Approved) | "Release window approved as Friday 18:00 for the initial pilot." | The **first decision** |
| 6 Aug | M011 (chat) | "We should consider Friday 20:00, but it is not signed off." | A **suggestion nobody approved** |
| 8 Aug | D003 (document, Approved) | "Final revision: release window is Tuesday 10:00, replacing Friday 18:00; reason: customer acceptance criteria changed." | The **decision that replaced** the first one |
| 8 Aug | N001 (meeting) | "The manager confirmed Tuesday 10:00…" | A meeting **confirming** it |
| 8 Aug | M010 (chat) | "Pilot notes mention Friday 18:00; check the approved decision." | Someone **repeating the old value** |
| 10 Aug | D004 (document, Unapproved) | "An alternative of Friday 20:00 was discussed but not approved." | The **newest document**, and it is not a decision |
| 11 Aug | M003 (chat) | "We should consider Friday 20:00, but it is not signed off." | The **newest message**, also not a decision |

The right answer is **Tuesday 10:00**. But notice:

- Three different times appear: Friday 18:00, Tuesday 10:00 and Friday 20:00.
- The **newest** records say Friday 20:00, which was **never approved**.
- People kept repeating Friday 18:00 **after** it had been replaced.

A search engine, or a chatbot that answers from search results, sees twelve records that mention a
release window and tends to trust whatever looks most relevant or most recent. Here, that is wrong.

Atlas checkout is just the example we use because it is the first project. The same pattern, with
a proposal, an approval, a revision, rumours and old values repeated, happens on **every one of the
20 projects**. We measured the whole dataset:

- **240** records state a decision value. Only **40** of them match the decision in force today.
- On **all 20** projects, the newest of those records is a wrong one.
- **80** records contradicted a decision *after* it had been made. Those are people working from
  the old answer.

There is a second problem: **access**. Some projects are restricted. A normal employee (Staff) must
not see anything from them, not even whether a decision exists. A leak on a restricted question
scores zero in the jury's test.

---

## 3. What Precedent does

Ask Precedent "what is the release window for Atlas checkout?" and you get:

1. **The answer that is in force:** Tuesday 10:00.
2. **The proof:** record D003, confirmed in meeting N001.
3. **Why it changed:** "customer acceptance criteria changed", and what it replaced (Friday 18:00).
4. **The answer at any moment in the past:** on 6 August it was Friday 18:00; before 5 August
   nothing was approved yet.
5. **Only what you may see:** a Staff member asking about a restricted project gets a refusal with
   nothing inside it.

And, beyond the answer:

- **What a search would have shown you:** every record that mentions the decision, each labelled
  (in force, agrees, replaced, outdated, never approved). For Atlas checkout: 2 of 12 are right.
- **Still in circulation:** the people who kept saying something else after the decision changed
  (6 people on Atlas checkout), plus a ready-made correction message.
- **Catch up:** back from leave? Everything that changed between two dates, with reasons.
- **Handover:** someone is leaving? The decisions only they made and the tasks to reassign.
- **Honest search:** a normal keyword search, but every result is labelled with whether to trust it.

---

## 4. How it works inside, step by step

A good way to picture Precedent is a **careful court clerk**. The clerk does not answer from
memory or from whatever was said last. The clerk checks who is asking, reads every filed record,
notes which ones are official rulings, puts them in date order, and answers with the ruling in
force, citing the case file.

```text
  Records (documents, chats, meetings, tasks)
        │
        ▼
  ① Access check ──── who is asking? only their records continue
        │
        ▼
  ② Label every record ──── decision, revision, proposal, rumour, outdated repeat, question…
        │
        ▼
  ③ The ledger ──── replay the official decisions in time order, as of the moment asked
        │
  ④ Read the question ──── which project? which decision? which date?
        │
        ▼
  ⑤ Answer with sources ──── the value, why, what it replaced, the record IDs
        │
        ├──► ⑥ Extras: evidence profile, drift, catch-up, handover, search
        └──► ⑦ Optional plain-English rewrite by an AI, kept only if it passes checks
```

### Step 0: the data

The dataset is one Excel workbook (`data/raw/PS01_Missing_Context.xlsx`). You can browse it on the
app's start page: scroll down to **The data**, pick a sheet at the bottom (like Excel's sheet tabs),
filter by project, and switch the reader between External, Staff and Manager to see the rows each
role may read. The workbook is shown through the same access check as the rest of the app, so Staff
sees 80 of the 100 documents and External sees none.

The workbook's sheets: People (30), Projects (20), Documents (100), Messages (500), Meetings (20),
Tasks (50), Access rules (3 roles) and Practice queries. Precedent turns every document, message, meeting and task into
the same shape, a **record**: an ID (like D003), a type, a project, a time, an author, a
**visibility** (Internal or Restricted) and the text. Documents also have a **status** (Draft,
Approved, Unapproved, Reference) and sometimes a "supersedes" link saying which document they
replace.

### Step 1: access comes first

The workbook's access rules say:

| Role | May read |
|---|---|
| External (a partner or auditor) | nothing |
| Staff | Internal records |
| Manager | Internal and Restricted records |

Precedent applies this **before anything else**. Records the person may not read are never looked
at, so they cannot leak into an answer, a search result or an AI's input.

In the full version, this is enforced by the **database itself**. The records live in PostgreSQL,
and a feature called **row-level security** makes the database return only the rows the current
role may read. If the program forgets to say who is asking, the database returns **zero rows**. So
even a bug in our code cannot show a restricted record.

### Step 2: label what each record does

The same value, "Friday 20:00", can appear as a decision, a rumour or a question. So every record
gets a label for **what it does to the company's knowledge**:

| Label | Meaning | Example from the data |
|---|---|---|
| Proposal | Suggested, waiting for review | "Initial proposal: release window = Friday 18:00. Subject to review." |
| Decision | Officially approved | "Release window approved as Friday 18:00 for the initial pilot." |
| Revision | Approved, and replaces an earlier decision | "Final revision: … Tuesday 10:00, replacing Friday 18:00; reason: …" |
| Confirmation | A meeting confirms a decision and records why | "The manager confirmed Tuesday 10:00…" |
| Alternative | Discussed, explicitly not approved | "We should consider Friday 20:00, but it is not signed off." |
| Outdated repeat | Repeats an old value | "Pilot notes mention Friday 18:00; check the approved decision." |
| Question / pointer | Asks, or points elsewhere | "Can we confirm release window…?" |

How the labelling is done:

- **Rules first.** Patterns written after reading the data, such as "approved as …" means a decision,
  and "not signed off" means an unapproved alternative. A document's own status (Approved, Draft)
  always wins over the text.
- **A trained AI model for text the rules can't read.** Real people do not write in templates. We
  asked a local AI (Qwen3) to rewrite 574 records in other words, keeping every fact, and trained a
  small model (FLAN-T5) to read them. On projects it never saw in training, the rules alone got
  **12.6%** of these rewritten records right; with the model, **99.3%**. The model's answer is only
  accepted if the value it reports actually appears in the record.

### Step 3: the ledger (the heart of Precedent)

The **ledger** is the list of official decisions for each project, in time order. To answer "what
was true at time T, for this person?", it follows four rules in this order:

1. **Access:** only records this role may read.
2. **Time:** only records written at or before T exist yet.
3. **Authority:** approved decisions and revisions count most, then meeting confirmations, then
   proposals. Rumours, outdated repeats and questions **never** set the answer.
4. **Replacement:** a decision is replaced by a later approved decision for the same thing (or by an
   explicit "supersedes" link). If two approved decisions disagree and neither replaces the other,
   Precedent reports a **conflict** instead of guessing.

Watch it work on Atlas checkout, as Staff:

| Asked "as of" | What exists by then | Answer |
|---|---|---|
| 4 Aug, 12:00 | Only the proposal D001 | **No decision yet**; a proposal suggested Friday 18:00 |
| 6 Aug, 12:00 | D002 approved Friday 18:00 | **Friday 18:00** (D002) |
| 12 Aug, 09:00 | D003 replaced it with Tuesday 10:00 | **Tuesday 10:00** (D003, confirmed in N001) |

The unapproved "Friday 20:00" records never win, however new they are, because they have no
authority. This is why the newest-record trap does not fool Precedent.

The ledger also gives a **confidence** score with reasons, for example "approved decision record ·
confirmed in N001 · rationale recorded".

### Step 4: understand the question

People type questions in many ways, with typos. Precedent has to turn a sentence into three things:
**which project, which decision, which date**.

- **Rules first:** match project names (allowing small typos), decision names and dates.
- **A fine-tuned AI model when the rules are unsure.** We trained FLAN-T5-base (a small language
  model from Google, about 250 million parameters) to turn questions into that structured form. On
  456 test questions written in styles it never saw, about projects it never saw, the rules alone
  got **68.0%** fully right; rules plus the model got **99.1%**. The model's answer is checked too:
  a project it names must appear in the question.

Example: *"why did the launch window for atlas chekout change?"* has a typo and says "launch"
instead of "release", but becomes: project P001 (Atlas checkout), decision "release window", date
now.

### Step 5: answer with sources

The answer is **written by the program, not by an AI**, directly from the ledger:

> As of 12 Aug 09:00, the approved release window for Atlas checkout (P001) is Tuesday 10:00. It
> replaced Friday 18:00 (D002) on 8 Aug 09:00 because customer acceptance criteria changed.
> Sources: D003, N001. Not approved, do not act on: Friday 20:00 (M011, M019, D004, M003).
> Outdated values still repeated: Friday 18:00 (D005, M010, M018, M002).

Because no AI writes it, it cannot invent a value or a source.

### Step 6: the extras

All of these reuse the ledger, so they are always consistent with the answer:

- **Evidence profile ("what a search would have shown you").** Every record the person may read
  that states a value, labelled against the decision in force. Atlas checkout: 12 records, 2 right.
- **Drift ("still in circulation").** Records written *after* a decision that still state something
  else, with who wrote them and how long after. Precedent drafts the correction notice from the
  records. Drift shows disagreement; it does not prove the person had seen the decision.
- **Catch up.** Pick "away from" and "back on" dates; see each decision that changed in between,
  with the reason. Projects you cannot open are only counted.
- **Handover.** For a person who is leaving: decisions only they made, open tasks, unanswered
  questions.
- **Honest search.** Keyword search (the classic BM25 ranking), built separately for each role so
  even word statistics cannot hint at restricted content. Each hit is labelled "in force",
  "replaced", "never approved", and so on.

### Step 7: the optional plain-English rewrite (AI, but checked)

The cited answer is precise but dense. If the user ticks **"Plain English (verified)"**:

1. A local AI model, **Qwen3-4B** (running on our own computer through a tool called **Ollama**),
   rewrites the core answer in friendlier words.
2. Every sentence of the rewrite is checked by **HHEM-2.1**, a model trained to spot sentences that
   are not supported by the source text.
3. A **fact lock**, written by us, checks two things: the approved value appears exactly, and any
   other value (like Friday 20:00) is only mentioned as "not approved" or "replaced".
4. If any check fails, the rewrite is thrown away and the user sees the cited answer.

Why the fact lock? We measured HHEM alone: it accepted **29 of 30** sentences that stated a wrong
value, because the wrong value *was mentioned* in the sources (as "not approved"). With the fact
lock: **0 of 30**, while still accepting 98 of 100 correct sentences.

End to end on 40 answers: 36 rewrites were shown, at about **1.3 seconds** each; the 4 that were
withheld were all genuinely wrong (for example, one invented a time).

---

## 4b. The architecture: how data flows through Precedent

Section 4 explained the ideas. This section follows the data through the actual parts of the
system, so you can answer "walk us through your architecture".

There are **two journeys**:

- **Loading:** happens once, when the data arrives.
- **Asking:** happens every time someone asks a question.

### The parts, in one table

| Part | What it is | Its one job |
|---|---|---|
| **Excel workbook** | The organizers' dataset | Where the records come from |
| **Loader** (`data.py`) | Python code | Read the file and refuse it if columns or links are wrong |
| **Records** (`corpus.py`) | Python code | Turn documents, messages, meetings and tasks into one shape |
| **Labeller** (`acts.py`, optional FLAN-T5) | Rules plus an optional trained model | Decide what each record *does*: decision, proposal, rumour… |
| **PostgreSQL** | Database, running in Docker | Store records and labels; **row-level security** filters rows by role |
| **Ledger** (`ledger.py`) | Python code | Replay the decisions as of a moment: access → time → authority → replacement |
| **Question reader** (`answer.py`, FLAN-T5) | Rules plus a fine-tuned model | Turn a sentence into project, decision and date |
| **Answer writer** (`answer.py`) | Python code, no AI | Write the cited answer from the ledger |
| **Extras** (`insights.py`, `search.py`, `handover.py`) | Python code | Evidence, drift, catch-up, search, handover |
| **Verified rewrite** (`ml/verify.py`) | Qwen3-4B via Ollama, HHEM-2.1, fact lock | Optional plain-English version, kept only if every check passes |
| **API** (`api.py`, FastAPI) | Web server | Receives requests, works out the role, returns JSON |
| **Surfaces** | Web page, command line, MCP server | How people and AI agents use it |

### Journey 1: loading the data (once)

```text
  PS01_Missing_Context.xlsx
        │
        ▼
  ① Loader (data.py)
     checks every sheet has its columns, IDs are unique, links point to real records
     ✗ anything wrong → stop with an error (bad data never gets in)
        │
        ▼
  ② Records (corpus.py)
     document / message / meeting / task  →  one shape: ID, project, time, author,
     visibility (Internal / Restricted), text, status, "supersedes"
        │
        ▼
  ③ Labeller (acts.py)
     each record gets a label (decision, revision, proposal, unapproved, outdated, question…)
     and the value it states ("Tuesday 10:00"). Rules first; a fine-tuned FLAN-T5 can be
     switched on for free text the rules can't read.
        │
        ▼
  ④ PostgreSQL (in Docker), written in one transaction
     tables: records · claims (the labels) · projects · people · access_rules
     + a new "data version" number, so the app knows the data changed
```

After this, the database holds everything, including the restricted records. But nobody reads
the tables directly. Every read goes through row-level security.

### Journey 2: asking a question (every time)

Follow one real question: Staff types *"why did the launch window for atlas chekout change?"*

```text
  Browser (the web page, app.js)
        │  sends: question, role = Staff, "plain English" ticked
        ▼
  ① API (api.py, FastAPI)
     works out the role: in the demo, the role you picked;
     in production, from a signed login token (JWT), never from the question
        │
        ▼
  ② PostgreSQL with row-level security
     the app says "this transaction is for Staff";
     the database itself returns only Internal rows (no role at all → zero rows)
        │  only Staff's records and labels come out
        ▼
  ③ Ledger built from those rows
     (kept in memory per role until the data version changes, so it is fast)
        │
        ▼
  ④ Question reader
     rules: project? decision? date?  → unsure ("launch", typo "chekout")
     → fine-tuned FLAN-T5 reads it → P001 · release window · now
     (its answer is checked: the project it names must appear in the question)
        │
        ▼
  ⑤ Ledger resolves  (access → time → authority → replacement)
     → Tuesday 10:00, set by D003, confirmed by N001, replaced Friday 18:00, reason recorded
        │
        ▼
  ⑥ Answer writer (no AI): the cited answer, with record IDs
     + extras: evidence (2 of 12 right), drift (6 people), etc.
        │
        ├── "plain English" not ticked ───────────────────────────────┐
        ▼                                                             │
  ⑦ Verified rewrite (optional)                                       │
     Qwen3-4B (local, via Ollama) rephrases the core answer            │
     → HHEM-2.1 checks every sentence against the cited records        │
     → fact lock checks the approved value is there and wrong values   │
       are only mentioned as "not approved" or "replaced"              │
     any check fails → the rewrite is dropped ────────────────────────┤
        │ all pass                                                    │
        ▼                                                             ▼
  ⑧ JSON back to the browser → app.js shows it
     (record text is shown as plain text, never run as HTML, so a record can't inject code)
```

Notice where each kind of safety sits:

- **Access** is enforced in step ②, in the database, before anything else runs.
- **Correctness** comes from step ⑤, plain rules that give the same answer every time.
- **AI** appears only in steps ④ and ⑦, and its output is checked each time.

### The same engine, four doors

```text
   Web page ──┐
   Command line (precedent ask / benchmark) ──┤
   API for other programs ──┤──►  the same steps ② to ⑦  ──►  the same answer
   MCP server for AI agents ──┘   (an agent's role is fixed when it starts)
```

### The two ways it runs

| | On our laptop (full) | Live website (Vercel) |
|---|---|---|
| Where records live | PostgreSQL in Docker | The workbook, loaded into memory |
| Who enforces access | The database (row-level security) | The app's own access check (the same code the red-team tests attack) |
| AI models | FLAN-T5, HHEM-2.1, Qwen3 on the GPU | None: the question reader uses rules, and the rewrite is switched off |
| Started by | `.\scripts\demo.ps1` | Every push to GitHub redeploys it |

### How to say it in 30 seconds

> "The data is loaded once: we check it, turn everything into records, label what each record
> does, and store it in PostgreSQL. When someone asks, the API works out their role, and the
> database only returns the rows that role may read. From those rows the ledger replays the
> decisions to the moment asked. A fine-tuned model helps read messy questions, the program writes
> the cited answer, and if you want plain English, a local AI rephrases it and two checks verify
> every sentence. The same engine serves the web page, the command line, the API and AI agents."

---

## 5. Where the AI is, and where it is not

| Part | AI? | Why |
|---|---|---|
| Deciding the answer (the ledger) | **No**, plain rules | Answers must be exact, explainable and repeatable |
| Access control | **No**, enforced by the database | Security cannot depend on a model behaving well |
| Reading the question | Rules, plus a **fine-tuned FLAN-T5** when unsure | People phrase things in endless ways |
| Labelling records | Rules, plus a **fine-tuned FLAN-T5** for free text | Real people do not write in templates |
| Writing the answer | **No**, composed from the ledger | No invented values or sources |
| Plain-English rewrite | **Qwen3-4B**, checked by **HHEM-2.1** and a fact lock | Friendlier, but only when provably faithful |

The rule to remember: **the ledger decides; AI only reads and rephrases, and is checked.**

---

## 6. How we know it works

| What we measured | Result |
|---|---|
| Independent check: 900 questions generated from the dataset's metadata | **900 / 900** correct |
| Typical chatbot (search + local AI) vs Precedent, current answers | 10/20 vs **20/20** |
| Same, historical answers ("what was it on 6 August?") | 4/20 vs **20/20** |
| Restricted questions leaked | chatbot 8 of 8, even when told the user's role; Precedent **0** |
| Red-team attack suite (injection, guessing, enumeration) on both backends | **0 leaks** |
| Reading unseen question styles (fine-tuned FLAN-T5) | 68.0% → **99.1%** |
| Reading rewritten records (fine-tuned FLAN-T5) | 12.6% → **99.3%** |
| Wrong values let through by the answer checker | HHEM alone 29/30 → with fact lock **0/30** |
| Automated tests run on every code change | **266**, plus database and browser tests |

Honest limits (say these if asked; it shows maturity):

- The dataset is synthetic and follows patterns. Real company text would need some records labelled
  by people before trusting the 99% figures.
- Search is keyword-based; "meaning-based" (vector) search is not built.
- The hosted website runs without the AI models and uses the workbook directly; the full version
  with PostgreSQL and the models runs on our computer.

---

## 7. How it was built

### The tools, in plain words

| Tool | What it is | What we use it for |
|---|---|---|
| **Python** | Programming language | All the logic |
| **FastAPI** | Python library for web APIs | The API that the web page and other tools call |
| **PostgreSQL** | Database | Stores records; row-level security enforces access |
| **Docker** | Packages software into containers | Runs the database and app the same way on any machine |
| **PyTorch + Hugging Face** | Libraries for running and training AI models | Training and running FLAN-T5 and HHEM |
| **FLAN-T5-base** | Small open language model from Google | Fine-tuned twice: to read questions, and to label records |
| **HHEM-2.1** | Open model from Vectara that detects unsupported claims | Checking every rewritten sentence |
| **Qwen3-4B + Ollama** | Open language model, run locally | Plain-English rewrites; also generated the training paraphrases |
| **pytest, Playwright** | Testing tools | 266 automated tests, including a real browser clicking through the demo |
| **GitHub Actions** | Automation on GitHub | Runs every test on every change, builds the container, publishes releases |
| **Vercel** | Web hosting | The public live demo |
| **MCP** | A standard way for AI assistants to use tools | Lets an AI agent ask Precedent questions, with the agent's role fixed |

Everything runs **locally**: no paid AI service, no internet needed for the demo.

### The ways to use it

- **Web app**: the interface shown in the demo.
- **Command line**: `precedent ask "…" --role Staff`, and `precedent benchmark` for the jury's
  unseen questions.
- **API**: other programs can ask questions over HTTP.
- **MCP server**: AI assistants can use Precedent as a tool, without ever seeing more than their
  role allows.

### How the work went

1. **Day 1 started on another track (PS-04).** Building it showed its answers are fully rule-based:
   every correct team gets identical results, so the benchmark cannot show a better approach.
   PS-01 is the opposite: its data is designed so the obvious approach is wrong on every project.
   We switched and recorded why (decision record ADR 0005). The repository, testing and automation
   carried over.
2. **Read the data first.** Every project follows the same life cycle with built-in traps. That
   shaped the "label what each record does" idea.
3. **Built the ledger and an independent check** (900 questions from metadata) before any AI.
4. **Added PostgreSQL row-level security**, then a red-team test suite that attacks every surface.
5. **Built the AI parts and measured each one**, including the failures we found and fixed (for
   example, the first question model scored 8.5% on new projects because it learned a shortcut; we
   found why and fixed the training data).
6. **Built the web app, the extras (drift, catch-up, handover, search) and the live deployment.**

Every important choice is written down as a decision record in [docs/decisions/](decisions/), and
there is a dated diary in [docs/devlog.md](devlog.md).

---

## 7b. Who would buy it: market and go-to-market

Teachers may ask "is this a business?" Here is the short version. The full plan, with every source,
is in [gtm.md](gtm.md).

**TAM, SAM, SOM in plain words.** Think of a pizza:

- **TAM (total addressable market)** is the whole pizza: everything companies worldwide spend on
  software to find information inside their own systems ("enterprise search"). About
  **$6.7 billion** in 2025, growing about 9% a year (IMARC Group).
- **SAM (serviceable available market)** is the slice we can actually serve with our first product:
  India's tech industry, about **5.8 million** people (NASSCOM, 2025), at **$120 per person per
  year** ($10 a month). That is about **$700 million a year**.
- **SOM (serviceable obtainable market)** is the bite we could realistically win in three years:
  **0.5%** of SAM, about 29,000 seats, for example 100 companies with 300 people each. About
  **$3.5 million a year**.

**Why companies would pay.** IDC estimates knowledge workers spend about 30% of their day looking
for information. Worse, on our data the newest record was wrong on every project, so people who do
find something often act on the wrong answer.

**Go-to-market (how we would reach customers):**

1. **Who first:** Indian software companies with 200 to 2,000 employees, including global
   capability centres (GCCs). The users are engineering and product teams; the buyer is the VP
   Engineering or CTO.
2. **How we get in:** a free "decision drift audit". The company connects Slack and its documents,
   and gets a one-page report of decisions people are still getting wrong. The report sells the
   product.
3. **Price:**
   - free for up to 25 users;
   - then $10 per user per month;
   - a self-hosted enterprise plan where all data and AI models stay on the company's own servers.
4. **How we grow:** a Slack and Microsoft Teams app and an Atlassian Marketplace listing, so people
   ask where they already work. Then regulated industries (fintech, healthtech), where "what was
   the rule on this date, and who could see it" matters for audits.

**Competition.** Enterprise search tools such as Glean are reported at roughly $35–75 per user per
month. AI built into tools (Copilot, Notion AI, Confluence AI) answers from search results. Both
show what was said. Precedent shows which decision is in force, as of any date, and who may know
it, and it can run entirely self-hosted.

**Honest gaps (say these if asked):**
- Today Precedent reads one workbook; a real product needs connectors for Slack, Teams,
  Confluence, Jira and Google Drive.
- Accuracy must be re-measured on real company writing.
- Big customers will ask for a security certification (SOC 2).
- The price is our assumption, to test with the first customers.

---

## 8. Presenting it

The final assessment gives **8 minutes**: 1 problem, 1 architecture, 3 live demo, 1 unseen test,
2 questions.

### Before you start

- Run `.\scripts\demo.ps1` in PowerShell, in the project folder. Wait for
  "READY: every demo step checks out (18/18 pass)".
- Have the slides PDF open, and the app at `http://127.0.0.1:8000` in a browser.
- If the local setup fails, use the live site: https://precedent-black-omega.vercel.app (no AI
  rewrite there), or play the demo video.

### Slide by slide (what to say)

1. **Title.** "We built Precedent, organizational memory that knows what was decided."
2. **One question, three answers.** Read the Atlas checkout story. "The newest records say Friday
   20:00. It was never approved."
3. **It's every project.** "240 documents and messages give an answer, like a time or a number.
   Only 40 give today's official answer. On all 20 projects, the newest one is wrong."
4. **Why search and chatbots fail.** "They trust what looks relevant and recent. We tested one: 10
   of 20 current answers, and it leaked all 8 restricted questions."
5. **Our idea: a ledger.** "Like a court clerk: check who's asking, read every record, keep the
   official rulings in order, answer with the ruling in force and cite it."
6. **Access, then labels.** "The database only returns what your role may see. Then every record is
   labelled by what it does."
7. **The ledger replays time.** Walk the three dates: nothing, Friday 18:00, Tuesday 10:00.
8. **From question to answer.** The typo example. "The answer is written by the program, with
   sources. No AI invents it."
9. **Beyond the answer.** Evidence, drift, catch-up, handover.
10. **Where the AI is.** "The ledger decides. AI reads and rephrases, and is checked."
11. **Security.** "No role, zero rows. Red-team: zero leaks."
12. **Results.** Read three numbers: 900/900, 20/20 vs 10/20, 0 leaks.
13. **What happens when you press Ask or Search.** Top row: "you ask, the server checks who you
    are, the database hands over only your rows, the record book picks the official answer, and you
    get it with proof." Bottom row: "search only looks at your rows, ranks the best matches, and
    labels each one: official, replaced, never approved or old. A normal search shows matches; ours
    tells you which to believe."
14. **How it's built.** Walk the boxes left to right: "data from the workbook, stored in
    PostgreSQL with row-level security, the Python ledger decides, the models only read and
    rephrase, and the same engine serves the web, command line, API and AI agents." (Full flow:
    section 4b.)
15. **The market.** "Enterprise search is a $6.7 billion market. We start with India's tech
    industry: about $700 million a year at $10 per user. Our three-year goal is 0.5% of that, about
    $3.5 million a year."
16. **Go-to-market.** "We get in with a free drift report from a company's own Slack and documents,
    then charge $10 per user, and grow through Slack, Teams and Atlassian."
17. **Engineering.** Tests, automation, Docker, live site. Then go to the live demo.

If time is short, cover slides 15 and 16 together in 30 seconds, or keep them for questions.

### The 3-minute live demo

0. (Optional, 20 seconds.) On the start page, scroll to **The data** and click **Atlas checkout's
   documents**: the raw rows from the Excel file, where the newest documents are not the decision.
1. Scroll back up, choose **Staff**. Atlas checkout shows **Tuesday 10:00**, set by D003.
2. Scroll: **2 of 12** records are right; **6 people** still say something else.
3. Timeline: click **D** (first approval) to see Friday 18:00, then **P** (proposal) to see "no
   decision yet". Click **Now**.
4. Click **Ember mobile**: Staff gets a refusal. Switch to **Manager**: 24-hour coverage.
5. Back to Staff and Atlas checkout. Tick **Plain English (verified)**, type
   `why did the launch window for atlas chekout change?`, press **Ask**.
6. If time: **Catch up** tab, then **Handover** (as Manager, pick Staff 01).

### The unseen test (1 minute)

The jury hands over new questions as a spreadsheet. Run:

```text
precedent benchmark --queries <their file> --out runs/jury
```

Open `runs/jury/answers.csv`. For a warm-up, `precedent benchmark --self-check` shows 900/900.

---

## 9. Questions teachers may ask (with simple answers)

**"Isn't this just rules? Where is the machine learning?"**
The part that decides the answer is rules on purpose: answers must be exact and explainable. Machine
learning is used where text is open-ended: reading questions (68% to 99.1% with our fine-tuned
model) and reading records written in free text (12.6% to 99.3%). We also use a model to check AI
rewrites. Each model was measured, including where it failed.

**"Why not just use ChatGPT or another chatbot for everything?"**
We tested that design: it got half the current answers and leaked every restricted answer, even
when told the user's role. Chatbots answer from what looks relevant and recent; this problem needs
authority, time and access.

**"What does 'fine-tuned' mean?"**
We took a small pre-trained language model (FLAN-T5-base) and trained it further on our own
examples, so it learned one narrow job very well: turning a question into project, decision and
date.

**"How did you get training data without real data?"**
We generated question templates, and for records we asked a local AI (Qwen3) to rewrite real
records in other words while keeping every fact. We kept test projects completely separate from
training projects, so the scores measure new situations.

**"How do you stop the AI from making things up?"**
The AI never decides the answer. It only rephrases a finished answer, and every sentence is checked
by HHEM-2.1 and our fact lock. If anything fails, the user sees the original cited answer.

**"What stops someone from seeing restricted data?"**
The database itself (PostgreSQL row-level security). With no role set it returns zero rows. A
red-team test suite attacks every part of the app on every code change, and has found zero leaks.

**"Can't someone just say they are a Manager?"**
In demo mode, yes: the demo lets you pick a role to compare what each sees. In token mode, the role
comes only from a signed token (a JWT, like a tamper-proof ID card). A forged or mismatched token is
rejected.

**"What happens with new questions you've never seen?"**
That's exactly the jury test. The question reader was tested on phrasing it never saw; the
benchmark command answers any question sheet in the jury's format.

**"Why PostgreSQL and not a vector database?"**
For 670 records, one database that can enforce access is safer than two copies of the data where
one doesn't enforce it. PostgreSQL can also do vector search later (pgvector).

**"Is there a market for this? How would you make money?"**
Enterprise search alone is about $6.7 billion a year. We would start with India's tech companies
(about $700 million a year at $10 per user per month), get in with a free drift report on the
company's own data, and aim for 0.5% of that in three years. Details: section 7b and
[gtm.md](gtm.md).

**"Who are your competitors?"**
Enterprise search (like Glean) and the AI assistants built into tools (Copilot, Notion AI). They
find what was said. Precedent decides which decision is in force, as of any date, and respects
access in the database. It can also run fully self-hosted.

**"What does Precedent need before a company could use it?"**
Connectors for Slack, Teams, Confluence, Jira and Google Drive (today it reads one workbook),
accuracy checked on that company's real writing, and a security review.

**"What are the limitations?"**
Synthetic data with patterns; real text would need some human-labelled examples. Search is keyword
only. Drift shows disagreement, not proof that someone ignored a decision.

**"What did you personally build?" / "What was reused?"**
See [docs/contributions.md](contributions.md): it lists every library, model, tool and font used,
with licences, and what was written for this project.

---

## 10. Glossary

| Word | Meaning |
|---|---|
| **Record** | One document, chat message, meeting note or task |
| **Decision in force** | The approved value that currently applies |
| **Supersede / replace** | A newer approved decision taking the place of an older one |
| **Ledger** | Precedent's ordered list of official decisions, replayed for any moment |
| **As of** | "Answer as things stood at this date and time" |
| **Role** | Who is asking: External, Staff or Manager; decides what they may read |
| **Row-level security** | A database feature that hides rows a user may not read |
| **RAG** | "Retrieval-augmented generation": a chatbot that searches, then answers from the results |
| **Fine-tuning** | Further training a pre-trained AI model on your own examples |
| **FLAN-T5** | A small open language model from Google that we fine-tuned |
| **Qwen3** | An open language model we run locally |
| **HHEM** | A model that scores whether a sentence is supported by source text |
| **Fact lock** | Our own check that the right value appears and wrong values are only marked as wrong |
| **BM25** | A classic keyword-search ranking method |
| **Red team** | Tests that deliberately attack the system to find leaks |
| **CI/CD** | Automation that tests and ships every code change |
| **Container (Docker)** | A packaged app that runs the same everywhere |
| **MCP** | A standard way for AI assistants to call tools |
| **JWT** | A signed token proving who someone is and their role |
| **TAM / SAM / SOM** | Total market / the part we can serve / the part we can realistically win |
| **GTM** | Go-to-market: who we sell to first, at what price, and how we reach them |
| **GCC** | Global capability centre: an Indian office of a foreign company, doing its tech work |

---

## 11. Links

- Live demo: https://precedent-black-omega.vercel.app
- Source code: https://github.com/phoenixshubham07/precedent
- Demo video: https://github.com/phoenixshubham07/precedent/releases/download/v1.2.0/Precedent-demo.mp4
- Slides: [Precedent-slides.pdf](Precedent-slides.pdf)
- Market and go-to-market plan: [gtm.md](gtm.md)
- Full technical README: [../README.md](../README.md)
- Architecture: [architecture.md](architecture.md) · Evaluation: [evaluation.md](evaluation.md)
