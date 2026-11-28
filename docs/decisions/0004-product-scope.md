# ADR 0004: Product scope, and what we deliberately do not build

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

The aim is a product that looks and behaves as if a company shipped it, with credible
cloud-native and machine-learning depth, built in one 24-hour event. Every feature competes for
the same hours, and the jury includes ML faculty, who will question any model that does not fit
the data, and Docker engineers, who will notice container and tooling choices.

## Decision

Build in three tiers (see [roadmap.md](../roadmap.md)) and cut from the bottom up if time runs out.

**Tier 1, core product:** rule engine and benchmark; web UI; what-if mitigation and rollout
ordering.

**Tier 2, differentiators:**

- Probabilistic propagation, test planning by value of information, and greedy selection of a
  test budget.
- Pattern-based link prediction for suspected missing dependencies. A small, interpretable model
  evaluated by masked-edge cross-validation against baselines.
- Docker twin, using Testcontainers and Compose.
- An MCP server, so AI coding agents can check blast radius before changing a service.
- A pull-request check that classifies a change from an OpenAPI diff and posts the blast radius
  as a PR comment.

**Tier 3, cloud-native and operational polish:** evidence fusion from Compose files, Kubernetes
manifests, NetworkPolicies and traces; a Helm chart smoke-tested on kind; Prometheus metrics and
structured logs; an audit trail with exportable change-risk reports; a documentation site;
image vulnerability scanning; a scale test.

## Deliberately not built

| Not building | Why |
|---|---|
| Graph neural networks | 60 nodes and 107 edges. A GNN would overfit and be impossible to evaluate honestly. Logistic regression on graph features, cross-validated against baselines, is the right size of model. |
| Fine-tuning an LLM | The LLM only writes prose from computed facts (ADR 0003). There is nothing for it to learn that a prompt and a template cannot do. |
| Models trained on telemetry | No usable signal (see [data.md](../data.md)). |
| Real cloud deployment, VPCs, Terraform | Competition rules exclude paid accounts, and nothing deployed there could be checked on stage. Cloud-native value comes from reading the artefacts real platforms produce (manifests, NetworkPolicies, flow logs, traces), which works locally. |
| Kubernetes operator, multi-tenancy, SSO | Production concerns with no demo value in 24 hours. Listed as the production path in [architecture.md](../architecture.md). |
| Splitting Aftershock into microservices | Adds failure modes to a tool about failure modes, for no benefit at this size. |

## Consequences

- Every Tier 2 and Tier 3 feature sits beside the rule engine and never changes benchmark labels
  (ADR 0002). Suspected edges from link prediction are shown separately and are never used in
  benchmark output.
- Each ML component ships with its evaluation and a baseline comparison, or it does not ship.
