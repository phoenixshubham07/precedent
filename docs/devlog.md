# Dev log

A dated record of what was done and why. Add an entry for every meaningful change: what changed,
the reasoning, and anything learned. Newest entries first.

---

## 2026-11-28: Track selection, data analysis, project foundation

**Track choice.** Reviewed all four challenges in the INNOVEDAM 2026 challenge book and all seven
participant workbooks. Chose PS-04 "Before It Breaks". Reasoning is in
[ADR 0001](decisions/0001-choose-ps04.md).

**Data analysis.** Profiled the PS-04 workbook. Key results (details in [data.md](data.md)):

- Telemetry covers only existing dependency pairs and its status values are close to uniform,
  so it is not used as a learning signal.
- The graph contains cycles (2 back edges); traversal must be cycle-safe.
- About a third of edges (33 of 107) are Uncertain under rule R4.

**Rule engine prototype.** A throwaway script implemented R1–R5 as a widest-path search and ran
all 36 practice changes. It terminated on the cyclic graph. Average blast radius 2.2 components;
CH013 reaches 22. Found two ambiguities in the rules (Schema contract mapping; Uncertain vs
Degraded ordering), now recorded as open questions in [rules.md](rules.md).

**Other tracks, for the record.** PS-03 logs are similarly synthetic: a few injected variants
(rework, repeat approval, skipped QA, approved fast path, one long queue delay) on uniform timing
noise. PS-01 suits a retrieval pipeline, which many teams are likely to build.

**Foundation.** Created the repository: package layout, dataset loader with schema and
reference validation, API skeleton with liveness and readiness endpoints, CLI, multi-stage
non-root Dockerfile with healthcheck, Compose file, CI and CD workflows, Dependabot, PR and issue
templates, and this documentation set.

**Environment note.** Docker is not yet installed on the main development laptop. CI builds and
smoke-tests the container on GitHub's runners in the meantime. Docker Desktop is needed locally
before milestone M4 (Docker twin) and for Docker Model Runner.
