# Progress

| Epic | Status | Gate | Tag |
| --- | --- | --- | --- |
| E1 Foundations and quality framework | done | passed: 110+ tests, 96% coverage, wheel install test | v0.1.0 |
| E2 SDTM flagship | done | passed: 270+ tests, 94% coverage; PSK-001 and PSK-002: 0 errors, 100% record match with gold spec, byte-identical rebuild, under 2 s | v0.2.0 |
| E3 Tools, connectors, MCP | not started | | |
| E4 Tier 1 skills | not started | | |
| E5 Tier 2 skills and safety suite | not started | | |
| E6 Hardening, distribution, docs, launch | not started | | |

## Next

E3 deterministic tools, connectors and MCP server.

## Known gaps

- CDISC CORE could not be exercised live in the build environment (no rules cache or executable);
  its report parser is tested against the documented JSON shape. Native checks are used and
  labelled as such (decision D18). Run with `PHARMASKILLS_CORE_PATH` to use CORE.
- The official Define-XML 2.1 XSD is not vendored; structural validation is built in and XSD
  validation is optional via `--xsd`.
- Spec accuracy of 95 percent or higher for a model-written spec is verified with recorded model
  answers only; the deterministic skeleton alone scores much lower by design (measured in tests).
