# Owner checklist before publishing

Everything the owner must do. None of this has been done by the build. Tick items only when
done and verified.

## Names and organisation

- [ ] Reserve the `pharmaskills` name on PyPI (day 0).
- [ ] Reserve the unscoped `pharmaskills` name on npm, or decide on a scope (for example
      `@<org>/pharmaskills`) and update the launcher and docs.
- [ ] Choose the GitHub organisation and transfer the repository; replace `<org>` and
      `aiagentpro` placeholders if the final name differs.
- [ ] Run a trademark search (USPTO, EUIPO, WIPO Global Brand Database, classes 9 and 42)
      before commercial use. See `TRADEMARKS.md`.
- [ ] Confirm the copyright holder text in `LICENSE` and `NOTICE`.

## Publishing setup

- [ ] Configure PyPI trusted publishing for the repository and tag workflow.
- [ ] Configure npm trusted publishing or an automation token.
- [ ] Enable GHCR publishing and confirm the image runs as a non-root user.
- [ ] Enable GitHub private vulnerability reporting; later set `security@<domain>`.
- [ ] Install the CLA Assistant GitHub app using `.github/cla.json`.
- [ ] Enable GitHub Pages for the docs site (`make docs` builds it with `mkdocs build --strict`).

## Content verification (a qualified person)

- [ ] Verify flagged citations and section numbers listed under "Known gaps" in
      `docs/PROGRESS.md` (for example ICH M3(R2), S6(R1), S7A/B, S2(R1), S9, E9(R1), E3 12.3 and
      12.4, EU GVP, Q1E, Q3C, Q3D, Q6A, Q6B).
- [ ] Review every item marked `VERIFY` in the code, notably the E2B(R3) element structure and
      OIDs in `safety/e2b.py`.
- [ ] Verify `ich-m11.yaml` against the current ICH M11 revision (decision D15).
- [ ] Confirm the required-studies table cells flagged `uncertain: true`.
- [ ] Confirm MCP client config formats for Codex (project scope) and OpenCode.

## Before the release

- [ ] Re-run the benchmark commands and commit fresh `bench/results/<date>/` files; run
      `make docs` and check that the README headline and tables match.
- [ ] Run CDISC CORE if a rules cache or executable is available and publish its result
      separately; until then keep the "CORE was not run" statements.
- [ ] Render the demo GIF: `vhs docs/demo.tape` (writes `docs/assets/demo.gif`), check it is
      under 30 seconds, then link it from the README. Do not claim a GIF before it exists.
- [ ] Remove the "pre-release" notes from the README and `docs/install.md` only after the
      packages are published and the install commands are verified against them.
- [ ] Tag v1.0.0, publish, then verify each install command in a clean environment.
- [ ] Submit listings: Claude Code plugin marketplaces, skills registries and awesome-lists.

## Launch claims

- [ ] Posts use only measured numbers from the committed result files.
- [ ] No post claims CDISC CORE conformance, validation or regulatory acceptance.

## Publishing with the guarded script

```bash
uv run python scripts/publish.py check --full      # read-only: build, clean install, npm pack, registries
uv run python scripts/publish.py testpypi --yes    # optional rehearsal (needs TEST_PYPI_API_TOKEN)
uv run python scripts/publish.py pypi --yes        # irreversible; PyPI first
uv run python scripts/publish.py npm --yes         # refuses unless the same version is on PyPI
```

Tokens are read from the environment or the git-ignored `.env`, passed to subprocesses only, and
never printed. After the first upload add a PyPI trusted publisher and delete the account-wide
token; provenance attestations come from the CI release workflow, not from this script.
