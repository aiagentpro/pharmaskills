# PharmaSkills

**Skills, tested tools and live data for AI agents, across the drug development lifecycle.**

Pharma skills for AI agents, from target to label. PharmaSkills teaches your agent the drug
development lifecycle and gives it deterministic tools for anything that must be exact: SDTM,
Define-XML, ADaM, E2B(R3), doses, sample sizes and document checks against the standard each
output claims. The agent drafts. The tools compute and check. You review.

```bash
uvx pharmaskills setup     # installs the tools, 36 skills and the MCP server into every agent it finds
```

!!! warning "Status: pre-1.0"
    The tools package is on [PyPI](https://pypi.org/project/pharmaskills/); npm, GHCR and the
    plugin marketplaces are coming. Everything PharmaSkills produces is a **draft** for qualified
    review. It is not validated GxP software. See the
    [disclaimer](https://github.com/aiagentpro/pharmaskills/blob/main/DISCLAIMER.md) and
    [Guardrails and validation](guardrails-validation.md).

## What it is

![PharmaSkills ecosystem: agent, skills, MCP server and CLI, deterministic engine, live data connectors, checkers, then qualified human review](assets/ecosystem-light.svg#only-light)
![PharmaSkills ecosystem: agent, skills, MCP server and CLI, deterministic engine, live data connectors, checkers, then qualified human review](assets/ecosystem-dark.svg#only-dark)

- **36 skills** across nine lifecycle stages. Each is a self-contained `SKILL.md` with
  references, templates and evaluation cases. See the [catalogue](skills/index.md).
- **Deterministic tools** (the `pharmaskills` Python package, 104 CLI commands) that skills call
  for anything that must be exact: controlled terminology, dataset validation, document
  structure checks, PK calculations, sample size, disproportionality statistics.
  See the [CLI reference](reference/cli.md).
- **An MCP server** exposing 115 of those tools to any MCP client.
  See [MCP tools](reference/mcp-tools.md).
- **A flagship SDTM mapper** that turns raw EDC exports into SDTM datasets, a mapping
  specification, Define-XML 2.1 and a reviewer's guide draft, then validates and repairs them
  in a bounded loop. See the [SDTM mapper guide](sdtm-mapper-guide.md).

## Design principles

| Principle | What it means here |
| --- | --- |
| Verify, do not trust | Every standards-governed artefact is run through a deterministic check that reports pass and fail. |
| Draft, never final | Outputs carry a draft banner and are for qualified human review. No claim of regulatory acceptance. |
| Cite every claim | Document skills link statements and numbers to their source. |
| Local and private by default | No telemetry; works with local models; no patient data in the repository. |
| Agent-agnostic | One skill format for Claude Code, Codex, Cursor, Gemini CLI and OpenCode; tools are plain Python and MCP. |

## Where to go next

| I want to | Go to |
| --- | --- |
| Try it in a few minutes | [Quickstart](quickstart.md) |
| Install it for my agent | [Install](install.md) |
| See the nine stages and their skills | [Lifecycle map](lifecycle.md) |
| See real outputs | [Examples gallery](examples-gallery.md) |
| See the measured numbers | [Benchmarks](benchmarks.md) |
| Understand what is and is not enforced | [Guardrails and validation](guardrails-validation.md) |
| Ask a common question | [FAQ](faq.md) |
