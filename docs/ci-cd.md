# CI/CD

```mermaid
flowchart LR
  PR["Pull request or<br/>branch push"] --> CI
  MAIN["Push to main"] --> CD
  TAG["Tag v*.*.*"] --> CD

  subgraph CI["CI workflow"]
    L["Ruff lint + format"]
    T["pytest 3.11 / 3.12<br/>+ coverage"]
    C["Docker build<br/>+ Compose healthcheck<br/>+ endpoint smoke test"]
    L --> C
    T --> C
  end

  subgraph CD["CD workflow"]
    CICALL["Full CI (reused)"] --> IMG["Multi-arch image<br/>amd64 + arm64<br/>SBOM + provenance"]
    IMG --> GHCR[("ghcr.io")]
    IMG --> REL["GitHub Release<br/>(tags only)"]
  end
```

## CI ([ci.yml](../.github/workflows/ci.yml))

Runs on every pull request and every push to a branch other than `main`. Also callable by other
workflows.

| Job | Fails when |
|---|---|
| Lint & format | `ruff check` finds a problem or code is not `ruff format`-clean |
| Tests (3.11, 3.12) | Any test fails. Test results and coverage are uploaded as artifacts |
| Container build & smoke test | The image does not build, the container healthcheck does not pass within 60 s, or `/health` or `/ready` does not return 200 |

## CD ([cd.yml](../.github/workflows/cd.yml))

Runs on pushes to `main` and on version tags. It always runs the full CI first; nothing is
published if CI fails.

| Trigger | Image tags pushed to `ghcr.io/<owner>/<repo>` | Release |
|---|---|---|
| Push to `main` | `main`, `sha-<short>` | none |
| Tag `v1.2.3` | `1.2.3`, `1.2`, `sha-<short>`, `latest` | GitHub Release with generated notes |

Each image is built for `linux/amd64` and `linux/arm64`, with an SBOM and maximum-detail build
provenance attached, plus a GitHub artifact attestation.

## Cutting a release

```bash
git tag v1.0.0
git push origin v1.0.0
```

## Running the published image

```bash
docker run --rm -p 8000:8000 ghcr.io/<owner>/<repo>:latest
```

## Recommended repository settings

After the repository is created on GitHub:

- Protect `main`: require a pull request and require the CI jobs to pass.
- If the repository is private, make the GHCR package visibility match.

## Hosted demo (Vercel)

https://precedent-black-omega.vercel.app is the Vercel project `precedent`, linked to this
repository: every push to `main` deploys to production, and other branches get preview URLs.
It runs `api/index.py` (web UI + API as one Python function) on the released workbook without
a database or models. `precedent preflight --url https://precedent-black-omega.vercel.app
--no-rewrite` checks it; the `deploy-vercel` job in `cd.yml` is an alternative that deploys from
Actions and runs that preflight, and stays skipped unless the Vercel secrets are set.
