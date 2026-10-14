# PharmaSkills

Pharma skills for AI agents.

The skills pack that teaches your AI agent the drug development lifecycle: protocols, CDISC, CSRs, safety, CMC and regulatory, with every output checked against the standard it claims.

> Status: under construction toward v1.0. See `_bmad-output/planning-artifacts/epics.md` for the plan and
> `docs/PROGRESS.md` for current state. Everything produced is a **draft** for qualified review. See `DISCLAIMER.md`.

## Quick start (development)

```bash
uv sync --extra dev
uv run pharmaskills doctor
uv run pharmaskills skills list
make check
```

Licence: Apache-2.0. Examples and synthetic data: CC BY 4.0.
