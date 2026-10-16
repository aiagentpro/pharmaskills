# Security Policy

## Reporting a vulnerability

Use GitHub **private vulnerability reporting** on this repository (Security tab, "Report a vulnerability").
Do not open a public issue for security problems. Reports are handled privately and acknowledged
through the same channel.

Direct link: <https://github.com/aiagentpro/pharmaskills/security/advisories/new>

## Supported versions

Security fixes are made on the latest release on PyPI. Upgrade with `uv tool upgrade pharmaskills`
or `pipx upgrade pharmaskills`.

## Official channels

PharmaSkills is published only from these places. A package, fork or site that uses the name
anywhere else is not the official project and is not reviewed by its maintainers.

- Source: <https://github.com/aiagentpro/pharmaskills>
- Python package: <https://pypi.org/project/pharmaskills/>
- Documentation: <https://aiagentpro.github.io/pharmaskills/>

The npm package `pharmaskills` is not published yet; anything under that name before an
announced release here is not ours. Report a lookalike package or impersonating fork through the
private reporting channel above.

## Maintainers

- [@aiagentpro](https://github.com/aiagentpro)

The same private channel takes Code of Conduct reports.

## Scope and design guarantees

- No code execution from inputs. The mapping `expr` language is parsed and interpreted, never `eval`.
- XML is parsed with entity resolution and network access disabled.
- Path traversal outside the project directory is rejected (CLI and MCP server).
- Secrets are read only from environment variables and never logged.
- No telemetry. Logs contain paths and counts, not record values, at default verbosity.

## Out of scope

PharmaSkills is not validated GxP software (see `DISCLAIMER.md`).
