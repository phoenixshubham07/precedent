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

## Our benchmark harness (planned, milestone M1)

`aftershock benchmark` will:

1. Run every change in an input workbook (the practice sheet, or the jury's held-out inputs on the
   day) through the rule engine.
2. Write results as CSV/JSON: `change_id, component_id, risk, hop, path`.
3. When an answer key is supplied, report per-change precision, recall and F1 on exact
   (component, risk) pairs and on component IDs alone, plus the overall mean.

There is no public answer key. We build one by hand-verifying a sample of practice changes
against the rules and keep it in `tests/golden/`, covering:

| Scenario | Example |
|---|---|
| Unavailable root, large fan-out | CH013 (S006) |
| Incompatible, single matching first hop | CH003 (S002, Event) |
| Incompatible, no matching first-hop edge | empty result |
| Schema incompatible | CH007, under each interpretation in rules.md |
| Path through a cycle | built from the two back edges |
| Mixed strengths on competing paths | strongest path must win |
| Unknown component ID | clear error, no crash |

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
