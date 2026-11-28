# Aftershock

**Know what breaks before you ship it.** Aftershock analyses a proposed change to one service
and reports which other components are exposed, how confident that prediction is, which test
would reduce the uncertainty most, and then verifies the prediction by replaying the change
against real containers.

Built by Team Netrunners for INNOVEDAM 2026, track **PS-04 "Before It Breaks"**
(engineering intelligence). All input data is synthetic.

> **Status:** project scaffold, data validation, API skeleton and CI/CD are in place.
> The analysis layers are being built in the order listed in [docs/roadmap.md](docs/roadmap.md).

## The problem

A local change to an API, schema, event or auth contract can break services the engineer did not
know depended on it. Dependency information is incomplete: some links are confirmed, some are
only inferred, and some are of unknown strength. Engineers need a risk map with reasons and an
honest statement of uncertainty, not a promise that nothing will fail.

## How it works

| Question | How Aftershock answers it |
|---|---|
| **What is exposed, how badly, and why?** | A rule engine implements the published propagation rules exactly as a cycle-safe widest-path search. Every risk label comes with the dependency path that justifies it. |
| **How sure are we?** | Each dependency carries a Bayesian belief set by its evidence. Monte Carlo cascades give the probability each component is affected, with an interval. |
| **What might we be missing?** | A small, cross-validated link-prediction model flags likely dependencies that are not on record, using architecture patterns that repeat across domains. |
| **What should we test first?** | Tests are ranked by value of information: how much each one would reduce uncertainty over the blast radius. |
| **How do we make it safer?** | What-if analysis ranks mitigations (timeouts, fallbacks, decoupling) by how much they shrink exposure, and produces a rollout order for incompatible changes. |
| **Does the prediction hold up?** | A Docker twin replays the change against real containers, traces what actually breaks, and feeds the result back into the beliefs. |

Aftershock reaches engineers where changes happen: a **web UI**, a **CLI**, a **pull-request
check** that reads OpenAPI diffs, and an **MCP server** so AI coding agents can check the blast
radius before they edit a service. A local LLM (Docker Model Runner) writes explanations from
computed facts; it never assigns risk.

```mermaid
flowchart LR
  subgraph SRC["Evidence sources"]
    WB["PS-04 workbook"]
    DC["Compose files"]
    K8S["Kubernetes manifests<br/>+ NetworkPolicies"]
    TRC["Traces"]
  end

  subgraph INTAKE["Change intake"]
    MAN["Component + change type"]
    DIFF["OpenAPI diff<br/>(oasdiff)"]
  end

  subgraph CORE["Analysis engine"]
    ING["Ingest, validate,<br/>fuse evidence"]
    G[("Typed dependency graph")]
    LP["Link prediction<br/>suspected missing edges"]
    RE["1. Rule engine<br/>labels + paths"]
    PR["2. Probabilistic layer<br/>P(affected) with CI"]
    VOI["3. Test plan<br/>value of information"]
    MIT["What-if mitigations<br/>+ rollout order"]
  end

  subgraph TWIN["4. Docker twin"]
    GEN["Compose generator"]
    STUB["Stub containers"]
    FI["Fault injector"]
    OT["OpenTelemetry + Jaeger"]
    OBS["Predicted vs observed"]
  end

  subgraph SURF["Surfaces"]
    UI["Web UI"]
    CLI["CLI + benchmark"]
    PRC["PR check<br/>GitHub Action"]
    MCP["MCP server<br/>for AI agents"]
  end

  API["REST API /api/v1"]
  EXP["Explainer<br/>Docker Model Runner"]
  DB[("Audit trail<br/>SQLite")]

  WB --> ING
  DC --> ING
  K8S --> ING
  TRC --> ING
  ING --> G
  G --> LP
  MAN --> RE
  DIFF --> RE
  G --> RE
  RE --> PR
  LP -. "suspected edges<br/>(never in labels)" .-> PR
  PR --> VOI
  RE --> MIT
  RE --> GEN --> STUB
  FI --> STUB
  STUB --> OT --> OBS
  OBS -- "updates edge beliefs" --> PR
  RE --> API
  PR --> API
  VOI --> API
  MIT --> API
  OBS --> API
  API <--> EXP
  API --> DB
  API --> UI
  API --> CLI
  API --> PRC
  API --> MCP
```

Details, data model, deployment and design decisions: [docs/architecture.md](docs/architecture.md).
Scope, and what we deliberately do not build: [ADR 0004](docs/decisions/0004-product-scope.md).

## Quickstart

### Prerequisites

- Python 3.11 or 3.12
- Docker Engine with Compose v2: Docker Desktop, or Docker Engine inside WSL 2 on Windows
  (needed for the container build and the Docker twin)

### Run locally with Python

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"

aftershock summary                          # validate the dataset and print row counts
aftershock analyze S006 Unavailable         # blast radius of one change, with paths
aftershock analyze S002 "API incompatible" --json
aftershock benchmark                        # run all practice changes -> runs/benchmark/
aftershock benchmark --changes jury.xlsx --key key.csv   # unseen inputs, scored
aftershock serve                            # API on http://127.0.0.1:8000  (docs at /docs)
```

### Run with Docker

```bash
docker compose up --build
curl http://localhost:8000/ready
```

### Checks

```bash
ruff check . && ruff format --check .
pytest --cov
pre-commit install          # optional: run lint/format on every commit
```

## Repository layout

```
.
├── src/aftershock/      application package (data loading, API, CLI; analysis layers to come)
├── tests/               pytest suite
├── data/raw/            PS-04 participant workbook (synthetic)
├── docs/                architecture, rules, data notes, evaluation, roadmap, dev log, ADRs
├── .github/workflows/   CI (lint, tests, container smoke test) and CD (image publish, releases)
├── Dockerfile           multi-stage, non-root runtime image with healthcheck
└── docker-compose.yml   local stack
```

## CI/CD

| Workflow | Trigger | What it does |
|---|---|---|
| [CI](.github/workflows/ci.yml) | Every PR and every non-main branch push | Ruff lint and format check; pytest on Python 3.11 and 3.12 with coverage; Docker image build; Compose up with healthcheck wait; endpoint smoke test |
| [CD](.github/workflows/cd.yml) | Push to `main`, `v*.*.*` tags | Runs the full CI first, then builds a multi-arch image (amd64 + arm64) with SBOM and provenance attestation and pushes it to GitHub Container Registry. Tags also create a GitHub Release with generated notes. |

Dependabot keeps Python packages, GitHub Actions and the base image up to date.
Pipeline details: [docs/ci-cd.md](docs/ci-cd.md).

## Documentation

| Document | Contents |
|---|---|
| [Architecture](docs/architecture.md) | Components, data model, request flow, build status of each part |
| [Rules](docs/rules.md) | The official rules R1–R6, our exact interpretation, open questions for organizers |
| [Data notes](docs/data.md) | What is in the dataset and what we found when we analysed it |
| [Evaluation](docs/evaluation.md) | Benchmark protocol, metrics, test scenarios, limitations |
| [Roadmap](docs/roadmap.md) | Milestones mapped to judging criteria; demo plan |
| [Dev log](docs/devlog.md) | Dated record of what was done and why |
| [Decisions](docs/decisions/) | Architecture decision records |
| [Contributions](docs/contributions.md) | Team roles; third-party libraries, tools and AI assistance |
| [CI/CD](docs/ci-cd.md) | Pipeline stages, image tags, release process |

## Limitations

The dataset is synthetic with deterministic injected conditions. Results show risk exposure under
the published simulation rules. They are not predictions of real outages.

## License

[MIT](LICENSE)
