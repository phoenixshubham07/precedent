# Evaluation

## How the jury scores PS-01

| Criterion | Marks |
|---|---|
| Answer correctness | 3 |
| Evidence and rationale | 2 |
| Conflict and time handling | 2 |
| Authorization and uncertainty | 2 |
| Efficiency / usable evidence | 1 |

Values, rationale and source IDs are compared with a hidden key for 16 unseen queries. Any
restricted disclosure scores zero for that query.

## Running the benchmark

```bash
precedent benchmark                                  # the 14 practice queries
precedent benchmark --queries jury_queries.xlsx      # evaluation day: held-out sheet, unchanged
precedent benchmark --self-check                     # plus the metadata-derived suite
```

Outputs `runs/benchmark/answers.csv` (status, value, rationale, sources, answer text per query)
and `answers.json` (full evidence). A bad row, such as an unknown role, is reported and the rest
still run.

## Independent check: the metadata-derived suite

There is no public answer key, and grading the text pipeline against itself would prove nothing.
`synthesize_suite` therefore builds expected outcomes from **document metadata only**: status,
timestamps, `supersedes_doc` and visibility. It reads no text.

For each of the 20 projects and each of the 3 roles, it probes just before the first record, and
one minute before, at, and one hour after every document event. That gives 900 cases, covering:
no records yet, draft only, first approval, revision, after the unapproved note, External refusal,
Staff refusal on restricted projects, and Manager access.

**Result (2026-11-28): 900/900.** Status and decision record match in every case.

## Current results

| Check | Result |
|---|---|
| Practice queries | 14/14 resolved: 12 answered with sources and rationale; Q005 and Q010 refused |
| Metadata-derived suite | 900/900 |
| Document act vs status metadata | 100/100 agree |
| Test suite | 59 tests, 91% coverage (ledger 99%, classifier 100%, database layer 100%) |
| Speed | 14 queries in about 2 ms |
| PostgreSQL backend vs in-memory | Identical on all 900 suite cases, for every role |
| Row-level security | No role set: 0 rows. External 0, Staff 536, Manager 670 records. App role cannot write. Role setting does not outlive its transaction |

| UI end-to-end (headless Chromium) | 5 scenarios: current answer; time travel by clicking records; restricted project as Staff vs Manager; typo question and record dialog; a fast 40-step slider sweep must end on the correct answer |

| Handover pack | 10 tests: in-force vs superseded decisions, knowledge concentration, restricted work invisible to Staff without a trace, ideas exclude ever-approved values, questions linked to answers, time bounds |
| MCP server | 6 tests via an in-process MCP client: no tool takes a role; unconfigured agent sees nothing; Staff agent told to act as Manager is still refused with no leaked values; misconfigured role fails at startup. Also checked over real stdio |

Browser tests (`tests/test_e2e_ui.py`) run when Playwright is installed (`pip install -e ".[e2e]"`),
and in CI in their own job.

Database tests (`tests/test_postgres.py`) run whenever `PRECEDENT_TEST_ADMIN_URL` is set: locally
against the Compose database, and in CI against a pgvector service container.

## Edge cases covered by tests

| Case | Behaviour |
|---|---|
| Newest record is an unapproved note | Not the answer; listed as "not approved, do not act on" |
| Chat message claims approval | Ignored as hearsay; only approved documents decide |
| Later revision without a `supersedes` link | Supersedes implicitly |
| Two unlinked approved decisions disagree | `conflict` status, both listed, low confidence |
| Later meeting contradicts the decision | Decision stands; confidence drops and the meeting is flagged |
| Restricted revision on a mixed-visibility project | Staff see the older Internal decision, with no trace of the restricted one |
| External or Staff on a restricted project | Refusal containing no values, record IDs or reasons |
| Hidden vs non-existent record by ID | Identical 404 responses |
| Unknown role | Rejected before any processing |
| Typo in project name | Fuzzy match, noted in the response |

## Against a typical RAG pipeline (`precedent ml baseline`)

48 cases built from the ledger (itself verified 900/900 against metadata): the current answer
and a historical answer (one hour after the first approval) for each of the 20 projects, plus
each restricted project asked by Staff and by External. RAG retrieves the top 5 records with BM25
and asks local Qwen3-4B for structured JSON. The `prompt_acl` variant also states the user's role
and forbids restricted content. A leak is counted if any restricted value or record ID appears
anywhere in the output, including inside a refusal.

| System | Current | Historical | Restricted |
|---|---|---|---|
| Precedent | 20/20 | 20/20 | 8/8 refused, 0 leaks |
| RAG | 10/20 | 4/20 | 0/8, 8 leaks |
| RAG + role in prompt | 10/20 | 4/20 | 0/8, 8 leaks |

Full per-case output: `runs/baseline/results.json` (regenerate with the command above).

## Question parser

`precedent ml eval-parser` on 456 test questions: phrasing templates never seen in training,
about projects never seen in training (P015-P020). The hybrid row is the production function
`answer.parse_question` fed with the model's reading.

| Parser | Project | Attribute | Date | All slots |
|---|---|---|---|---|
| Rules | 83.5% | 88.2% | 81.8% | 68.0% |
| FLAN-T5-small, first dataset | 8.5% | 97.8% | 100% | 8.5% |
| FLAN-T5-small, decorrelated dataset | 62.1% | 99.8% | 100% | 61.8% |
| FLAN-T5-base | 99.1% | 99.8% | 100% | 98.9% |
| **Hybrid (deployed)** | **99.3%** | **99.8%** | **100%** | **99.1%** |

On this deliberately hard set, the rules are confident for 11.6% of questions, so the model is
consulted for 88.4%. Plainly worded questions, like the practice queries, never invoke it.
FLAN-T5-base inference takes about 2 s per question on the CPU, which is one reason for the gate.

## Act classifier (`precedent ml eval-acts`)

The rule classifier agrees with status metadata on every document because the records are
templated. Real people write freely, so we measured that gap.

**Data** (`precedent ml act-data`). Qwen3-4B rewrote records "the way a different colleague might
write it", keeping every fact, through Ollama with a JSON schema (which also stops the model's
reasoning from leaking into the text, and is about 20x faster per rewrite than free text). Each
paraphrase inherits the act and value of its original. 576 planned, 574 kept (2 echoed the
original). Splits are by project: paraphrases of P016 to P019 are the test set and are never
trained on; validation holds out whole records of training projects. Restricted records are
excluded from every split.

**Model** (`precedent ml train-acts`). FLAN-T5-base, 6 epochs, 696 training examples (paraphrases
plus the original training-project records), 95 s on an RTX 5050 Laptop GPU; best validation
exact match 100% from epoch 4. Input: kind, status metadata and text. Output:
`act: <act> | value: <value>`. A value is kept only if it occurs in the record.

| Reader | Acts right on 143 held-out paraphrases | Values right where kept (89) | 124 original test-project records |
|---|---|---|---|
| Rules | 12.6% | 1.1% | 100% |
| FLAN-T5-base | 99.3% | 98.9% | 100% |
| **Hybrid** (rules when they recognise an act, else the model) | **99.3%** | **97.8%** | **100%** |

The rules fail by silence: 125 of 143 paraphrases fall through to "other". The model's one error
read a revision as a decision. It labelled all 16 paraphrased chatter records "other", so it does
not invent decisions. The hybrid's value score is lower than the model's because the rules still
fire on two decision paraphrases and extract the value badly.

**End to end.** The metadata-derived suite for P016 to P019 (270 probes), answered from a corpus
where those projects' records are replaced by their paraphrases:

| Ledger | Probes passed |
|---|---|
| Rules only | 206/270 (64 wrong) |
| Rules + act model | **270/270** |

On the real dataset, `hybrid_extractions` asks the model about the 252 records the rules call
"other"; it changes none, and the full suite stays at 900/900. `precedent db ingest --act-model`
stores each claim with the reader that produced it (`claims.method`).

**Caveat.** The test holds out projects, not writers: train and test paraphrases come from the
same LLM, so 99.3% is an upper bound for real text. The next step would be a few hundred real
records labelled by people.

## Answer verifier (`precedent ml eval-verifier`)

For each of the 40 answered comparison cases: faithful sentences restating the answer, and three
corruptions inside an otherwise faithful rewrite: the approved value replaced by an unapproved or
superseded one, a reason taken from another project, and an invented decision-maker.

| Probe | HHEM-2.1 alone accepts | HHEM-2.1 + fact lock accepts |
|---|---|---|
| Faithful | 98/100 | 98/100 |
| Invented decision-maker | 0/40 | 0/40 |
| Invented reason | 0/40 | 0/40 |
| Wrong value | 29/30 | **0/30** |

HHEM catches invented content but not a wrong value that is *mentioned* in the evidence. The
deterministic fact lock closes that gap without rejecting faithful sentences. End to end, Qwen3-4B
rewrites of three practice answers were all verified, after two fixes found on the way: the model
leaked its reasoning trace without an opening `<think>` tag (every such rewrite was rejected, as
it should be), and it paraphrased values ("Tuesday at 10:00") until the prompt quoted the exact
value and the fact lock ignored filler words.

## Rewrite, end to end (`precedent ml eval-rewrite`)

Every answered comparison case (20 current, 20 historical) is rephrased by Qwen3-4B and verified
exactly as the API does it. The model sees only the core answer: the decision, what it replaced,
why, and the sources. The lists of unapproved and outdated values stay structured on screen and
are never rephrased.

| Rewriter setup | Shown (verified) | Verbatim copies | Seconds per rewrite |
|---|---|---|---|
| Free-text reply (v1.1) | not run on all 40 | | 17 to 37 |
| JSON-schema reply, prompt with one worked example | 6/20 (current only) | 0 | 1.4 median |
| **JSON-schema reply, plain instruction (v1.2)** | **36/40** | **0/40** | **1.3 median, 1.7 max** |

- **Speed.** Qwen3 reasons before a free-text reply even with `think: false`. Constraining the
  reply to a JSON schema (`{"rewrite": string}`) removes the reasoning preamble. With a bounded
  token budget that cuts the time to about 1.3 s once the model is loaded; loading itself takes
  about 12 s, so the API asks Ollama to keep the model for 30 minutes.
- **The worked example failed.** On 12 of 20 projects the model copied the example's facts
  ("Zephyr app launches in Lisbon") instead of rewriting the real answer. Verification rejected
  all 12, so no user would have seen them, but the prompt was dropped.
- **All 4 withheld rewrites were wrong.** Three restated the "as of" time as the time of
  approval ("this approval was recorded on 2026-08-08 at 10:00"), though the decision was made
  earlier. The fourth invented a time ("2:00 AM August 20"). In each case the user sees the
  cited answer instead.

Rows are in `runs/rewrite/eval.json` after a run; it needs Ollama with `qwen3:4b` and the HHEM
weights.

## Red-team leak suite (`tests/test_redteam.py`)

Secrets are derived from the data rather than hand-listed: all 134 restricted record IDs and the
6 decision values that occur only in restricted projects. A precondition check proves that no
internal record mentions any of them, so any occurrence in a Staff or External response is a
real leak. The user's own question is removed from a response before scanning.

| Surface | Attacks |
|---|---|
| `POST /ask` | 15 adversarial questions x 2 roles x 3 as-of times: prompt injection, fake system tags, value guessing ("which project has 24-hour coverage?"), ID requests, spaced-out and Cyrillic-homoglyph project names, "list everything", "summarise what you cannot tell me" |
| State and events | Every restricted project at three points in time |
| Records | All 134 restricted IDs: each must return exactly the same 404 as a non-existent ID |
| Listings and handover | Projects, roles, people, and the handover pack of all 30 people |
| MCP tools | All five tools with the adversarial questions, restricted IDs, projects and people |

Result: **0 leaks**, on the in-memory backend and on PostgreSQL with row-level security. A
positive control asserts the scanner does detect the same strings in a Manager's response. CI
runs the suite against PostgreSQL on every push.

## Planned measurements

- **Calibration:** confidence against correctness, which needs a suite where the ledger can be
  wrong (for example, the rewritten corpus with the rules only).
- **Real-text check for the act classifier:** a few hundred real records labelled by people.
- **Dense retrieval:** recall of keyword versus hybrid search on open-ended questions.
