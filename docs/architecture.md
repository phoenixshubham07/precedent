# Architecture

## Goals and non-goals

**Goals**

- Reproduce the published propagation rules exactly, so benchmark answers are correct and
  auditable.
- State uncertainty explicitly, both as a label (Uncertain) and as a probability with an interval.
- Tell engineers what to do: which test to run first, which mitigation shrinks the blast radius
  most, and in what order to roll out an incompatible change.
- Check predictions against an executable system rather than only against the rules themselves.
- Meet engineers where changes happen: pull requests, AI coding agents, the terminal, a browser.
- Run entirely locally: no paid APIs, no external accounts.

**Non-goals** (full list with reasons in [ADR 0004](decisions/0004-product-scope.md))

- Predicting production outages. The track defines this as a simulation challenge.
- Models trained on the telemetry sheet, graph neural networks, LLM fine-tuning.
- Real cloud deployment. Cloud-native value comes from reading the artefacts real platforms
  produce.

## System diagram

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

## Build status

| Part | Tier | Status |
|---|---|---|
| Dataset ingest and validation (`aftershock.data`) | 0 | Built |
| API skeleton (`/health`, `/ready`, `/version`), CLI | 0 | Built |
| CI/CD pipelines | 0 | Built |
| Rule engine (`aftershock.engine`), benchmark command (`aftershock.benchmark`) | 1 | Built and verified against a brute-force oracle |
| `/api/v1` | 1 | Next |
| What-if mitigations, rollout ordering | 1 | Planned |
| Web UI | 1 | Planned |
| Probabilistic layer, test planning | 2 | Planned |
| Link prediction | 2 | Planned |
| Docker twin | 2 | Planned |
| MCP server, PR check, explainer | 2 | Planned |
| Evidence fusion, reachability pruning | 3 | Planned |
| Helm chart, metrics, audit trail, docs site, CVE gate | 3 | Planned |

## Components

### Ingest, validate, fuse evidence

Reads every source into one typed graph. Each source maps to an evidence class from the dataset's
vocabulary:

| Source | What it shows | Evidence class |
|---|---|---|
| PS-04 workbook | Curated dependency list | As given |
| Compose `depends_on`, Kubernetes manifests, service hostnames in environment variables | Declared intent: "this service is configured to call that one" | Confirmed |
| Traces (OpenTelemetry/Jaeger) | Calls that actually happened | Observed |
| Link prediction | Likely by architecture pattern, no direct evidence | Inferred (suspected) |
| NetworkPolicies, allow-lists | Which calls are *possible* at all | Constraint: rules out edges |

When sources disagree, the strongest evidence wins and every source is kept for display. Schema
problems stop startup with a named error; `/ready` reports the state.

### Typed dependency graph

Directed graph. Nodes are components with domain, type, criticality and owner. Edges point
**provider → consumer** (the direction impact travels, rule R1) and carry `contract_type`,
`strength`, `evidence` and the list of sources supporting them.

### 1. Rule engine

Implements R1–R5 exactly as written in [rules.md](rules.md).

- Each edge maps to a level: High, Degraded or Uncertain (R4).
- Path risk = minimum level along the path; component risk = maximum over paths (R5).
- This is the widest-path (bottleneck) problem. With only three levels it decomposes by
  threshold: a component's risk is at least *t* exactly when it is reachable using only edges of
  level ≥ *t*. The engine runs one breadth-first search per level, strongest first, and each
  component takes the strongest level at which it is reached.
- Each search keeps a visited set, so it terminates on cyclic graphs. Breadth-first order makes
  the reported path the shortest one that earns the label. Cost is O(3 × (V + E)).
- First hop filtered by contract type for incompatible changes (R2); later hops are not (R3).
  The root is never re-entered, so a loop back through it cannot bypass the contract filter.
- Output per affected component: level, the shortest justifying path, direct or indirect.
- Verified against an independent brute-force oracle that enumerates every simple path, for all
  36 practice changes under every rule interpretation (`tests/test_engine.py`).

This layer alone produces benchmark answers. Nothing else changes its labels
([ADR 0002](decisions/0002-deterministic-core.md)).

### What-if mitigations and rollout ordering

- **Mitigations:** for each edge on a winning path, re-run the engine with that edge softened
  (Hard→Soft, standing for a timeout with fallback or a circuit breaker) or removed (decoupling,
  for example through a queue). Rank candidates by the drop in exposure weighted by criticality
  tier (Tier 0 > Tier 1 > Tier 2).
- **Rollout order:** for an incompatible contract change, produce an expand/contract plan.
  Deploy the provider supporting both versions, migrate consumers in reverse dependency order,
  then remove the old version.

### 2. Probabilistic layer

Treats propagation as an independent-cascade process. Each edge has a probability that a failure
of the provider affects the consumer, held as a Beta distribution whose prior is set by strength
and evidence class (values documented and adjustable). Seeded Monte Carlo runs give P(affected)
and a credible interval per component. Expected impact = P(affected) × criticality weight.
Docker twin observations update the Beta parameters by conjugate update.

### 3. Test planning

For each uncertain edge in the blast radius, estimate the expected fall in total uncertainty
(summed binary entropy over affected components) if that edge's behaviour were known. Pick a
budget of *k* tests greedily, re-scoring after each pick.

### Link prediction

Predicts likely-missing dependencies from recurring architecture patterns
([data.md](data.md), "Structural regularity"). Features per candidate pair: same domain;
frequency of the (consumer type, provider type) pair in other domains; common neighbours;
Adamic–Adar index; provider type. Model: logistic regression, chosen for size and
interpretability. Evaluated by masked-edge cross-validation against a type-pair-frequency
baseline and a random baseline. Suspected edges appear in the UI as dashed lines and feed the
probabilistic layer with a low prior. They never enter the rule engine.

### 4. Docker twin

- **Compose generator:** a Compose file for the affected subgraph only. Every service uses the
  same stub image, configured through environment variables (providers, contract versions,
  timeout, fallback).
- **Fault injector:** Unavailable stops the container; incompatible contracts switch the provider
  to a version its consumers reject; latency faults use network emulation.
- **Tracing:** stubs emit OpenTelemetry spans to Jaeger; observed impact is read per service.
- **Comparison:** predicted against observed per component. Twin behaviour depends on resilience
  settings, not labels, so it can disagree with the rules. A soft dependency without a timeout
  behaving like a hard one is the kind of finding the twin exists to surface.
- Integration tests drive the twin through Testcontainers.

### Surfaces

| Surface | For | Contents |
|---|---|---|
| Web UI | Engineers reviewing a change | Risk map, paths, probabilities, test plan, mitigations, twin results |
| CLI | Terminal use and the live benchmark | `analyze`, `benchmark`, `summary`, `serve` |
| PR check | Teams, at review time | GitHub Action: OpenAPI diff → change type → blast-radius comment on the PR |
| MCP server | AI coding agents | Tools `analyze_change`, `explain_component`, `suggest_tests`; usable from Docker MCP Toolkit and any MCP client |

All surfaces call the same versioned REST API, so the answers never differ between them.

### Explainer

Local model through Docker Model Runner's OpenAI-compatible endpoint. Input is computed facts
only; output is prose. Template fallback when the model is unavailable
([ADR 0003](decisions/0003-local-llm-for-explanations-only.md)).

### Audit trail

SQLite records every analysis and twin run: input, engine version, rule assumptions, results.
Any analysis can be exported as a Markdown change-risk report to attach to a change ticket.

## Request flow: analyse a change

```mermaid
sequenceDiagram
  participant U as Engineer, PR check or AI agent
  participant A as API
  participant R as Rule engine
  participant P as Probabilistic layer
  participant M as What-if
  participant T as Docker twin
  participant E as Explainer
  U->>A: POST /api/v1/changes/analyze
  A->>R: propagate
  R-->>A: affected components, labels, paths
  A->>P: simulate with current edge beliefs
  P-->>A: P(affected) + intervals, ranked tests
  A->>M: evaluate mitigations, rollout order
  M-->>A: ranked mitigations, plan
  A->>E: explain computed facts
  E-->>A: text (or template fallback)
  A-->>U: risk map, test plan, mitigations, explanation
  opt Verify
    U->>A: POST /api/v1/twin/runs
    A->>T: generate stack, inject fault, collect traces
    T-->>A: observed impact
    A->>P: update edge beliefs
    A-->>U: predicted vs observed
  end
```

## Deployment

| Target | How |
|---|---|
| Laptop | `docker compose up` (API + UI; Jaeger and twin services under a profile) |
| Kubernetes | Helm chart, smoke-tested on kind in CI |
| CI | GitHub Action for PR checks; the published image runs as a step |

## Production path (beyond the hackathon)

What a company would add next, in priority order: authentication and per-team access control on
the API; a persistent graph store with history, so architecture drift can be diffed over time;
continuous ingestion from a tracing backend and from cloud flow logs; a Kubernetes operator that
re-scores blast radius on every deployment.

## Technology choices

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | NetworkX, NumPy, scikit-learn for graph, simulation and the link model |
| API | FastAPI | Typed models; automatic OpenAPI docs |
| UI | Cytoscape.js | Purpose-built for interactive graphs |
| Containers | Docker, Compose v2, Testcontainers | One toolchain for packaging, twin and tests |
| Orchestration | Helm, kind | Standard Kubernetes packaging; kind runs in CI for free |
| Tracing | OpenTelemetry, Jaeger | Vendor-neutral; Jaeger is one container |
| Fault injection | `docker stop`, Pumba, Toxiproxy | Existing open-source tools |
| Contract diffing | oasdiff | Mature open-source OpenAPI breaking-change detector |
| Agent integration | Model Context Protocol | Open standard; supported by Docker MCP Toolkit |
| Local LLM | Docker Model Runner | OpenAI-compatible, local, no paid API |
| Storage | SQLite | Zero-ops; enough for an audit trail |
| CI/CD | GitHub Actions, GHCR | Free for public repos; native SBOM and provenance |
