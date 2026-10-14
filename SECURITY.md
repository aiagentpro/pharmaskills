# Security Policy

## Reporting a vulnerability

Use GitHub **private vulnerability reporting** on this repository (Security tab, "Report a vulnerability").
Do not open a public issue for security problems. A dedicated `security@<domain>` address will be added
once the owner sets one (PRD s22).

## Scope and design guarantees

- No code execution from inputs. The mapping `expr` language is parsed and interpreted, never `eval`.
- XML is parsed with entity resolution and network access disabled.
- Path traversal outside the project directory is rejected (CLI and MCP server).
- Secrets are read only from environment variables and never logged.
- No telemetry. Logs contain paths and counts, not record values, at default verbosity.

## Out of scope

PharmaSkills is not validated GxP software (see `DISCLAIMER.md`).
