# Changelog

All notable changes are recorded here. Format: Keep a Changelog. Versioning: Semantic Versioning;
skills and tools share the version number.

## [Unreleased]

### Added
- Logo, light and dark wordmarks and a 1280x640 social preview (`docs/assets/`); the docs site uses the logo and favicon. [E7.S1]
- Plugin manifests for Codex (`.codex-plugin/`), Cursor (`.cursor-plugin/`) and Gemini CLI (`gemini-extension.json` with the pinned MCP server and `GEMINI.md`), all version-synced by tests. [E7.S1]
- `CITATION.cff`, `AGENTS.md`, GitHub issue forms with a synthetic-data check, a pull request template, Dependabot for uv and GitHub Actions, and a `docs` workflow that deploys the site from `main`. [E7.S1]

### Changed
- README opens with the logo, tagline, badges, a "Works with" row and a measured numbers strip; the Japanese and Chinese READMEs and the docs home page now state that the package is on PyPI and show `uvx pharmaskills setup`. [E7.S1]
- PyPI, npm and Claude plugin descriptions, keywords, classifiers and project URLs broadened for search. [E7.S1]
- `SECURITY.md` names the maintainers and supported versions; `CODEOWNERS` names the repository owner. [E7.S1]

### Removed
- The launch kit and owner checklist are no longer published in the repository or docs site. [E7.S1]

## [0.6.2] - 2026-10-16

### Fixed
- Declare `pandas` as a dependency. `pyreadstat` needs it to read XPT, and it was only installed on Python 3.12 (through `cdisc-rules-engine`), so 0.6.0 and 0.6.1 could not read SAS datasets on Python 3.11 and 3.13. [E6]
- `adam build`: `adam_spec.xlsx` is byte-identical across rebuilds (openpyxl reset its modified time on every save). [E6]
- `docs detect-pii`: report paths use `/` on every operating system. [E6]
- The source distribution no longer bundles internal planning and build tooling folders. [E6]

### Changed
- CI runs green on Linux, macOS and Windows with Python 3.11, 3.12 and 3.13. [E6]

## [0.6.1] - 2026-10-15

### Added
- `pharmaskills setup`: one command that installs the tool on PATH, the skills and the MCP server for each agent found, then runs doctor. [E6]

### Changed
- README and install docs state that 0.6.0 is on PyPI. [E6]

## [0.6.0] - 2026-10-14

### Added
- Distribution: skills bundled in the wheel, `skills install|uninstall|check-version`, npm launcher package (staged by `scripts/build_npm_package.py`), Dockerfile, release workflow, version-sync tests; docs site, three READMEs, launch kit; sidecar manifests for every report, `bench evals|compare|safety`, committed baselines. [E6]
- 12 Tier 2 skills (planning, regulatory writing, safety documents, quality), rubrics, `contains_text` eval check, adversarial safety and honesty suite with `docs/GUARDRAILS.md`; tools `reg required-studies`, `protocol check-risk-register`, `protocol check-tlf-shells`, `skills route`, `docs check-citations`, `docs official-host`, `quality check-capa`, `quality part11-checklist`. [E5]
- 23 Tier 1 skills (discovery, preclinical, clinical, clinical data, regulatory, safety, CMC, medical and access) with evals, fixtures and worked examples; tools `lit`, `trials`, `protocol`, `cdash`, `adam`; `docs build`; one-heading-one-section structure matching. [E4]
- Tools: stats (sample size, NCA, HED, disproportionality, shelf life, ICER, budget impact), CMC (Q3A/B, Q3C, Q3D, Q1A), chemistry profile with dual-use guard, E2B(R3) builder and validator, document checks (structure, number tracing, ICF, readability, PII), IND checklist and CTD map, SEND validation, public connectors, MCP server and installer. [E3]
- SDTM flagship: controlled terminology, 14-operation mapping engine, XPT v5 and Dataset-JSON
  writers, native conformance checks and CORE runner, review gate, repair loop, Define-XML 2.1,
  cSDRG draft, traceability, benchmark, synthetic studies PSK-001 and PSK-002, `sdtm-mapper`
  skill. [E2]
- Repository foundations, legal files, CLI skeleton, quality framework (skill lint, eval harness,
  standards schema, banner, manifest and history primitives, licence and dash guards). [E1]
