# Architecture

## Goals and non-goals

**Goals**

- Reproduce the published propagation rules exactly, so benchmark answers are correct and
  auditable.
- State uncertainty explicitly, both as a label (Uncertain) and as a probability with an interval.
- Recommend the most informative next test for a proposed change.
- Check predictions against an executable system rather than only against the rules themselves.
- Run entirely locally: no paid APIs, no external accounts.

**Non-goals**

- Predicting production outages. The track defines this as a simulation challenge.
- Training models on the telemetry sheet. Analysis shows it carries no signal beyond the
  dependency list (see [data.md](data.md)).

## Build status

| Part | Status |
|---|---|
| Dataset ingest and validation (`aftershock.data`) | Built |
| HTTP API skeleton (`/health`, `/ready`, `/version`) | Built |
| CLI (`aftershock summary`, `aftershock serve`) | Built |
| CI/CD pipelines | Built |
| 1. Rule engine | Prototype validated outside the repo; implementation is next |
| Benchmark harness | Planned |
| Web UI risk map | Planned |
| 2. Probabilistic layer | Planned |
| 3. Test ranking (value of information) | Planned |
| 4. Docker twin | Planned |
| Explainer (Docker Model Runner) | Planned |
| docker-compose.yml ingestion | Planned |

## System diagram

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

## Components

### Ingest and validate

Reads the workbook once, checks that every required sheet and column exists, and rejects
dangling component references. Any schema problem stops startup with a clear error rather than
producing silently wrong analysis. The `/ready` endpoint reports this state.

### Typed dependency graph

Directed graph. Nodes are components with domain, type, criticality and owner. Edges point
**provider → consumer** (the direction impact travels, rule R1) and carry `contract_type`
(API, Data, Event, Auth), `strength` (Hard, Soft, Unknown) and `evidence`
(Confirmed, Observed, Inferred).

### 1. Rule engine

Implements R1–R5 exactly as written in [rules.md](rules.md).

- Each edge maps to a risk level: High, Degraded or Uncertain (R4).
- A path's risk is the minimum over its edges (weakest link). A component's risk is the maximum
  over all paths reaching it (strongest path wins) (R5).
- This is the widest-path (bottleneck) problem on a three-level ordered set. It is solved with a
  max-heap search that only re-visits a node when its level strictly improves. Levels are finite
  and only increase, so the search terminates on graphs with cycles.
- The first hop is filtered by contract type for incompatible changes (R2); later hops are not
  (R3).
- Output for every affected component: risk level, the edge sequence of the winning path, and
  whether it was reached directly or indirectly.

This layer alone produces the benchmark answers. Nothing in the other layers changes its labels.

### 2. Probabilistic layer

Treats propagation as an independent-cascade process. Each edge has a probability that a failure
of the provider affects the consumer, held as a Beta distribution whose prior comes from the
edge's strength and evidence class. Monte Carlo runs over the graph yield, for each component,
P(affected) and a credible interval. Observations from the Docker twin update the Beta parameters
(a conjugate update), so each experiment sharpens the next prediction.

### 3. Test ranking

For each uncertain edge in the blast radius, estimate how much the total uncertainty over affected
components (summed binary entropy) would fall if that edge's behaviour were known. Rank edges by
this expected reduction and present them as an ordered test plan.

### 4. Docker twin

- **Compose generator:** builds a Compose file for the affected subgraph only, so the stack stays
  small enough for a laptop. Every service uses the same stub image, configured through
  environment variables (its providers, contract types, timeout and fallback behaviour).
- **Fault injector:** applies the change. Unavailable stops the container; incompatible contracts
  switch the provider to a contract version its consumers reject; latency faults use network
  emulation.
- **Tracing:** stubs emit OpenTelemetry spans to Jaeger. The observed impact set is read from
  error and latency data per service.
- **Comparison:** predicted against observed, per component. The twin's behaviour depends on
  resilience settings (timeouts, fallbacks), not on the risk labels, so it can disagree with the
  rules. A soft dependency without a timeout behaving like a hard one is the kind of finding the
  twin exists to surface.

### Explainer

Calls a local model through Docker Model Runner's OpenAI-compatible endpoint. Input is the
computed paths, labels and probabilities; output is prose. If the model is unavailable, the API
returns a template-based explanation instead. The explainer cannot change any label.

## Request flow: analyse a change

```mermaid
sequenceDiagram
  participant U as Engineer (UI or CLI)
  participant A as API
  participant R as Rule engine
  participant P as Probabilistic layer
  participant T as Docker twin
  participant E as Explainer
  U->>A: POST change (component, change type)
  A->>R: propagate
  R-->>A: affected components, risk labels, paths
  A->>P: simulate with current edge beliefs
  P-->>A: P(affected) + intervals, ranked tests
  A->>E: explain (paths, labels, probabilities)
  E-->>A: explanation text (or template fallback)
  A-->>U: risk map + explanation + test plan
  opt Verify
    U->>A: run twin experiment
    A->>T: generate stack, inject fault, collect traces
    T-->>A: observed impact
    A->>P: update edge beliefs
    A-->>U: predicted vs observed
  end
```

## Technology choices

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Team familiarity; NetworkX and NumPy for graph and simulation work |
| API | FastAPI | Typed request and response models; automatic OpenAPI docs |
| Graph | NetworkX | Standard, well-tested graph library |
| Containers | Docker, Compose v2 | Packaging, the twin, and local model serving all use one toolchain |
| Tracing | OpenTelemetry, Jaeger | Vendor-neutral standard; Jaeger runs as one container |
| Fault injection | `docker stop`, Pumba, Toxiproxy | Existing open-source tools, no custom chaos code |
| Local LLM | Docker Model Runner | OpenAI-compatible, local, no paid API |
| CI/CD | GitHub Actions, GHCR | Free for public repos; native SBOM and provenance support |

Decisions with lasting consequences are recorded in [decisions/](decisions/).
