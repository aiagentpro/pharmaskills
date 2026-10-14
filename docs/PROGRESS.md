# Progress

| Epic | Status | Gate | Tag |
| --- | --- | --- | --- |
| E1 Foundations and quality framework | done | passed: 110+ tests, 96% coverage, wheel install test | v0.1.0 |
| E2 SDTM flagship | done | passed: 270+ tests, 94% coverage; PSK-001 and PSK-002: 0 errors, 100% record match with gold spec, byte-identical rebuild, under 2 s | v0.2.0 |
| E3 Tools, connectors, MCP | done | passed: 671 tests, 95% coverage; tool accuracy 100% of 7 reference calculations; 89 MCP tools; every command has --json and --help | v0.3.0 |
| E4 Tier 1 skills | done | passed: 753 tests, 96% coverage; 24 skills (23 new + sdtm-mapper), 127/127 eval cases replay at 100%; lint, dash and licence guards clean | v0.4.0 |
| E5 Tier 2 skills and safety suite | not started | | |
| E6 Hardening, distribution, docs, launch | not started | | |

## Next

E5 Tier 2 skills (12), rubrics and the adversarial safety suite.

## Known gaps

E4 additions (verify before relying on them):
- Citations flagged "verify" in skill references: FDA 2005 MRSD (Table 1 and steps), EMA FIH 2017, EMA BE CPMP/EWP/QWP/1401/98 Rev. 1, ICH E9(R1) subsections, ICH E9 3.3.2 and 3.5, ICH Q6A, Q6B and Q1E section numbers, ADaMIG 1.3 section 3.2, Define-XML chapters.
- `docs check-icf` models 14 elements (50.25(a)(1) to (8), (b)(1) to (6)); 50.25(b)(7) to (9) and (c) are checked by reading.
- `cdash.yaml` core designations and codelist choices are a working subset to confirm against the CDASHIG.
- `signal-detection`: openFDA 2x2 query has no date-range option.
- `adam`: ADSL and ADAE only; ADaM Define-XML and ADaM conformance (CORE) are not produced.
- Open Targets safety and tissue-expression views are not exposed by the connector, so `target-dossier` marks those risks `[DATA NEEDED]`.
- M4 structure treats Modules 3 to 5 as required, so a Module 2 only document needs the cross-reference index; a `scope` filter is a possible enhancement.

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
