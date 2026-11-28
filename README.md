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

Aftershock answers one question in four layers. Each layer is independent and each one can be
checked on its own.

| Layer | Question it answers | Method |
|---|---|---|
| 1. Rule engine | Which components are exposed, at what risk level, and why? | Widest-path fixpoint over the typed dependency graph, implementing the published rules R1–R5 exactly. Cycle-safe. Every label comes with the path that justifies it. |
| 2. Probabilistic layer | How sure are we? | Each edge carries a Beta belief about whether a failure propagates along it, set from its evidence class. Monte Carlo cascades give P(affected) with confidence intervals. |
| 3. Test ranking | What should we test first? | Value of information: for each uncertain edge, the expected reduction in uncertainty over the blast radius if that edge were tested. |
| 4. Docker twin | Does the prediction hold up? | Generate a Compose stack of stub services for the affected subgraph, inject the change (stop a container, break a contract, add latency), collect traces, and compare predicted with observed impact. Observations update the edge beliefs. |

A local LLM served by Docker Model Runner turns computed paths into readable explanations and test
plans. It never assigns risk; layer 1 does.

```mermaid
flowchart LR
  subgraph IN["Inputs"]
    WB["PS-04 workbook<br/>components, dependencies,<br/>telemetry, changes"]
    DC["Real docker-compose.yml<br/>(optional)"]
    CH["Proposed change<br/>component + change type"]
  end

  subgraph CORE["Analysis engine"]
    ING["Ingest and validate"]
    G[("Typed dependency graph")]
    RE["1. Rule engine<br/>labels + justifying paths"]
    PR["2. Probabilistic layer<br/>P(affected) with CI"]
    VOI["3. Test ranking<br/>value of information"]
  end

  subgraph TWIN["4. Docker twin"]
    GEN["Compose generator"]
    STUB["Stub service containers"]
    FI["Fault injector"]
    OT["OpenTelemetry + Jaeger"]
    OBS["Predicted vs observed"]
  end

  EXP["Explainer<br/>Docker Model Runner"]
  API["FastAPI"]
  UI["Web UI: risk map"]
  BM["Benchmark CLI"]

  WB --> ING
  DC --> ING
  ING --> G
  G --> RE
  CH --> RE
  G --> PR
  RE --> PR
  PR --> VOI
  RE --> GEN --> STUB
  FI --> STUB
  STUB --> OT --> OBS
  OBS -- "evidence updates edge beliefs" --> PR
  RE --> API
  PR --> API
  VOI --> API
  OBS --> API
  API <--> EXP
  API --> UI
  RE --> BM
```

Details, data model and design decisions: [docs/architecture.md](docs/architecture.md).

## Quickstart

### Prerequisites

- Python 3.11 or 3.12
- Docker Desktop with Compose v2 (needed for the container build and, later, the Docker twin)

### Run locally with Python

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"

aftershock summary          # validate the dataset and print row counts
aftershock serve            # API on http://127.0.0.1:8000  (docs at /docs)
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
