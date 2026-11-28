# Roadmap

Ordered so that the benchmark score is secured first and each later milestone adds value on its
own. If time runs out, everything already finished still works.

## Milestones

### M0: Foundation (done)

- [x] Track chosen and data analysed ([ADR 0001](decisions/0001-choose-ps04.md), [data.md](data.md))
- [x] Repository, package layout, dataset validation
- [x] API skeleton, CLI, Dockerfile, Compose
- [x] CI (lint, tests, container smoke test) and CD (GHCR image, releases)
- [x] Documentation set

### M1: Rule engine and benchmark (Checkpoint 2 core)

- [ ] Graph model with typed edges
- [ ] Rule engine (R1–R5), cycle-safe, with justifying paths
- [ ] Assumptions from rules.md as named, switchable constants
- [ ] `aftershock benchmark` command with F1 scoring
- [ ] Golden tests for the scenarios in [evaluation.md](evaluation.md)
- [ ] `POST /api/changes/analyze` endpoint

### M2: Web UI

- [ ] Interactive graph (Cytoscape.js): root, affected components coloured by risk, winning paths highlighted
- [ ] Change picker (practice changes and custom input)
- [ ] Per-component panel: risk, path, edge evidence, owner
- [ ] Served by the API container

### M3: Probabilistic layer and test ranking

- [ ] Beta priors per evidence class (documented and adjustable)
- [ ] Monte Carlo cascade: P(affected) with credible intervals
- [ ] Value-of-information ranking of uncertain edges
- [ ] UI: probability bars and an ordered test plan

### M4: Docker twin

- [ ] Stub service image (one image, configured by environment variables)
- [ ] Compose generator for the affected subgraph
- [ ] Fault injection: stop, contract break, latency
- [ ] OpenTelemetry to Jaeger; observed-impact extraction
- [ ] Predicted vs observed view; Beta update from observations

### M5: Explainer and real-stack ingest

- [ ] Docker Model Runner client with template fallback
- [ ] `docker-compose.yml` ingestion (`depends_on`, hostnames in environment variables)

### M6: Submission

- [ ] README, architecture and evaluation brought up to date with real numbers
- [ ] Contribution and third-party disclosure complete
- [ ] Tagged release `v1.0.0` (publishes the image and a GitHub Release)
- [ ] Demo rehearsed twice end to end

## Mapping to judging

| Stage | Marks | What covers it |
|---|---|---|
| Checkpoint 1 | 10 | This documentation set, the system diagram, the rule interpretation and the open questions |
| Checkpoint 2 | 20 | M1 working with tests and CI green; M2 started |
| Functional completeness | 15 | M1 + M2 end to end |
| Engineering quality | 15 | Tests, CI/CD, typed API, container hardening, ADRs |
| Innovation | 10 | M3 + M4: quantified uncertainty, test ranking, verification against running containers |
| Live benchmark | 10 | M1 rule engine and benchmark command |
| Industry applicability | 5 | M5 ingestion of a real Compose file |
| Reliability and security | 5 | Input validation, fallbacks, non-root read-only container, no data leaving the machine |
| User experience | 5 | M2 |
| Technical defence | 5 | rules.md, evaluation.md limitations, dev log |

## Demo plan (8 minutes)

| Time | Segment |
|---|---|
| 1 min | Problem: a small change breaking services nobody knew depended on it |
| 1 min | Architecture: the four layers and the system diagram |
| 3 min | Live: CH013 on the risk map; probabilities and test plan; twin run comparing predicted with observed |
| 1 min | Unseen test: run the jury's inputs through `aftershock benchmark` |
| 2 min | Questions |
