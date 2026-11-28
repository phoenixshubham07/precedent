# Dev log

A dated record of what was done and why. Add an entry for every meaningful change: what changed,
the reasoning, and anything learned. Newest entries first.

---

## 2026-11-28: Rule engine and benchmark (roadmap 1.1, 1.2)

**Built.** `model.py` (risk levels, typed edges, R4 edge rule, change-type parsing, `RuleConfig`),
`graph.py` (indexed directed graph with deterministic edge order), `engine.py` (propagation),
`benchmark.py` (batch run, CSV/JSON export, key loading, F1 scoring), and CLI commands `analyze`
and `benchmark`.

**Design change from the prototype.** The prototype used a max-heap widest-path search. The
engine instead runs one breadth-first search per risk level, strongest first. With three levels
this gives the same answers, and it is easier to prove correct: "risk ≥ t exactly when reachable
using only edges ≥ t". It also returns the shortest justifying path. A lexicographic
(level, hops) Dijkstra was considered for that, and rejected: the combined order is not
isotonic, so it can return a non-shortest path on ties.

**Verification.** 54 tests; engine coverage 100%. A brute-force oracle that enumerates every
simple path agrees with the engine on all 36 practice changes under all four Q1 × Q2 rule
interpretations.

**Decision.** A looping path back through the changed component does not count, so a loop
cannot bypass the first-hop contract filter. Recorded in rules.md.

**Results.** 36 practice changes, 0 errors, 79 exposed pairs, 0.7 ms total.

---

## 2026-11-28: Solo build order; container verified locally

- The team is one developer for this event. The roadmap's four parallel lanes are replaced by a
  single ordered sequence with two cut lines ([roadmap.md](roadmap.md)).
- Docker Engine 29.9 and Compose v5 run inside WSL (Ubuntu 26.04). The image builds, reaches
  `healthy`, runs as the non-root `app` user, and serves `/health` and `/ready`. Image size is
  408 MB.
- WSL is capped at 6 GB RAM by design. The twin and any local model are sized to fit.

---

## 2026-11-28: Scope expanded to product grade

**Goal.** The product should look and behave as if a company shipped it, with credible
cloud-native and ML depth.

**Structural analysis.** A second pass over the dependency graph found strong recurring patterns:
83% of edges stay within a domain, 22 type pairs recur in three or more domains, and only six
component types ever act as providers. That makes missing-dependency prediction a well-posed,
measurable task. Added to [data.md](data.md).

**Scope decision.** Recorded in [ADR 0004](decisions/0004-product-scope.md), including a table of
what we deliberately do not build (GNNs, LLM fine-tuning, telemetry models, real cloud deployment,
operator, SSO) and why. Additions by tier:

- Tier 1: what-if mitigations ranked by criticality-weighted exposure; expand/contract rollout
  ordering; versioned API.
- Tier 2: cross-validated link prediction; greedy test-budget selection; MCP server for AI coding
  agents; PR check driven by OpenAPI diffs (oasdiff).
- Tier 3: evidence fusion from Compose, Kubernetes manifests and traces; NetworkPolicy
  reachability pruning; Helm chart on kind in CI; metrics and structured logs; audit trail with
  change-risk reports; CVE gate; docs site; scale test.

**Docs updated.** Roadmap rewritten as tiers with estimates, parallel lanes and a cut order.
Architecture diagram now shows evidence sources, change intake and the four surfaces.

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

**Environment note.** Docker was not found on the Windows side at first; it was later found
running inside WSL (see the "Solo build order" entry above).
