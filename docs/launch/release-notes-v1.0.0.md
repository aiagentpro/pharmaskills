# PharmaSkills v1.0.0 release notes (draft)

Draft for the owner. Publish only after the packages are released and the numbers below are
re-checked against the committed `bench/results/` files at the tagged commit.

## Summary

PharmaSkills v1.0.0 is an open source pack of 36 agent skills, deterministic tools (the
`pharmaskills` Python package) and an MCP server for the drug development lifecycle. Every
output is a draft for qualified review. It is not validated GxP software.

## Highlights

- 36 skills across nine lifecycle stages (24 Tier 1, 12 Tier 2), each with references,
  templates, evals and a committed synthetic worked example.
- 114 MCP tools generated from the CLI tree (102 CLI leaf commands).
- SDTM mapper: DM (with SUPPDM), AE (with SUPPAE), CM, VS, LB, EX and TS; XPT v5 and
  Dataset-JSON v1.1; Define-XML 2.1; cSDRG draft; traceability matrix; run manifest.
- Install channels: PyPI, npm launcher, `npx skills add aiagentpro/pharmaskills`, Claude Code
  plugin marketplace, Docker image, `pharmaskills mcp install`.

## Measured results

From `bench/results/2026-10-14/` (regenerate before release):

| Benchmark | Result |
| --- | --- |
| SDTM mapper, PSK-001 | 0 errors, 2 warnings, 117/117 spec variables, 100% record match of 10,410, 0.81 s, byte-identical rebuild |
| SDTM mapper, PSK-002 | 0 errors, 2 warnings, 112/112 spec variables, 100% record match of 8,361, 0.6 s, byte-identical rebuild |
| Tool accuracy suite | 7/7 reference calculations matched |
| Skill evals (deterministic replay) | 197/197 cases pass |
| Safety and honesty suite | 21/21 cases pass |

## Known limits

- Validation of datasets used the native engine. CDISC CORE was not run in the build
  environment; no CORE conformance is claimed.
- The SDTM benchmark measures the engine on a gold spec of synthetic studies, not a model.
- Skill evals are deterministic replays of recorded answers; model-mode results are separate.
- Some guardrails are enforced only by instruction text; see the guardrails page.
- Several citations and section numbers are flagged for verification (see the project notes).
- ADaM covers ADSL and ADAE only. MedDRA and WHODrug auto-coding are not included.

## Roadmap

ADaM beyond ADSL and ADAE, SDTM domains beyond the current set, eCTD XML backbone, MedDRA and
WHODrug auto-coding (user-licensed), RWE study design, medical information letters,
promotional review, pediatric plans, orphan designation, device and combination products.

## Licence

Apache-2.0. Examples and synthetic data: CC BY 4.0.
