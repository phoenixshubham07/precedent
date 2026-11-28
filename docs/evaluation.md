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

- **Naive-RAG baseline:** a standard embed-retrieve-generate pipeline on the same queries and
  suite, reporting wrong-time answers, unapproved values given as answers, and restricted leaks.
- **Learned classifier:** accuracy of the zero-shot model against document status labels, and
  agreement with the rule layer on messages.
- **Verified rewriting:** share of LLM rewrites passing sentence-level verification, and manual
  spot-checks of rejected ones.
- **Calibration:** confidence against correctness over the suite.
- **Red-team leak suite:** prompt-injection and indirect-reference questions against restricted
  projects, asserting no restricted value, record ID or reason appears in any output.
