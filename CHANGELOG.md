# Changelog

All notable changes. Versions follow [Semantic Versioning](https://semver.org/); the HTTP API is
versioned separately under `/api/v1`.

## 1.1.0 (2026-11-28)

### Added

- Learned act classifier: FLAN-T5-base fine-tuned on 574 Qwen3 paraphrases of records, with
  values grounded in the record. On held-out projects: rules 12.6%, hybrid 99.3%; the
  rewritten-project suite goes from 206/270 to 270/270. Opt-in at ingestion
  (`precedent db ingest --act-model`); changes no reading on the real data.
- `precedent ml act-data | train-acts | eval-acts`.
- Keyboard navigation for the view tabs and role picker.
- Container smoke test covers the slides, fonts, catch-up and search on PostgreSQL.

## 1.0.0 (2026-11-28)

The INNOVEDAM 2026 submission for PS-01 "The Missing Context".

### Answers

- Decision ledger: access first, then time, authority and supersession (explicit or implicit);
  conflicts reported, never guessed. 900/900 on an independent metadata-derived suite.
- Question answering: rule parser, with a fine-tuned FLAN-T5-base for phrasing the rules are
  unsure of (68.0% to 99.1% on held-out phrasing and projects).
- Verified plain-English rewriting: Qwen3-4B, kept only if HHEM-2.1 and a fact lock pass every
  sentence (wrong values accepted: 29/30 to 0/30).

### Showing the noise

- Evidence profile: every record that states a value, ranked against the decision in force.
- Drift: records written after a change that still contradict it, with a correction notice
  generated from the record.
- Catch-up: what changed in every visible decision between two dates.
- Honest search: keyword search inside the access boundary, every hit labelled.
- Handover pack for a departing employee.

### Platform

- PostgreSQL 17 with row-level security; fails closed with no role set.
- REST API v1, web UI (register design, offline, phone-friendly), CLI, MCP server with the role
  fixed at startup, signed role tokens (JWT HS256) as an alternative to demo mode.
- Red-team leak suite over every surface, both backends: 0 leaks.
- CI: lint, tests on Python 3.11 and 3.12 with PostgreSQL, red-team against PostgreSQL, browser
  tests, container smoke test. CD: multi-arch image on GHCR with SBOM and provenance.
- A five-slide deck at `/deck.html`, served by the same offline server.

## 0.2.0

PS-01 foundation: loader, act classifier, ledger, benchmark, CLI and API.

## 0.1.x

PS-04 work, preserved at tag `ps04-final`.
