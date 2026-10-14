# PharmaSkills

**Pharma skills for AI agents.**

The skills pack that teaches your AI agent the drug development lifecycle: protocols, CDISC, CSRs, safety, CMC and regulatory, with every output checked against the standard it claims.

!!! warning "Status: pre-release"
    PharmaSkills is under construction toward v1.0.0 and has **not been published** to PyPI, npm
    or GHCR yet. Install from a clone of the repository until the owner publishes it. Everything
    it produces is a **draft** for qualified review. It is not validated GxP software. See the
    [disclaimer](https://github.com/aiagentpro/pharmaskills/blob/main/DISCLAIMER.md) and
    [Guardrails and validation](guardrails-validation.md).

## What it is

- **36 skills** across nine lifecycle stages. Each is a self-contained `SKILL.md` with
  references, templates and evaluation cases. See the [catalogue](skills/index.md).
- **Deterministic tools** (the `pharmaskills` Python package, 102 CLI commands) that skills call
  for anything that must be exact: controlled terminology, dataset validation, document
  structure checks, PK calculations, sample size, disproportionality statistics.
  See the [CLI reference](reference/cli.md).
- **An MCP server** exposing 114 of those tools to any MCP client.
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
