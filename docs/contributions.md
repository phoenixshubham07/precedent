# Contributions and disclosure

Required by the INNOVEDAM submission rules: individual roles, and every third-party library,
model, tool and piece of reused code.

## Team

| Member | Role | Main areas |
|---|---|---|
| phoenixshubham07 | Sole developer | Everything: problem analysis, architecture, implementation, testing, documentation, demo |

Commit history is the detailed record of who did what.

## Third-party libraries

| Library | License | Used for |
|---|---|---|
| FastAPI | MIT | HTTP API |
| Uvicorn | BSD-3-Clause | ASGI server |
| Pydantic | MIT | Request and response models |
| openpyxl | MIT | Reading the dataset workbook |
| NetworkX | BSD-3-Clause | Graph data structures |
| NumPy | BSD-3-Clause | Monte Carlo simulation |
| pytest, pytest-cov | MIT | Tests and coverage |
| httpx | BSD-3-Clause | API test client |
| Ruff | MIT | Lint and format |
| pre-commit | MIT | Local commit hooks |

## Tools, services and models

| Item | Used for |
|---|---|
| Docker, Docker Compose | Packaging, local stack, Docker twin |
| GitHub Actions | CI/CD |
| GitHub Container Registry | Published images |
| Docker build actions (setup-buildx, build-push, metadata, login, setup-qemu) | Image builds in CI/CD |
| actions/attest-build-provenance | Signed build provenance |
| Planned: Jaeger, OpenTelemetry SDK | Tracing in the Docker twin |
| Planned: Pumba, Toxiproxy | Fault injection in the Docker twin |
| Planned: Docker Model Runner and a local open-weight model | Explanation text |
| Planned: Cytoscape.js | Graph visualisation in the UI |
| Planned: scikit-learn | Link-prediction model and evaluation |
| Planned: oasdiff | OpenAPI breaking-change detection for the PR check |
| Planned: Model Context Protocol Python SDK | MCP server for AI agents |
| Planned: Testcontainers for Python | Docker twin integration tests |
| Planned: Helm, kind | Kubernetes packaging and CI smoke test |
| Planned: Docker Scout or Trivy | Image vulnerability scanning |
| Planned: MkDocs Material | Documentation site |

## AI assistance

Claude Code (Anthropic) was used for dataset analysis, the rule-engine prototype, project
scaffolding, CI/CD configuration and documentation drafts. The team reviews all generated code
and is responsible for it.

## Reused code

None yet. Any code copied or adapted from another project will be listed here with its source and
license.
