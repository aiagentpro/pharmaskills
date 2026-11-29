# Releasing

A release is one `vX.Y.Z` tag on `main`. The `release` workflow (`.github/workflows/release.yml`)
then runs:

| Job | What it does | Authentication |
|---|---|---|
| `verify` | Tag matches `_meta.VERSION`; lint, types, skill lint, dash check, tests | none |
| `pypi` | Builds, smoke-tests and uploads the wheel and sdist | PyPI trusted publishing, environment `pypi` |
| `npm` | Waits until PyPI serves the version, builds the launcher, publishes it with provenance; skips a version already on npm | npm trusted publishing, environment `npm-publish` |
| `docker` | Builds and pushes `ghcr.io/aiagentpro/pharmaskills` for amd64 and arm64 | `GITHUB_TOKEN` |
| `release` | Creates the GitHub Release from the CHANGELOG section | `GITHUB_TOKEN` |
| `mcp-registry` | Stable versions only: publishes `server.json` to the official MCP Registry after PyPI, npm and the image exist, then reads the listing back; skips a version already listed | GitHub OIDC, environment `mcp-registry` |

No PyPI, npm or MCP Registry token is stored in the repository (D62, D63).

## Cutting a release

1. Merge `dev` into `main` through a pull request, with the version bumped in
   `src/pharmaskills/_meta.py` and every synced manifest, and the CHANGELOG section dated.
2. Run `uv run python scripts/publish.py check` on `main`; the verdict must be READY.
3. Tag and push: `git tag -a vX.Y.Z -m "pharmaskills X.Y.Z" origin/main && git push origin vX.Y.Z`.
   Release tags are immutable (repository ruleset).

## Re-running part of a release

A tag cannot be moved, so a failed `npm`, `docker` or `release` job is fixed on `dev`, merged to
`main`, and re-run with **Actions, release, Run workflow** from `main` with the existing version
(for example `1.0.0`). A dispatch never uploads to PyPI, and `npm` skips a version that is
already published (D61, D62).

## One-time maintainer setup

### PyPI

On pypi.org, project `pharmaskills`, Publishing: add a GitHub trusted publisher with owner
`aiagentpro`, repository `pharmaskills`, workflow `release.yml`, environment `pypi`.

### npm

Trusted publishing can only be configured for a package that exists; `pharmaskills` was claimed
with a placeholder publish.

Run `sh scripts/npm-trust.sh` once, in an interactive terminal (npm waits there for the browser
two-factor approval). It logs in through the browser when needed, sets the trusted
publisher below and deprecates the `0.0.0-stage` placeholder; npm asks for two-factor
confirmation on each step. By hand, the same steps are:

1. On npmjs.com, package `pharmaskills`, Settings, Trusted publishing: add a GitHub Actions
   publisher with organization or user `aiagentpro`, repository `pharmaskills`, workflow
   `release.yml`, environment `npm-publish`.
2. In the same settings, set publishing access to require two-factor authentication and
   disallow tokens. Trusted publishing keeps working; tokens stop.
3. After the first real version is published, deprecate the placeholder so nobody installs it
   by version: `npm deprecate "pharmaskills@<1.0.0" "placeholder"`.

The environment `npm-publish` exists in the repository settings and allows only `main` and
`v*` tags to deploy to it.

### MCP Registry

The listing is `io.github.aiagentpro/pharmaskills` in the official MCP Registry
(registry.modelcontextprotocol.io), described by `server.json` at the repository root. Its
versions must match `_meta.VERSION` (tested). The `mcp-registry` job logs in with GitHub OIDC,
which proves the `io.github.aiagentpro` namespace, so there is no registry account or token.
The registry checks that each package names the server: the `mcp-name:` line in the README
(the PyPI description), `mcpName` in the npm `package.json` and the
`io.modelcontextprotocol.server.name` label on the image.

The environment `mcp-registry` exists in the repository settings and allows only `main` and
`v*` tags to deploy to it.

### Fallback

`scripts/publish.py pypi|npm --yes` publishes from a maintainer machine with a token or an
interactive login. Use it only when trusted publishing is unavailable; it produces no provenance.
