# 0009. Show the noise: evidence profile, drift and catch-up

- Status: accepted
- Date: 2026-11-28

## Context

The ledger answers "what is the decision in force, and why". A reader still cannot see *why the
question was hard*: how many records disagree with the answer, which of them are recent, and who
wrote them. Measured on the dataset, 200 of 240 value statements are wrong today, the newest one
on every project is wrong, and 80 were written after the decision they contradict. In a real
organization those records are what people find, quote and act on.

## Decision

Add three read-only views computed from a resolved `DecisionState` and the ledger's role view:

1. **Evidence profile**: every claim stating a value for the decision, with a standing relative to
   the decision in force at the requested moment.
2. **Drift**: claims after a value was replaced that still state it, or that push an unapproved
   value after the decision, with author and delay.
3. **Catch-up**: per visible decision, the state at two moments, the approvals between them, drift
   and new questions.

The ledger exposes one new method, `Ledger.evidence(state)`, which applies the same access and
time filters as `resolve`. A refused project has no evidence; catch-up counts projects the role
may not open but never describes them.

The UI's correction notice is assembled from ledger fields (value, record, time, rationale,
replaced and unapproved values). No language model writes it.

## Consequences

- The demo can show the problem, not only the answer: "2 of 12 records match; the newest states a
  value nobody approved."
- Drift is evidence of disagreement after a decision, not proof that the author saw it. The UI
  says "may be working from the old answer", and the README lists this limitation.
- New surfaces are new leak paths, so the red-team suite scans `/state` (all projects), `/changes`
  (several windows), `/span` and the MCP tools, on both backends, with a Manager control.
- Search reuses the same standings: every hit is labelled, and the decisions in force are
  returned with the hits. The keyword index is built per request from the role's records, so
  term statistics cannot leak restricted content.
- Standing labels are a public contract (`in_force`, `agrees`, `superseded`, `outdated`,
  `unapproved`, `disputed`, `unresolved`); a test pins them.
