# ADR 0001: Compete in PS-04 "Before It Breaks"

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

INNOVEDAM 2026 offers four tracks. The jury includes machine-learning faculty and engineers from
Docker. Every track has a live benchmark against a hidden key that follows the published rules,
and all datasets are synthetic with deterministic injected conditions.

## Decision

Choose PS-04 "Before It Breaks": change-impact analysis across 60 services.

## Reasons

- **Fit with the jury.** Service dependencies, contracts and containers are Docker engineers' home
  ground. The track's emphasis on uncertainty and incomplete evidence gives room for probabilistic
  reasoning that ML faculty can examine on its merits.
- **The benchmark is exactly solvable.** The rules reduce to a widest-path problem. A prototype
  handled all 36 practice changes and the cyclic graph. Marks for correctness can be secured
  early, leaving time for innovation.
- **Room to stand out.** The obvious solution stops at graph traversal. Quantified uncertainty,
  test ranking and verification against running containers go well beyond it.

## Alternatives considered

- **PS-01 The Missing Context.** Suits a retrieval-augmented LLM pipeline, which many teams are
  likely to build. Its scoring also penalises any leak of restricted content, a known weakness of
  LLM pipelines.
- **PS-02 The Ripple Effect.** Scoring is a transitive traversal with simple notification rules.
  It leaves little technical room for differentiation and has little to do with Docker.
- **PS-03 The Unwritten Process.** Workable with existing process-mining libraries (pm4py), but
  the logs are a few injected variants on uniform noise. Predictive models on 125 synthetic cases
  would not stand up to ML faculty, and the Docker connection is weak.

## Consequences

- The rule engine is the source of truth for benchmark answers ([ADR 0002](0002-deterministic-core.md)).
- Docker is needed locally for the twin and for local model serving.
- The rule ambiguities in [rules.md](../rules.md) must be resolved with the organizers early.
