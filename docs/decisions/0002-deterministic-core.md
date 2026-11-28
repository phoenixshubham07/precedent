# ADR 0002: The rule engine is the single source of truth for risk labels

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

The benchmark compares (component, risk) pairs with a key derived from the published rules. We
also want probabilistic estimates and a Docker twin, both of which can disagree with those rules.

## Decision

Risk labels come only from the deterministic rule engine. The probabilistic layer, the twin and
the explainer add information next to the labels (probabilities, intervals, observed outcomes,
prose) but never overwrite them. Disagreements are shown as findings, for example: "labelled
Degraded; failed in 9 of 10 twin runs".

## Consequences

- Benchmark output is reproducible and can be audited path by path.
- Later layers can be developed, or dropped, without risking the benchmark score.
- The UI has to present a label and a probability side by side clearly.
