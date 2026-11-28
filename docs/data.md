# Data notes

All records are synthetic and supplied by the organizers in
`data/raw/PS04_Before_It_Breaks.xlsx`. The organizer-only validation workbook is never stored in
this repository (`.gitignore` blocks `JURY_ONLY*`).

## Sheets

| Sheet | Rows | Contents |
|---|---|---|
| Components | 60 | `component_id`, name, domain, type, criticality tier, version, owning team |
| Dependencies | 107 | `consumer_id` relies on `provider_id`; `contract_type`, `strength`, `evidence` |
| Telemetry | 600 | Call observations per consumer/provider pair: count, status, latency |
| Changes | 36 | Practice changes: component, change type, urgency |
| Rules | 6 | Simulation rules R1–R6 (see [rules.md](rules.md)) |

Six domains (Identity, Commerce, Fulfillment, Billing, Analytics, Platform) with 10 components
each. Ten component types (Gateway, API, Worker, Database, Cache, Queue, Adapter, Scheduler,
Reporting, Policy), six of each.

## Dependency mix

| strength / evidence | Confirmed | Observed | Inferred |
|---|---|---|---|
| Hard | 21 | 29 | 17 |
| Soft | 11 | 13 | 4 |
| Unknown | 2 | 7 | 3 |

Contract types: API 43, Event 24, Auth 22, Data 18.

Under rule R4, 50 edges are High, 24 are Degraded and 33 are Uncertain. About a third of the
graph is uncertain, which is why the probabilistic layer and test ranking matter.

## Findings from analysis (2026-11-28)

- **The graph has cycles.** Depth-first search finds 2 back edges, so traversal must be
  cycle-safe. No self-loops and no duplicate edges.
- **Telemetry does not reveal hidden dependencies.** All 105 distinct consumer/provider pairs in
  Telemetry already appear in Dependencies; 2 dependencies have no telemetry at all. No pair
  appears in reverse.
- **Telemetry status is close to uniform.** Timeout 206, OK 199, Retry 195 across all
  observations, with no visible difference between evidence classes. Training a link-prediction
  or failure model on it would fit noise. We use telemetry only as call-volume context, not as
  a learning signal.
- **Practice changes cover all change types.** Unavailable, API, Event, Auth and Schema
  incompatible. Schema has no matching contract type (see rules.md, open question 1).
- **Blast radii vary widely.** A prototype of the rule engine gives an average of 2.2 affected
  components per practice change, but CH013 (S006 identity-queue unavailable) reaches 22. The UI
  must handle both a single affected service and a large fan-out.

## Structural regularity (2026-11-28, second pass)

The dependency graph follows recurring architecture patterns, which makes missing-edge
prediction a well-posed learning task:

- **83% of edges stay within one domain** (89 of 107).
- **36 distinct (consumer type, provider type) pairs**, of which 22 recur in three or more
  domains. Reporting→Policy and Adapter→API appear in all six domains.
- **Only six types ever act as providers:** Policy (20 edges), Database (19), API (18), Cache (17),
  Adapter (17), Queue (16). Gateways, Workers, Schedulers and Reporting components are pure
  consumers.

These patterns are the features for the link-prediction model (see
[evaluation.md](evaluation.md), "Link prediction").

Telemetry by edge strength, for completeness: Unknown edges show a higher Retry share (26 of 53,
49%) than Hard (30%) or Soft (33%) edges, but the sample is small and latency means are identical
(about 410 ms). We report this and do not model it.

## Conventions

- Timestamps are ISO local time (IST). Durations are minutes.
- Blank cells mean unknown or not applicable.
- Join on stable IDs: `S###` components, `L###` edges, `OBS###` observations, `CH###` changes.
