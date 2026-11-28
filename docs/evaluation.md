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
