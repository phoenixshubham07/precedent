# Simulation rules and our interpretation

Source: `Rules` sheet of `PS04_Before_It_Breaks.xlsx`. The jury's hidden answer key follows
these rules, so the rule engine must match them exactly. Where a rule is ambiguous, this document
states what we implement and why, and lists the question to put to the organizers.

## Official rules (verbatim)

| Rule | Text |
|---|---|
| R1 | Dependency direction: consumer relies on provider; impact traverses provider to consumer. |
| R2 | Unavailable affects all first-hop contract types. Incompatible affects matching type only (API, Data, Event, Auth). |
| R3 | After first hop, all downstream contract types may be exposed. |
| R4 | Hard confirmed/observed = High; Unknown or Inferred = Uncertain; Soft confirmed/observed = Degraded. |
| R5 | Path risk is weakest link; strongest path wins; root High. Cycles must terminate. |
| R6 | Outputs are simulated risk exposure, not real outage predictions. |

## Interpretation

**Edge risk (R4).** Evaluated in this order:

| strength | evidence | edge risk |
|---|---|---|
| Unknown | any | Uncertain |
| any | Inferred | Uncertain |
| Hard | Confirmed or Observed | High |
| Soft | Confirmed or Observed | Degraded |

**Ordering.** High > Degraded > Uncertain (see open question 2).

**Propagation (R1, R2, R3, R5).**

1. The changed component (root) has risk High.
2. Traverse edges from provider to consumer.
3. On the first hop out of the root: for an `Unavailable` change, use every edge; for
   `<Type> incompatible`, use only edges whose `contract_type` equals `<Type>`.
4. On later hops, use every edge.
5. Path risk = minimum edge risk along the path. Component risk = maximum path risk over all
   paths that reach it.
6. A component is re-expanded only if its risk strictly improves. Risk takes one of three values
   and never decreases, so traversal terminates on cyclic graphs.

**Formal statement.** For root *r* and component *v*, risk(v) = max over valid paths *p* from
*r* to *v* of min over edges *e* in *p* of level(e). This is the widest-path problem; a
Dijkstra-style search with a max-heap solves it exactly.

## Open questions for the organizers

Ask these at Checkpoint 1 and record the answers here.

1. **"Schema incompatible" has no matching contract type.** R2 lists API, Data, Event and Auth,
   but 5 of the 36 practice changes are `Schema incompatible` (CH007, CH017, CH021, CH024,
   CH028). Read literally, they affect nothing. Our assumption: Schema maps to `Data`.
   *Answer:* pending.
2. **Is Uncertain weaker than Degraded?** R5's "weakest link" needs a total order. We assume
   High > Degraded > Uncertain. If Uncertain is meant to sit outside the order (for example, kept
   as a separate flag), several labels change.
   *Answer:* pending.
3. **Is the root listed in the output?** R5 says "root High". Should the expected answer
   include the changed component itself as a (component, High) pair?
   *Answer:* pending.
4. **Do the risk labels differ between Unavailable and incompatible changes beyond the first-hop
   filter?** We assume they don't: both use R4 edge levels.
   *Answer:* pending.

Until these are answered, each assumption is a single named constant in the engine, so it can be
switched in one place and the benchmark re-run.
