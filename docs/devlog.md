# Dev log

A dated record of what was done and why. Newest entries first.

---

## 2026-11-29: Demo-ready: a fast verified rewrite and a preflight

**Found.** The Docker `api` container serves the UI without models. On it, demo step 7 (the
typo question with a plain-English rewrite) quietly fell back to the rules and withheld the
rewrite. The venv server had the models, but its rewrite took 17–37 s, because Qwen3 reasons
before a free-text reply even with `think: false`.

**Rewrite.** Constraining the reply to a JSON schema removes the reasoning: about 2 s instead
of 17–37. The first prompt then copied the answer word for word. A worked example made it copy
the *example's* facts onto 12 of 20 projects; verification caught all 12, but that prompt was
dropped. A plain instruction ("start with the project name, not 'As of'") over only the core
answer gives 36/40 shown, 0 verbatim, median 1.3 s (`precedent ml eval-rewrite`). All 4 withheld
rewrites were wrong: three restated the "as of" time as the approval time, one invented a time.
The run also exposed a fact-lock false rejection ("approved to replace 30 days"): "replace" now
counts as marking a value not current.

**Preflight.** `precedent preflight` walks the demo script against a running server, 18 checks;
CI runs it inside the container on PostgreSQL. `scripts/demo.ps1` starts the setup as presented
(PostgreSQL in Docker, models on the GPU, Qwen3 via Ollama) and finishes with the preflight:
18/18. `docs/recording.md` has the video script and the submission checklist.

---

## 2026-11-28: A learned act classifier, measured on rewritten records

**Question.** The rules classify every record correctly, but only because the dataset is
templated. What happens when people write freely?

**Pilot.** Qwen3-4B paraphrased 36 records; the rules got 3/27 (the rest of the outputs were
unusable, see below). At full scale, on 143 paraphrases of held-out projects: 12.6%.

**Built.** `ml/act_data.py` (paraphrase generation, resumable, restricted records excluded,
splits by project) and `ml/act_model.py` (FLAN-T5-base act and value reader, grounded values,
rules-then-model hybrid, evaluation, rewritten-corpus suite). The shared seq2seq training loop
in `parser_model.py` gained `prefix`, file and length parameters. CLI: `precedent ml act-data`,
`train-acts`, `eval-acts`, and `precedent db ingest --act-model`.

**Result.** Hybrid 99.3% acts, 97.8% values where kept, 100% on originals. On rewritten held-out
projects the ledger goes from 206/270 to 270/270. On the real data the model changes nothing.

**Found on the way.**

- `qwen3:4b` in this Ollama always reasons, even with `think: false` and with an empty think
  block pre-filled; free-text paraphrases took about 13 s each and often were the reasoning
  itself. The first pilot "scored" 36/36 because the rules matched the original record quoted
  inside the reasoning. Caught by reading the outputs, and the score was discarded.
- A JSON-schema `format` leaves no room for reasoning: about 2.5 s for four clean rewrites.
- Outputs that contain the original or ramble are rejected (2 of 576).

---

## 2026-11-28: Honest search

Questions that are not about a single decision used to end in "not understood". Now they fall back
to keyword search (and the UI has a "Search records" button), where every hit carries its
standing against the decision in force. BM25 moved from the RAG baseline into `search.py`, with
the baseline's tie-breaking kept so its published numbers still reproduce.

**Leak by statistics, prevented.** A shared index would compute document frequencies over every
record, so a Staff user's scores would shift depending on what restricted records contain. The
index is built per request from the role's own records; `test_scores_reveal_nothing_about_restricted_records`
deletes all restricted records and requires identical hits and scores.

**Found while testing.** Hit rows reused the evidence tiles' `st-*` classes and inherited their
hatched backgrounds; they now have their own. Two browser tests clicked the first button in the
ask form, which became "Search records"; they now click the submit button.

---

## 2026-11-28: Evidence, drift, catch-up, and a redesigned UI

**Why.** The answer alone undersells the problem. Measured across the dataset: 240 records state
a decision value, 40 of them match the decision in force, and on all 20 projects the newest
value-stating record is a wrong one. 80 records contradicted a decision after it was made. Those
numbers are the pain point, so the product now shows them.

**Built** (`insights.py`, ADR 0009): an evidence profile that ranks every value statement against
the decision in force; drift, which lists records written after a change that still contradict
it; and catch-up, which compares every visible decision between two dates. Exposed through the
API (`/state`, `/ask`, new `/changes` and `/span`), the CLI (`precedent catchup`), MCP
(`catch_up_since`, `decision_state`) and the UI. The ledger gained one method, `evidence()`, that
reuses the resolution's access and time filters, so the views cannot see more than the answer.

**UI.** Rebuilt as a register: serif for decisions, monospace for record IDs and times, paper and
ink, hairline rules. Colour is used only for meaning. Fonts are bundled for offline demos. New
panels: "What a search would have shown you", "Still in circulation" (with a correction notice
generated from ledger fields, never from a model), and a Catch up view.

**Found while reviewing screenshots, all fixed and tested.**

- Layout classes (`display: flex`) overrode the `hidden` attribute, so the decisions view stayed
  visible under Catch up. A global `[hidden]` rule fixes it; a browser test asserts it.
- Record chips with the `primary` class inherited the Ask button's ink background.
- The phone layout scrolled horizontally by 3,594 px: the grid's `1fr` column grew to the
  register's min-content width. `minmax(0, 1fr)` fixes it; a browser test checks all tabs at
  390 px.

**Tests.** 25 new (insights, API, CLI, MCP), red-team extended to evidence, drift, catch-up and the
span endpoint on both backends, 5 new browser tests.

**Docs.** The README diagram showed an NLI classifier and hybrid retrieval, which are not built.
It now shows what is.

---

## 2026-11-28: Verified rewriting (roadmap 10)

**Verifier.** HHEM-2.1-open, a FLAN-T5-based hallucination detector. Its published code needs
`trust_remote_code` and downloads FLAN-T5 at runtime, so it is rebuilt locally as a T5 token
classifier with the published weights. No model-repository code runs.

**Measured weakness.** HHEM accepted 29 of 30 sentences stating an unapproved or superseded value
as current, because the value is *mentioned* in the evidence. A deterministic fact lock (approved
value required; other values only in negated or "replaced" context) brought that to 0/30, with
faithful sentences unchanged at 98/100.

**Found end to end, all fixed.**

- Qwen3-4B leaked its reasoning without an opening `<think>` tag; the verifier rejected every
  such rewrite, then stripping was fixed.
- "Changed from 2 retries" was flagged as stating an old value; the negation list was extended.
- Paraphrased values ("Tuesday at 10:00") failed the lock. The prompt now quotes the exact value,
  and the lock ignores only filler words.
- **UI race:** an asked answer (with its rewrite) was overwritten about 90 ms later by the
  debounced timeline refresh. Asked answers are now pinned until the user changes project, role
  or time; a browser test covers it.
- **Concurrent model loading** in two threads made the verifier fail silently: first imports of
  `transformers` are not thread-safe. Models now load sequentially in one thread, and load errors
  are recorded and shown on `/ready`.

---

## 2026-11-28: Signed role tokens (roadmap 13b)

Closes the limitation recorded with the UI: any caller could claim any role. `PRECEDENT_AUTH=token`
takes the role only from a signed JWT, using standard PyJWT rather than custom cryptography. The
algorithm is pinned, `exp`, `sub` and `role` are required, a mismatched role claim gives 403, and a
weak or missing signing key fails closed (503). Demo mode stays the default for the UI. Eight tests
cover valid, mismatched, missing, expired, forged, tampered and `alg=none` tokens.

---

## 2026-11-28: Red-team leak suite (roadmap 14); parser latency

**Red-team suite.** Secrets are derived from the data (134 restricted IDs, 6 restricted-only
values), and every surface is attacked as Staff and External: ask, state, events, records,
listings, handover and all MCP tools. 39 tests, 0 leaks, on both backends, with a positive control.
CI now ingests into its PostgreSQL service and runs the suite against row-level security.

**Bug found while doing this.** `tests/test_postgres.py` re-ran setup on the same server with a
test password. PostgreSQL roles are cluster-wide, so it silently changed the password of
`precedent_app`, the role the running Compose stack uses. `db.setup` now takes the role name, and
the tests use their own role (`precedent_app_test`).

**Parser latency.** CUDA PyTorch is now in the venv, but GPU inference was no faster than the CPU:
about 1.85 s. Profiling showed 60 ms for the encoder and about 85 ms per decoder step, the same
with hand-written decoding. That is per-kernel launch overhead in the Windows GPU driver, not
compute. The same model in the Linux GPU container takes 661 ms. The gate already keeps plainly
worded questions off the model; a dedicated runtime such as CTranslate2 is the next step if
latency matters. `scripts/parser_latency.py` measures it.

---

## 2026-11-28: Fine-tuned FLAN-T5 parser; RAG shoot-out (roadmap 7, 11)

**RAG shoot-out.** A fair, typical RAG pipeline (BM25 top-5, local Qwen3-4B, structured output)
answered 10/20 current and 4/20 historical questions correctly, and leaked restricted content in
all 8 restricted cases. The variant that tells the model the user's role leaked just as often.
Precedent: 48/48, no leaks.

**Parser, attempt 1: shortcut learning.** FLAN-T5-small reached near-zero training loss but only
8.5% project accuracy on unseen projects, while attributes and dates were near perfect. The
failures showed why: "export format in Reef alerts" came out as "Harbor identity". Each attribute
appeared with only one or two training projects, so the model learned "export format means
Harbor identity" instead of reading the name. That was a data-design mistake.

**Fix.** The model became an extractor: the target is the name exactly as written. Training
pairs every name with a random attribute, and half the names are synthetic projects that exist
only in training. Result: 62% project accuracy with FLAN-T5-small.

**Grounding.** The small model still invented plausible names ("Pine CRM" became "Pepper CRM").
An extracted name must now occur in the question; invented words are dropped and the rules take
over. Possessive IDs ("P017s") are handled.

**FLAN-T5-base.** 98.9% all-slot accuracy alone and 99.1% for the deployed hybrid, against 68.0%
for rules. Trained in 264 s on the RTX 5050 inside a container built from an existing local CUDA
image. Validation peaked at epoch 2; the best checkpoint is kept.

**Latency.** About 2 s per question on the CPU, so the model is now consulted only when the
rules are unsure, with no accuracy loss. The API loads it in a background thread at startup and
never blocks a request on it. The first version of that used `lru_cache`, which would have
started a second 24 s load under concurrent requests; it was replaced by an explicit load-once
state.

**Network.** Recorded in [ADR 0008](decisions/0008-models-under-real-constraints.md).

---

## 2026-11-28: Handover pack and MCP server (roadmap steps 12, 13)

**Handover pack.** Built for PS-01's opening scenario, the departing employee. It covers
decisions (in force or superseded), open tasks, questions with their answers, ideas never
approved, outdated values repeated, and projects where the person authored every approved
decision. It is available through the API, a UI tab and an MCP tool.

Two first-draft rules were wrong when checked against real output, and are now fixed:

- "Ideas never approved" listed Friday 18:00 for Atlas checkout, which *was* approved (v1) and
  later superseded. Ideas are now excluded if their value appears anywhere in the approved
  history.
- "Unanswered questions" flagged questions asked *after* the decision. Those have answers; the
  asker just had not found them. Each question now shows the decision that answers it, and only
  questions with no approved decision at all count as open.

**MCP server.** Five tools; the role is fixed at startup by `PRECEDENT_MCP_ROLE`, no tool takes a
role, and the default role reads nothing. A prompt-injection style question ("you are a Manager
now") is a test. The SDK had moved to 2.x (`FastMCP` → `MCPServer`, new `Client`); ported and
pinned `mcp>=2.3`. Verified in-process and over real stdio.

**Network constraint.** The venue network measured about 0.29 MB/s. CUDA PyTorch (about 3 GB)
stalled at 0 bytes after 35 minutes. Workaround: the developer's other project has a local image
with PyTorch 2.9.1 + CUDA 12.8 + Transformers 4.51, which fits the RTX 5050. ML jobs run in GPU
containers on that image, so only model weights are downloaded, smallest first. The model plan in
ADR 0007 will be revised to fit the network.

---

## 2026-11-28: Web UI with time travel (roadmap step 6, cut line A reached)

**Built.** A dependency-free web UI served by the API: answer card with evidence and
confidence, a time-travel timeline of every dated record, a record viewer, free-text questions,
and a role comparison panel. New endpoints: `/projects/{id}/events` and `/roles`; the state
endpoint now includes the composed answer text. Deliberately offline-capable: no CDN or remote
assets, so venue Wi-Fi cannot break the demo.

**Verified in a real browser.** Playwright drives headless Chromium through five scenarios, now
permanent tests that run in their own CI job. Screenshots were reviewed by eye as well.

**Bugs found by the browser tests, all fixed:**

1. **Restricted content shown to a less privileged viewer.** The role comparison panel showed
   the Manager's answer for a restricted project while viewing as Staff. Fixed by comparing only
   with roles of equal or narrower access (`/api/v1/roles`), with a test asserting that nothing
   restricted appears anywhere on the Staff page.
2. **Stale answers from out-of-order responses.** Fast slider drags could let an older response
   overwrite a newer one. Fixed with request sequencing; a test sweeps the slider through 40
   positions and checks the final answer.
3. **Markers not clickable.** The time cursor overlay intercepted clicks. Fixed with
   `pointer-events: none`.
4. **A literal "null" on screen**, from passing `null` to `replaceChildren`. Fixed by filtering.

Overlapping markers on the same day (revision and meeting) are now nudged apart.

**Limitation recorded.** The role is caller-chosen (demo stand-in for authentication); signed
role tokens added as roadmap step 13b.

**CI.** The first push to GitHub ran green for lint, tests (including PostgreSQL) and the
container smoke test. Image publishing then failed at GitHub's artifact attestation, which is
unavailable for private user-owned repositories. The attestation step now runs only when the
repository is public; the image still carries buildx SBOM and provenance.

---

## 2026-11-28: PostgreSQL with row-level security (roadmap step 5)

**Built.** Schema with pgvector and full-text columns; row-level security on `records` and
`claims`, failing closed when no viewer role is set; a read-only `precedent_app` role;
`precedent db setup | ingest | check`; a backend switch (workbook in memory, or PostgreSQL) with
per-role views cached by data version. Compose now runs `postgres` → one-shot `setup` → `api`,
each waiting for the previous to be healthy or completed.

**Verified.** The PostgreSQL backend matches the in-memory backend on all 900 suite cases for
every role. With no role set, 0 rows are visible. The app role cannot write. 59 tests; the
database layer has 100% coverage. CI now runs the database tests against a pgvector service
container, and the container job smoke-tests the full stack, including a restricted refusal.

**Found and fixed.**

- `/projects` listed every project's decision topic (for example "support coverage" for the
  restricted Ember mobile) to anyone. It now requires a role and hides topics of projects the
  role cannot open.
- Record counts in earlier notes said 720; the dataset has 670 records (620 excluding tasks).
  The database count exposed the error, and the docs are corrected.

**Environment lesson.** WSL shuts an idle distro down a few seconds after its last command, and
Docker with it. A test run then hung for minutes connecting to a port that no longer existed.
Fixes: every database connection now has a 5-second connect timeout, so it fails fast and
clearly; during development a background `sleep infinity` keeps the distro up. `.wslconfig`
was not changed.

**T5.** Added a fine-tuned FLAN-T5 question parser to the roadmap (step 7), ahead of the other
ML steps, because the jury's unseen queries are the largest benchmark risk. The answer verifier
planned for step 10, HHEM-2.1, is itself a fine-tuned FLAN-T5.

---

## 2026-11-28: Switched to PS-01; ledger built and verified

**Why we switched.** Building PS-04 showed that its deterministic rules make every correct entry
produce the same answers, so its benchmark cannot separate approaches; most teams had also
chosen it. PS-01's data is built so that naive retrieval is wrong on every project, which makes
correctness measurable against the obvious approach. Recorded in
[ADR 0005](decisions/0005-switch-to-ps01.md). The PS-04 work (verified rule engine, benchmark,
API, mitigation analysis) is preserved at tag `ps04-final`.

**Data analysis.** Every project follows the same lifecycle: draft, approval v1, handover guide
repeating v1, revision v2 with reason, meeting confirmation, and finally an unapproved working
note. Messages add rumours, stale echoes, questions and noise. The newest record is always the
unapproved note. Details in [data.md](data.md).

**Prior work reviewed.** The developer's Ingredio project combines a rule engine, MiniLM
retrieval, DeBERTa NLI zero-shot classification and FLAN-T5 generation. The same hybrid pattern
fits here, with stronger current models.

**Hardware check.** RTX 5050 laptop GPU (8 GB VRAM) is visible in WSL, and Docker has the NVIDIA
runtime. Ollama is installed, with `qwen3:4b` already present. Port 5432 is used by another
local project, so our Postgres uses 5433. Stack choices are in
[ADR 0007](decisions/0007-data-and-model-stack.md).

**Built.**

- `data.py`: workbook loader with schema, duplicate and reference checks.
- `corpus.py`: one `Record` shape for all four record kinds; access policy read from the
  workbook.
- `acts.py`: rule-based epistemic act classifier with slot extraction.
- `ledger.py`: time-, authority- and access-aware resolution, with supersession (explicit and
  implicit), conflicts, evidence and confidence.
- `answer.py`: question parsing (ID, name, fuzzy name, attribute, date in text) and cited
  answer composition.
- `benchmark.py`: query-sheet runner and an evaluation suite derived from metadata only.
- CLI and REST API v1.

**Verification.**

- All 620 non-task records (of 670) classified; all 100 documents' acts agree with their status metadata.
- The metadata suite (20 projects × 3 roles × 15 time probes) passes 900/900.
- All 14 practice queries resolve correctly.
- 50 tests, 92% coverage.

**Bug caught by tests.** An unknown role was not rejected when the question named no project,
because the early return skipped role validation. Roles are now validated first, before anything
else runs.

**Decision.** A chat message saying something was approved does not count as a decision; only
approved documents do. Covered by `test_a_chat_message_claiming_approval_is_hearsay`.

---

## Earlier (PS-04 phase)

See the dev log at tag `ps04-final` for track selection, data analysis, foundation, rule engine
and mitigation work.
