# ADR 0003: A local LLM writes explanations only

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

Readable explanations and test plans help engineers act on results. The competition forbids
requiring paid APIs, and an LLM making risk decisions would be neither reproducible nor
auditable.

## Decision

Use a local open-weight model through Docker Model Runner's OpenAI-compatible endpoint. Its input
is the already-computed paths, labels and probabilities; its output is text. If the model is not
available, the API returns template-generated text instead.

## Consequences

- No data leaves the machine and nothing needs an API key.
- The system works fully without the model; it only reads less naturally.
- The explainer's prompt must contain only computed facts, so it has nothing to invent from.
