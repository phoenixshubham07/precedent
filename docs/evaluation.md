# Evaluation

## How the jury scores PS-04

The live benchmark gives unseen component changes, including unavailable services and
incompatible contracts. The jury compares predicted **(component, risk)** pairs with a hidden key,
inspects the paths, and checks that cyclic graphs terminate. Set-based answers are scored with
precision, recall and F1 = 2PR / (P + R); two empty sets count as correct.

| Track criterion | Marks |
|---|---|
| Affected component correctness | 3 |
| Direct / indirect dependency reasoning | 2 |
| Risk classification and uncertainty | 2 |
| Handling unseen changes and cycles | 2 |
| Useful mitigation / evidence | 1 |

## Benchmark harness (built)

```bash
# Evaluation day: run the jury's held-out inputs (xlsx or csv with change_id, component_id, change_type)
aftershock benchmark --changes jury_inputs.xlsx --out runs/jury

# If a key is available (change_id, component_id, risk; blank component = no impact)
aftershock benchmark --changes jury_inputs.xlsx --key key.csv
```

- Runs every change, writes `predictions.csv` (one row per exposed component, with path) and
  `predictions.json`.
- A bad row (unknown component, unknown change type) is reported and skipped; the rest still run.
  `--strict` makes such rows fail the command.
- With a key: per-change precision, recall and F1 on exact (component, risk) pairs and on
  component IDs alone, with means. Both-empty is scored as correct, per the protocol.
- Rule interpretations can be switched by flag if the organizers rule on an open question
  ([rules.md](rules.md)).

**Current results on the 36 practice changes:** 0 input errors, 79 exposed (component, risk)
pairs, 0.7 ms total engine time on a laptop.

## Correctness evidence (built)

There is no public answer key, so correctness is checked in two independent ways
(`tests/test_engine.py`):

1. **Brute-force oracle.** A separate implementation enumerates every simple path from the root
   and takes the max-min level and the shortest hop count directly from the definition in R5. It
   agrees with the engine on all 36 practice changes, under all four combinations of the Q1 and Q2
   interpretations. Every reported path is also checked to be connected, to start at the root,
   and to earn exactly the reported level.
2. **One hand-built graph per rule**, small enough to verify by eye:

| Scenario | Test |
|---|---|
| All nine strength × evidence combinations (R4) | `test_edge_risk` |
| Direction provider → consumer (R1) | `test_impact_flows_provider_to_consumer_only` |
| First-hop contract filter; Unavailable uses all contracts (R2) | `test_incompatible_filters_first_hop_by_contract`, `test_unavailable_uses_every_first_hop_contract` |
| Any contract after the first hop (R3) | `test_after_first_hop_any_contract_propagates` |
| Weakest link; strongest path wins even when longer (R5) | `test_path_risk_is_weakest_link`, `test_strongest_path_wins_even_if_longer` |
| Cycles terminate, including loops through the root | `test_cycles_terminate`, `test_loop_back_through_root_does_not_bypass_contract_filter` |
| Schema mapping, risk order, root listing switchable | `test_schema_mapping_is_configurable`, `test_risk_order_is_configurable`, `test_root_reported_only_when_configured` |
| Unknown component or change type | clear error, no crash |

## Probabilistic layer (planned, milestone M3)

Probabilities are checked against outcomes from Docker twin runs, not against the rules.

- **Brier score** and a **reliability diagram** (predicted probability bucket against observed
  frequency).
- **Interval coverage:** the share of observed outcomes inside the stated credible interval.
- **Value-of-information check:** after testing the top-ranked edge, total uncertainty should fall
  by more than after testing a randomly chosen uncertain edge.

## Link prediction (planned, item 2.3)

- **Protocol:** masked-edge cross-validation. Hide a random 20% of known edges, train on the
  rest, and score held-out edges against an equal number of sampled non-edges. Repeat over
  several seeds and report mean ± standard deviation.
- **Metrics:** ROC-AUC, average precision, precision@k.
- **Baselines:** random scoring; type-pair frequency alone. The model ships only if it beats
  both.
- **Stated limitation:** the synthetic graph was generated with templates, so good scores show
  the model picks up architecture patterns. They do not show how it would perform on a real
  company's graph.

## What-if mitigations (planned, item 1.4)

For each practice change, report blast radius and criticality-weighted exposure before and after
the top-ranked mitigation. The check is that the ranking agrees with brute-force re-evaluation
of every candidate.

## Reliability tests

- Malformed or incomplete workbook: startup fails with a named error; `/ready` returns 503.
- Unknown component or change type in a request: 4xx with a message, never a 500.
- Explainer model unavailable: API falls back to template text.
- Twin experiment failure: reported as failed, never shown as "no impact".

## Limitations we will state in the demo

- Data is synthetic with deterministic injected conditions. Accuracy against the key shows that we
  implement the rules correctly; it does not show real-world predictive accuracy.
- The twin's stub services model contract behaviour, timeouts and fallbacks. They do not model
  resource exhaustion, data corruption or partial deploys.
- Edge priors in the probabilistic layer are chosen, not learned. We say so, and we show how twin
  observations move them.
