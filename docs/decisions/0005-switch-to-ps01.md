# ADR 0005: Switch from PS-04 to PS-01 "The Missing Context"

- **Status:** Accepted. Supersedes ADRs 0001–0004 (PS-04, archived at tag `ps04-final`).
- **Date:** 2026-11-28

## Context

We started on PS-04 and built a verified rule engine, benchmark and mitigation analysis. Building
it showed that PS-04's rules are deterministic: every competent team reaches the same benchmark
answers, so correct output there does not separate approaches. Most teams had also chosen PS-04.

## Decision

Switch to PS-01: recover authoritative knowledge as of a requested time, for a given viewer, with
evidence.

## Reasons

- **The benchmark itself separates approaches.** Every project in the dataset follows the same
  lifecycle with built-in traps: the newest document is always an unapproved note, handover
  guides repeat superseded values, and messages carry rumours ("not signed off") and stale
  echoes. Similarity-based retrieval surfaces exactly the wrong records. Scoring rewards time
  handling (2), authority (2) and authorization (2), and gives zero credit for any restricted
  leak. A correct, time- and access-aware system scores visibly better than a typical RAG
  pipeline on the jury's own test.
- **Depth for the ML jury.** Classifying the epistemic role of free text, verifying generated
  answers against sources, and calibrated abstention are real NLP problems, each with a
  measurable evaluation.
- **Fit for the Docker jury.** A self-contained local AI stack (database, models on the GPU,
  API) under Compose, and an MCP server that enforces the caller's access rights.
- **Team experience.** The developer has built a hybrid rule + embedding + NLI + T5 pipeline
  before (Ingredio).

## Consequences

- PS-04 code is preserved on `archive/ps04` and tag `ps04-final`. Repository structure, CI/CD,
  container hardening and documentation practice carry over.
- Product renamed from Aftershock to Precedent; package `precedent`.
