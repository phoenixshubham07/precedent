# Roadmap

Scope and exclusions are set in [ADR 0004](decisions/0004-product-scope.md). Work is in three
tiers. **If time runs short, cut from the bottom of Tier 3 upwards.** Everything finished still
works, because each feature sits beside the rule engine instead of inside it.

Hour estimates assume one person per lane and are only for planning.

## Tier 0: Foundation (done)

- [x] Track chosen, data analysed ([ADR 0001](decisions/0001-choose-ps04.md), [data.md](data.md))
- [x] Package layout, dataset validation, API skeleton, CLI
- [x] Hardened Dockerfile, Compose
- [x] CI (lint, tests, container smoke test) and CD (multi-arch GHCR image, SBOM, provenance, releases)
- [x] Documentation set and ADRs

## Tier 1: Core product

| # | Item | Est. | Done when |
|---|---|---|---|
| 1.1 ✅ | Typed graph model; rule engine R1–R5 with justifying paths; rule assumptions as switchable constants | 3 h | Golden tests pass, including cycles and the Schema cases |
| 1.2 ✅ | `aftershock benchmark`: batch run, CSV/JSON output, F1 scoring against a key | 1.5 h | Runs all 36 practice changes in under 1 s |
| 1.3 | Versioned REST API `/api/v1`: analyse a change, list components and changes, get paths | 1.5 h | OpenAPI docs complete; invalid input returns 4xx with a message |
| 1.4 | What-if mitigations: re-run with an edge softened (timeout, fallback, circuit breaker) or removed; rank by reduction in exposure weighted by criticality tier | 2 h | Top three mitigations shown for any change |
| 1.5 | Rollout ordering for incompatible changes: expand/contract plan with consumers migrated in dependency order | 1 h | Ordered plan shown for any incompatible change |
| 1.6 | Web UI: Cytoscape.js risk map, change picker, path highlight, component panel, mitigation list; colour-blind-safe colours with text labels | 5 h | The full demo flow works in the browser |

## Tier 2: Differentiators

| # | Item | Est. | Done when |
|---|---|---|---|
| 2.1 | Probabilistic layer: Beta priors per evidence class; Monte Carlo independent cascade; P(affected) with credible interval; expected impact = P × criticality | 3 h | Seeded runs reproducible; intervals shown in the UI |
| 2.2 | Test planning: value of information per uncertain edge; greedy choice of a k-test budget | 2 h | Beats random edge choice on uncertainty reduction (reported) |
| 2.3 | Pattern-based link prediction: features = same domain, type-pair frequency across domains, common neighbours, Adamic–Adar; logistic regression | 3 h | Masked-edge cross-validation ROC-AUC and precision@k reported against type-pair-frequency and random baselines; suspected edges shown separately, never in benchmark output |
| 2.4 | Docker twin: one stub image; Compose generator for the affected subgraph; fault injection (stop, contract break, latency); OpenTelemetry to Jaeger; predicted vs observed; Beta update from observations | 6 h | One change replayed live; confusion matrix shown |
| 2.5 | MCP server exposing `analyze_change`, `explain_component`, `suggest_tests`, listed for Docker MCP Toolkit | 1.5 h | An AI agent calls it and gets a blast radius before editing a service |
| 2.6 | PR check: GitHub Action diffs OpenAPI specs with oasdiff, maps breaking changes to a change type, posts the blast radius as a PR comment | 2 h | Demo PR shows the comment |
| 2.7 | Explainer via Docker Model Runner with template fallback | 1.5 h | Works with the model stopped |

## Tier 3: Cloud-native and operational polish

| # | Item | Est. | Done when |
|---|---|---|---|
| 3.1 | Evidence fusion: ingest Compose files (`depends_on`, service hostnames in env), Kubernetes manifests (Service DNS names in env), traces; merge into evidence classes | 3 h | A sample stack's graph builds with evidence labels |
| 3.2 | Reachability pruning: NetworkPolicies (or security-group style allow-lists) mark impossible edges; suspected edges that contradict them are dropped | 1.5 h | Shown on the sample stack |
| 3.3 | Helm chart; CI job installs it on a kind cluster and smoke-tests it | 1.5 h | CI green |
| 3.4 | Operability: `/metrics` (Prometheus), structured JSON logs with request IDs, OpenTelemetry on Aftershock itself | 1 h | Metrics scraped in the Compose stack |
| 3.5 | Audit trail: SQLite store of analyses and twin runs; Markdown change-risk report export | 1.5 h | Report attachable to a change ticket |
| 3.6 | Supply chain: image vulnerability scan gate in CI (Docker Scout or Trivy) | 0.5 h | CI fails on critical CVEs |
| 3.7 | Docs site (MkDocs Material) published to GitHub Pages by CD; changelog from Conventional Commits | 1 h | Site live |
| 3.8 | Scale test: synthetic 10,000-component graph, latency recorded | 0.5 h | Number in evaluation.md |

## Positioning in a crowded track (2026-11-28)

Most teams chose PS-04. The rules are deterministic, so every competent team will produce the same
benchmark answers and a similar graph view. Correct traversal is the minimum, not the
differentiator. We compete on what follows it:

| Typical PS-04 entry | Aftershock |
|---|---|
| Lists what breaks | Ranks what to do: mitigations by exposure reduction, a rollout plan, owners to involve |
| A risk label | A label plus a calibrated probability, and the test that would reduce uncertainty most |
| Trusts the dependency list | Flags likely-missing dependencies, with a cross-validated model |
| Claims accuracy against rules | Replays the change on real containers and reports predicted vs observed |
| A dashboard, often with an LLM chatbot | Lives in engineers' tools: CLI, PR check, MCP guardrail for AI coding agents. No chatbot |

## Build order (solo developer, decided 2026-11-28)

One developer, with AI assistance, so the work runs as a single sequence. Each step is
demo-able when it lands. The cut lines show what remains if time runs out there.

| Step | Items | Why here |
|---|---|---|
| 1 | 1.1 rule engine, 1.2 benchmark | Secures benchmark and correctness marks |
| 2 | 1.3 API, 1.4 what-if, 1.5 rollout order | Core functionality for Checkpoint 2 |
| 3 | 1.6 web UI (static page + Cytoscape.js served by the API, no frontend build) | End-to-end demo |
| **Cut line A** | | **Complete Tier 1 product** |
| 4 | 2.1 probabilities, 2.2 test planning | ML depth on uncertainty |
| 5 | 2.5 MCP server | Highest innovation per hour for the Docker panel |
| 6 | 2.4 Docker twin, reduced: stop and contract-break faults, health polling; Jaeger if time allows | Headline verification demo |
| 7 | 2.3 link prediction | ML depth on incomplete evidence |
| **Cut line B** | | **Full innovation story** |
| 8 | 3.6 CVE gate, 3.4 metrics | Under an hour together |
| 9 | 2.7 explainer, 2.6 PR check | Stretch |
| — | 3.1–3.3, 3.5, 3.7, 3.8 | Stretch; listed as the production path if not built |

**Hardware constraint:** WSL is capped at 6 GB RAM to leave room for Windows. The twin must stay
at about 10 small containers, and any local model must be small (sub-1B parameters).

## Submission checklist

- [ ] README, architecture and evaluation updated with measured numbers
- [ ] Contributions and third-party disclosure complete
- [ ] Tagged release `v1.0.0` (publishes the image and a GitHub Release)
- [ ] Demo rehearsed twice end to end, including the unseen-input step

## Mapping to judging

| Stage | Marks | What covers it |
|---|---|---|
| Checkpoint 1 | 10 | Documentation, system diagram, rule interpretation, open questions, ADRs |
| Checkpoint 2 | 20 | Tier 1 items 1.1–1.3 working with tests and CI green; UI started |
| Functional completeness | 15 | Tier 1 end to end |
| Engineering quality | 15 | Tests, CI/CD, versioned API, hardened container, ADRs, Helm chart |
| Innovation | 10 | Tier 2: calibrated uncertainty, test planning, link prediction, twin verification, MCP guardrail for AI agents, PR check |
| Live benchmark | 10 | 1.1 and 1.2 |
| Industry applicability | 5 | PR check, evidence fusion from real artefacts, change-risk report |
| Reliability and security | 5 | Input validation, fallbacks, non-root read-only container, CVE gate, local-only data |
| User experience | 5 | 1.6 |
| Technical defence | 5 | rules.md, evaluation.md, ADR 0004's "not built" table, dev log |

## Demo plan (8 minutes)

| Time | Segment |
|---|---|
| 1 min | Problem: a small change breaking services nobody knew depended on it |
| 1 min | Architecture diagram: layers, evidence sources, surfaces |
| 3 min | Live: CH013 on the risk map → probabilities and test plan → best mitigation shrinks the blast radius → twin replay, predicted vs observed → an AI agent asking via MCP before it edits code |
| 1 min | Unseen test: the jury's inputs through `aftershock benchmark` |
| 2 min | Questions |
