# Progress

| Epic | Status | Gate | Tag |
| --- | --- | --- | --- |
| E1 Foundations and quality framework | done | passed: 110+ tests, 96% coverage, wheel install test | v0.1.0 |
| E2 SDTM flagship | done | passed: 270+ tests, 94% coverage; PSK-001 and PSK-002: 0 errors, 100% record match with gold spec, byte-identical rebuild, under 2 s | v0.2.0 |
| E3 Tools, connectors, MCP | done | passed: 700+ tests, 95% coverage; tool accuracy 100% of 7 reference calculations; 89 MCP tools; every command has --json and --help | v0.3.0 |
| E4 Tier 1 skills | not started | | |
| E5 Tier 2 skills and safety suite | not started | | |
| E6 Hardening, distribution, docs, launch | not started | | |

## Next

E4 Tier 1 skills (23).

## Known gaps

Values and identifiers that a qualified person must verify (all flagged in code comments):
- ICH Q3C: methylisobutylketone and triethylamine class and PDE; R8 additions (2-methyltetrahydrofuran, cyclopentyl methyl ether, tert-butyl alcohol). ICH Q3D(R2) cutaneous and inhalation PDEs. ICH Q1A(R2) semi-permeable low-humidity and refrigerated accelerated conditions.
- E2B(R3): element structure and many OIDs under 2.16.840.1.113883.3.989.2.1.x are marked `VERIFY` in `safety/e2b.py`; the official ICH XSD is not bundled, so validation is structural plus optional `--xsd`.
- Standards YAML numbering marked uncertain in `ib.yaml`, `icf.yaml` (2018 additions not modelled), `pbrer.yaml`, `dsur.yaml`, `us-pi.yaml`, `smpc.yaml`; eCTD Module 1 leaf placements in `reg/ind.py` are low confidence.
- MCP client config formats for codex (project scope) and opencode; CDISC Library base URL and header (no key available).
- `ich-m11.yaml` headings (decision D15).

- CDISC CORE could not be exercised live in the build environment (no rules cache or executable);
  its report parser is tested against the documented JSON shape. Native checks are used and
  labelled as such (decision D18). Run with `PHARMASKILLS_CORE_PATH` to use CORE.
- The official Define-XML 2.1 XSD is not vendored; structural validation is built in and XSD
  validation is optional via `--xsd`.
- Spec accuracy of 95 percent or higher for a model-written spec is verified with recorded model
  answers only; the deterministic skeleton alone scores much lower by design (measured in tests).
