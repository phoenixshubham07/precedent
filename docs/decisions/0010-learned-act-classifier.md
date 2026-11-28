# 0010. A learned act classifier, trained on paraphrases, behind the rules

- Status: accepted
- Date: 2026-11-28

## Context

The rule classifier is exact on the dataset because every record follows a template. On LLM
paraphrases of the same records it recognises 12.6% (it mostly answers "other"), so a rules-only
ledger would silently lose decisions as soon as people write freely. The zero-shot DeBERTa model
planned in ADR 0007 was a 1.7 GB download on a 0.3 MB/s link, and zero-shot labels would not
extract values.

## Decision

- Generate training data by paraphrasing records with the local Qwen3-4B (JSON-schema output),
  each paraphrase inheriting its original's act and value. Split by project; exclude restricted
  records entirely.
- Fine-tune FLAN-T5-base (already local, already used for the parser) to output act and value.
  Keep a value only if it occurs in the record.
- Hybrid: rules first; the model only for records the rules call "other". Authority is never the
  model's: a decision still needs an approved document.
- Opt-in at ingestion (`--act-model`), with the reader stored per claim (`claims.method`).

## Consequences

- Held-out projects: 99.3% acts; rewritten-project suite 270/270 against 206/270 for rules only.
- On the real dataset the model changes no reading, so enabling it cannot change an answer here.
- The test holds out projects but not writers; the number is an upper bound until checked on
  real records labelled by people.
- Ingestion with the model needs PyTorch and the weights; the default path stays dependency-free.
