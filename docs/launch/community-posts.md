# Community posts (week 2)

Drafts per channel. Check each community's rules on self-promotion first, post as yourself, say
that you are the author, and answer questions in the thread. Use only the measured numbers
below (from `bench/results/2026-10-14/`): 36 skills; 2 synthetic studies with 0 validation
errors under the native engine; 100% record match against gold (10,410 and 8,361 records);
7/7 tool reference calculations; 197/197 deterministic eval replays; 21/21 safety cases.
Never claim CDISC CORE conformance, validation or regulatory acceptance.

## PHUSE and PharmaSUG community forums

Title: Open source agent skills for SDTM mapping, Define-XML and reviewer's guide drafts: seeking feedback

```text
I am the author of PharmaSkills, an Apache-2.0 pack of agent skills and deterministic tools
for clinical data work. The SDTM mapper has a model propose a mapping spec (a 14-operation YAML
DSL, never data), a deterministic engine build XPT v5 and Dataset-JSON, then validate, repair
the spec in a bounded loop, and write Define-XML 2.1, a cSDRG draft and a traceability matrix.

On two synthetic studies the engine produced 0 validation errors with native checks and matched
100% of gold records. CDISC CORE was not run in my environment; I make no CORE claim. It is
not validated software and does not replace programmer and QA review.

I would value feedback on: the DSL operations you would add, how a review queue should look in
your workflow, and which SDTM domains and ADaM datasets to prioritise.
https://github.com/aiagentpro/pharmaskills
```

## PharmaSkills community forums (GitHub Discussions)

Title: PharmaSkills v1.0.0: what is in it and what to ask for next

```text
v1.0.0 has 36 skills (24 with a deterministic tool, 12 template and rubric), 114 MCP tools and
the SDTM mapper. Please use Discussions for: skill requests (name the standard and the artefact),
de-identified, structure-only form layouts that would help the mapper generalise, and citation
corrections (several section numbers are flagged for verification in the docs).
```

## r/biotech

Title: I open sourced a set of AI agent skills for drug development documents and data standards

```text
Author here. It is a free, open source toolkit that helps AI agents draft CSR sections, protocol
structures, E2B cases, stability protocols and so on, and runs deterministic checks on the
output (required sections, number tracing, calculations). It is not validated GxP software and
everything is a draft for qualified review. No MedDRA or WHODrug is bundled. Benchmarks use
synthetic data and are in the repo with their caveats. Feedback welcome, especially on what is
missing for your function.
https://github.com/aiagentpro/pharmaskills
```

## r/bioinformatics

Title: Open source agent skills and an MCP server for CDISC, ICH and public pharma data sources

```text
Author here. 114 MCP tools wrap deterministic commands: controlled terminology lookup, SDTM
build and native conformance checks, Define-XML, NCA, sample size, disproportionality
statistics, and connectors for ClinicalTrials.gov, PubMed, openFDA, DailyMed, Open Targets,
UniProt and ChEMBL. Tool accuracy suite: 7/7 reference calculations matched (hand and analytic
references listed in docs/benchmarks). Python 3.12, Apache-2.0. Not clinical software.
https://github.com/aiagentpro/pharmaskills
```

## CDISC community

Title: Feedback request: agent-driven SDTM mapping with a deterministic engine and a review queue

```text
I built an open source SDTM mapper where a model proposes a mapping spec and a deterministic
engine builds and validates the datasets. It supports DM, AE, CM, VS, LB, EX and TS, writes
Define-XML 2.1 and a cSDRG draft, and uses CDISC CT from a CT package file. Validation currently
uses native checks; CORE integration is wired through PHARMASKILLS_CORE_PATH but was not run in
my environment, so I make no CORE claim. I would appreciate pointers on interpretation errors in
the native rules and the cSDRG structure. https://github.com/aiagentpro/pharmaskills
```

## Chinese developer channels (V2EX, Juejin, WeChat developer groups)

Use the translated README (`README.zh-CN.md`) as the landing page.

Title: 开源：面向 AI 智能体的药物研发技能包（SDTM、CSR、药物警戒、CMC）

```text
我开源了 PharmaSkills：36 个面向 AI 智能体的技能，加上确定性工具和 MCP 服务器，覆盖药物研发全生命周期，
支持 Claude Code、Codex、Cursor、Gemini CLI 和 OpenCode。核心特点是每份输出都会被确定性检查并报告通过或失败。
在两个合成研究上，SDTM 映射器在原生检查下为 0 个验证错误，记录与金标准 100% 匹配，每个研究耗时不到 1 秒。
说明：未运行 CDISC CORE，因此不声称符合 CORE；输出均为草稿，须由合格人员审核，不是经过验证的 GxP 软件。
仓库：https://github.com/aiagentpro/pharmaskills
```
