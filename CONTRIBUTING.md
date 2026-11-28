# Contributing

## Workflow

1. Pick or create an issue for the roadmap item ([docs/roadmap.md](docs/roadmap.md)).
2. Branch from `main`: `feat/<short-name>`, `fix/<short-name>` or `docs/<short-name>`.
3. Commit in small steps using [Conventional Commits](https://www.conventionalcommits.org/):
   `feat: add widest-path rule engine`, `fix: terminate traversal on cycles`, `docs: ...`,
   `test: ...`, `ci: ...`.
4. Open a pull request. CI must pass. Fill in the template checklist.
5. Merge to `main`. CD publishes a new image automatically.

Never commit directly to `main`, and never commit organizer-only (jury) data.

## Before you push

```bash
ruff check . && ruff format --check .
pytest
```

`pre-commit install` runs Ruff on every commit automatically.

## Documentation is part of the change

- Add a [dev log](docs/devlog.md) entry for every meaningful change: what, why, what you learned.
- Changed how a rule is interpreted? Update [docs/rules.md](docs/rules.md).
- Made a decision that is costly to reverse? Add an ADR in [docs/decisions/](docs/decisions/).
- Added a library, tool, model or copied code? List it in
  [docs/contributions.md](docs/contributions.md).

## Code conventions

- Python 3.11+, type hints on public functions.
- Analysis code is pure and deterministic: no I/O, no global state, no randomness without an
  explicit seed.
- Invalid input raises a named error with a clear message; never return a silently empty result.
- Every bug fix comes with a test that would have caught it.
