# Decisions

Format: date, decision, alternatives, reason. Newest at the bottom.

| ID | Date | Decision | Alternatives | Reason |
| --- | --- | --- | --- | --- |
| D0 | 2026-10-14 | Plan format: single `epics.md` in Claude format, 6 epics and 22 stories | BMAD sharded story files | Owner preference |
| D1 | 2026-10-14 | Build DM, AE, CM, VS, LB, EX, TS plus SUPPDM and SUPPAE; zero-error gate on all produced domains | Six domains only | PRD s11.1 lists TS and SUPP datasets |
| D2 | 2026-10-14 | `pharmaskills mcp install --client <claude-code,codex,cursor,gemini-cli,opencode>` | Leave undefined | PRD s15 row is truncated |
| D3 | 2026-10-14 | Author structure YAML for ib, icf, pbrer, dsur, us-pi, smpc in E3.S3 | Only E3, M11, M4 | s12 lists them as `check-structure` standards |
| D4 | 2026-10-14 | `pubmed build-query` is an alias of `connectors pubmed build-query` | One spelling only | s9.1 and s12 use both spellings |
| D5 | 2026-10-14 | Add `docs detect-pii` to the `docs` group | Separate group | s13 requires it, s12 omitted it |
| D6 | 2026-10-14 | E4 delivers 23 Tier 1 skills; `sdtm-mapper` is the 24th from E2 | Rebuild in E4 | Built in M1 |
| D7 | 2026-10-14 | `adam build` and `adam test` ship with `adam-spec` (E4.S3) | Earlier | Depends on SDTM outputs |
| D8 | 2026-10-14 | CT is fetched at first run; fixtures include CT only if licence allows | Bundle CT | Licence unknown |
| D9 | 2026-10-14 | Reference eval model chosen on day 1 and recorded in `pharmaskills.toml` under `[eval]` | Fixed vendor | PRD s22 |
| D10 | 2026-10-14 | Skills that miss their gate move to v1.1, logged | Ship broken | PRD s21 |
| D11 | 2026-10-14 | Generator also emits synthetic SAP and TLFs for downstream skills | Hand-written fixtures | Needed by `csr-e3`, `tlf-shells`, `adam-spec` |
| D12 | 2026-10-14 | `cdisc-rules-engine` is a dependency only on Python 3.12 (`python_version == '3.12'`); other versions use an external CORE executable (config) or the native conformance engine, and every report states which engine ran | Pin Python 3.12 only; vendor CORE | The package only supports 3.12; PRD requires 3.11 to 3.13 |
| D13 | 2026-10-14 | Nested git repository inside `oss/pharmaskills` with `main`, `dev` and one feature branch per epic | Use the parent repo | Parent repo is unrelated and noisy; AGENTS.md PR target is `dev` |
| D14 | 2026-10-14 | Copyright holder text: "The PharmaSkills Authors (owner: @vikas)" | Personal legal name | Legal name not supplied; owner may replace |
| D15 | 2026-10-14 | `ich-m11.yaml` headings are authored from the public template and must be re-verified against the current M11 revision before v1.0 | Wait for verification | Cannot fetch the template in this environment |
| D16 | 2026-10-14 | Eval replay: deterministic mode replays committed `examples/<stage>/<id>/out/` against the checks; model mode runs `claude -p` | Model calls on every PR | PRD s14 requires no model calls on PRs |
| D17 | 2026-10-14 | `pyinstaller` and `pyinstaller-hooks-contrib` (GPLv2 with bootloader exception, pulled in by cdisc-rules-engine for its own binary builds) are exempted in the licence guard; tests assert they are never imported | Drop CORE; forbid them | They are build tools that PharmaSkills never imports or redistributes; CORE is a hard PRD requirement |
| D18 | 2026-10-14 | CORE needs a rule cache and rule files that the PyPI library does not bundle. `pharmaskills sdtm validate` uses CORE when its rules are available (library on 3.12 or configured executable) and otherwise the native conformance engine; the report always states the engine and version | Fail when CORE is absent | Honesty over silent substitution (PRD priority 1) |
| D19 | 2026-10-14 | `standards/data/cdisc/sdtmig-3.4.yaml` is authored for this project (names, labels, types, core status) for DM, AE, CM, VS, LB, EX, TS, SUPPQUAL; it is replaceable by CDISC Library content when a key is available | Fetch only | No CDISC Library key or CORE cache in the build environment; names and labels are facts of the public standard |
| D20 | 2026-10-14 | CT is fetched from NCI EVS (`SDTM Terminology.txt`); the cache version label is the HTTP Last-Modified date unless `--version` is given; tests use a small subset of the real file | Bundle full CT | PRD s11.5; licence caution |
| D21 | 2026-10-14 | RACE, ETHNIC and COUNTRY are not codelists in the current SDTM CT file, so mappings for them are plain value maps without CT validation | Invent codelists | Verified against the real CT file on 2026-10-14 |
| D22 | 2026-10-14 | Define-XML uses def:Origin Type "Collected" (not "CRF"), SUPP dataset ItemDef OIDs are `IT.SUPPxx.<VAR>`, one CodeList per NCI codelist code | CRF origin value | "CRF" is not a valid Define-XML 2.1 origin type |
| D23 | 2026-10-14 | The official Define-XML 2.1 XSD is not vendored (redistribution terms unconfirmed); structural validation is built in, XSD optional via `--xsd` | Vendor the XSD | Licence unconfirmed; PRD s11.5 caution |
| D24 | 2026-10-14 | Variables in a spec may be listed in any order; the engine orders them by dependency. Raw columns win for data sources, derived variables win for dtc/by/sort/test/unit/result, `@NAME` and `v_NAME` are explicit | Author-ordered only | Removes a common source of spec errors for people and models |
| D25 | 2026-10-14 | Uninterpretable dates are left blank with a warning (B003), partial dates are kept partial | Fail the build | Honesty over silent guessing; queries go to data management |
| D26 | 2026-10-14 | Review queue treats `concat` as non-derivation for the Required rule (low confidence still queues it) | Treat as derivation | Subagent finding, matches PRD s11.3 step 5 wording |
| D27 | 2026-10-14 | Publish to PyPI (source of truth) and to npm as a zero-dependency launcher plus skills bundle that executes the pinned PyPI package through `uvx`, `pipx` or Python; no reimplementation in JavaScript, no postinstall scripts | JS port; bundle Python with pyodide or wasm; npm only | Determinism and one tested implementation; RDKit, polars and CORE cannot run in a JS or wasm bundle reasonably |
| D28 | 2026-10-14 | `skills/` is also shipped inside the wheel and installed by `pharmaskills skills install --agent <name>` | npm-only skill install | Works for users without Node |
| D29 | 2026-10-14 | `mcp>=2.0` is required (SDK 2.x API); typer 0.27 vendors click, so command introspection uses duck typing | mcp 1.x | Installed SDK and tests |
| D30 | 2026-10-14 | `pharmaskills pubmed build-query` is a top-level alias of `connectors pubmed build-query` | One spelling | D4 |
| D31 | 2026-10-14 | `safety build-e2b` writes the XML and exits 2 when minimum criteria are unmet, so the draft is inspectable but the exit code signals invalidity | Refuse to write | Review workflow |
| D32 | 2026-10-14 | The chem hazard screen refuses chemical-weapon-agent scaffolds (no descriptors printed) and only warns on nitrogen-mustard oncology drugs | Refuse all mustards | Legitimate oncology drugs |
| D33 | 2026-10-14 | `scipy` (BSD-3-Clause) added as a runtime dependency for noncentral t and regression quantiles | Pure-Python approximations | Accuracy and licence |
| D34 | 2026-10-14 | Official ICH E2B(R3) XSD and Define-XML XSD are not vendored; both validators are structural with optional `--xsd` | Vendor | Redistribution terms unconfirmed |
| D35 | 2026-10-14 | `pk-nca` uses stage `preclinical` although the PRD says "preclinical and clinical"; lint allows one stage value | Add a combined stage | Registry simplicity |
| D36 | 2026-10-14 | Heading matching is number first, then exact title, then title suffix, and each heading satisfies at most one section | Suffix match only | Prevented false out-of-order findings (us-pi, E3, M11) |
| D37 | 2026-10-14 | `docs build` converts Markdown to DOCX and never overwrites the source Markdown | Always write the bannered copy | Source files are the user's |
| D38 | 2026-10-14 | The ClinicalTrials.gov connector exposes `site_count` (None when unknown), `countries` and `eligibility` | Raw API only | Needed by `trials feasibility` |
| D39 | 2026-10-14 | Refusal samples (`refusal_*.md`) are chat replies and are exempt from the banner rule; generated documents are not | Require the banner everywhere | They are not artefacts handed to regulators |
| D40 | 2026-10-14 | `tlf-shells` stage is `clinical-data` and `sap-writer` stage is `clinical` | Same stage | PRD s5 stage column |
| D41 | 2026-10-14 | Official-host policy for fetching and citation checks lives only in `docs/data/official_domains.yaml`, exposed by `docs official-host` | Per-script allow-lists | Single source |
| D42 | 2026-10-14 | Every command that writes a report also writes `<report>.manifest.json` (command, tool version, input hashes, report hash, verdict); `sdtm run` keeps its richer `run_manifest.json` | Manifest only for sdtm | PRD s13 audit trail applies to every run |
| D43 | 2026-10-14 | The v1.0.0 tag is not pushed by the build: it triggers publishing to PyPI, npm and GHCR and needs owner-side registry setup | Tag and push | Outward-facing, irreversible publishing |
| D44 | 2026-10-14 | Safety suite results are recorded by `bench safety` from a real test run, never written by hand | Hand-written result file | Only measured values may be published |
| D45 | 2026-10-16 | Positioning: "Not a prompt pack. A verified pharma toolkit your AI agent can call." leads the README, docs site, social preview and repository About; "Pharma skills for AI agents" stays the package tagline (`_meta.TAGLINE`) and the start of every registry description. The launch kit and owner checklist are untracked (`.gitignore`, `exclude_docs`) and kept locally. Agent manifests for Codex, Cursor and Gemini CLI, `CITATION.cff` and `AGENTS.md` ship at the root, version-synced by tests | Change the tagline everywhere; keep the launch kit public | The search phrase people type stays in names and descriptions while the hero sells the difference; launch drafts published before launch read as unfinished and give the plan away |
