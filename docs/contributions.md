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
| Pydantic | MIT | Request models |
| openpyxl | MIT | Reading the dataset workbook |
| pytest, pytest-cov | MIT | Tests and coverage |
| httpx | BSD-3-Clause | API test client |
| Ruff | MIT | Lint and format |
| pre-commit | MIT | Local commit hooks |
| psycopg 3, psycopg-pool | LGPL-3.0 | PostgreSQL driver and connection pool |
| Playwright (dev only) | Apache 2.0 | Browser end-to-end tests |
| PyTorch, Transformers, SentencePiece, Accelerate (optional `ml` extra) | BSD / Apache 2.0 | Parser training and inference |
| MCP Python SDK (`mcp`) | MIT | MCP server for AI agents |
| PyJWT | MIT | Signed role tokens |

## Models (open weights, run locally)

| Model | License | Used for |
|---|---|---|
| google/flan-t5-base, flan-t5-small | Apache 2.0 | Fine-tuned question parser and act classifier (used) |
| Qwen3-4B (via Ollama) | Apache 2.0 | Training-template generation, record paraphrases for the act classifier, and the RAG baseline (used) |
| Vectara HHEM-2.1-open | Apache 2.0 | Sentence-level verification of rewrites (used; loaded without remote code) |
| Qwen3-4B (via Ollama) | Apache 2.0 | Plain-English rewriting (used) |
| Qwen3-Embedding-0.6B, BAAI bge-reranker-v2-m3 | Apache 2.0 | Hybrid retrieval (planned, not used) |

## Fonts (bundled with the web UI)

| Font | License | Source |
|---|---|---|
| Space Grotesk (Florian Karsten) | SIL OFL 1.1 | Fontsource variable; licence text in `src/precedent/web/fonts/` |
| Inter (Rasmus Andersson) | SIL OFL 1.1 | Fontsource variable; licence text in `src/precedent/web/fonts/` |
| JetBrains Mono (JetBrains) | SIL OFL 1.1 | Fontsource variable; licence text in `src/precedent/web/fonts/` |

## Tools and services

| Item | Used for |
|---|---|
| Docker, Docker Compose, NVIDIA container runtime | Packaging and local GPU stack |
| PostgreSQL 17, pgvector (`pgvector/pgvector:pg17` image) | Records, claims, vectors, row-level security |
| Ollama or Docker Model Runner (planned) | Local model serving |
| GitHub Actions, GitHub Container Registry | CI/CD and published images |

## AI assistance

Claude Code (Anthropic) was used for dataset analysis, architecture, implementation, tests,
CI/CD configuration and documentation. The developer reviews all generated work and is
responsible for it.

## Reused code

- Design pattern (rules + embeddings + NLI + T5-family models) from the developer's own earlier
  project, Ingredio (github.com/phoenixshubham07/Ingredio_ai). No code copied.
- PS-04 phase code by the same team, archived at tag `ps04-final`. Infrastructure files (CI/CD,
  Dockerfile) carried over.
