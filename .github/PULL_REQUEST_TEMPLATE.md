<!-- Pull requests target `dev`, not `main`. -->

## What and why

<!-- One to three sentences. Link the issue: Closes #123 -->

## How it was verified

<!-- Commands you ran and what they showed. For a skill: eval cases and the worked example. -->

## Checklist

- [ ] Targets `dev`
- [ ] Tests added or updated; for a bug, the failing test came first
- [ ] `make check` passes (lint, types, skill lint, dash check, licence guard, tests)
- [ ] Synthetic data only: no real patient data, confidential data or licensed dictionary content
- [ ] No em or en dashes (`make dash`)
- [ ] `CHANGELOG.md` updated under `[Unreleased]`
- [ ] I have signed the [CLA](../CLA.md)
