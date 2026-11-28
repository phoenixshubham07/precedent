# ADR 0006: The ledger decides; models assist and are verified

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

Answers must be correct for a point in time, respect authority and supersession, and never
disclose restricted content. Language models are good at reading varied text and writing fluent
answers. They are not reliable at any of those three guarantees.

## Decision

1. **Access is enforced before retrieval.** A role only ever reaches records it may read. This
   happens in the database (row-level security) and again in the application. No model, prompt
   or retrieved context ever contains a record the viewer may not read.
2. **The decision ledger sets every answer.** Value, decision record, rationale, supersession and
   status (answered, no decision yet, conflict, refused) come from replaying classified records
   as of the requested time.
3. **Models assist in three bounded places:**
   - classifying records the rules do not recognise (a second opinion, never silently overriding
     a document's status metadata);
   - retrieving and ranking records for open-ended questions;
   - rewriting the composed answer more naturally.
4. **Generated text is verified.** Each sentence an LLM writes must be supported by a cited
   source, as judged by a dedicated hallucination-detection model. If any sentence fails, the
   deterministic composed answer is returned instead.

## Consequences

- Benchmark answers are reproducible and auditable record by record.
- The system works with every model switched off; models improve coverage and wording only.
- We can measure each model's contribution separately (ablation), which a jury can check.
