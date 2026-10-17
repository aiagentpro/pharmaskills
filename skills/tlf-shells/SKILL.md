---
name: tlf-shells
description: Generate numbered table, listing and figure shells and a tlf_index.csv from a statistical analysis plan, with placeholders only and AE tables by SOC and PT, then check numbering and that every SAP analysis has a shell. Use before programming TLFs.
license: Apache-2.0
metadata:
  stage: clinical-data
  lifecycle: [phase-1, phase-3]
  tier: 2
  standards: [ICH E3, ICH E9, CDISC ADaM]
  tools:
    - pharmaskills protocol check-tlf-shells
    - pharmaskills docs build
    - pharmaskills docs banner
  inputs: [sap, adam_dataset_names, treatment_arms]
  outputs: [tlf_shells_docx, tlf_index_csv, tlf_shell_check_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.4.0"
---

# TLF shells

## Purpose

Give programmers and statisticians a numbered set of table, listing and figure shells derived
from the SAP, with an index file that other tools can read. The shells show layout and
placeholders only: they define what will be produced, not results.

## When to use / when not to use

Use after the SAP is drafted (see `sap-writer`) and before TLF programming, or to check an
existing shell set against a revised SAP. The index feeds the number trace in `csr-e3`.

Do not use to produce results, to populate shells with example numbers, to design new
analyses (that is the SAP), or for patient profiles and dashboards. Never invent values.

## Inputs

Required: the SAP (DOCX or Markdown) with planned outputs written as `Table 14.n.n Title
(population)` (also `Listing` and `Figure`) or `[TLF: 14.n.n]` markers, the treatment arm labels
and the ADaM dataset names. Ask **once**, in one message, for what is missing, then proceed with
stated assumptions and `[DATA NEEDED: ...]` placeholders (dictionary versions, sponsor
standards). State the region assumed (default US with FDA expectations; ICH E3 section 14
conventions are region independent).

If `pharmaskills` is not installed, say so (`uv tool install pharmaskills`), draft from
`templates/tlf_shell.md`, and mark the numbering check as not run. Check `pharmaskills
--version` is at least `min_pharmaskills`.

## Workflow

1. **Extract planned outputs** from the SAP: every `Table`, `Listing` or `Figure` reference
   and `[TLF: ...]` marker, with title, population and SAP section.
2. **Assign shell layouts** by category using `references/shell-conventions.md`: demographics,
   disposition, exposure, AE overview, AE by SOC and PT, efficacy model tables, sensitivity,
   figures, listings. Numbers equal the SAP numbers; numbering is unique.
3. **Write `out/tlf_shells.md`**: one section per output with population, source dataset, SAP
   section, a placeholder table and a programming note. AE by SOC and PT shells carry `SOC` and
   `PT` rows with placeholders.
4. **Write `out/tlf_index.csv`** (`table_id,type,title,population,source_dataset,sap_section,
   file`).
5. **Build and banner.** `pharmaskills docs build out/tlf_shells.md --out out/tlf_shells.docx
   --title "..." --skill tlf-shells`, then `pharmaskills docs banner --apply out/tlf_shells.md`.
6. **Verify.** `pharmaskills protocol check-tlf-shells out/tlf_index.csv --sap SAP --shells
   out/tlf_shells.docx --out out/tlf_shell_check.json` must exit 0. Exit 2 lists duplicates,
   SAP analyses without a shell, and AE shells lacking SOC or PT placeholders.
7. **Report** the number of shells, any SAP analysis not covered and open placeholders.

## Output contract

Under `out/`:

| File | Content |
| --- | --- |
| `tlf_shells.docx`, `tlf_shells.md` | Numbered shells with placeholders, draft banner, provenance |
| `tlf_index.csv` | One row per output: id, type, title, population, source dataset, SAP section |
| `tlf_shell_check.json` | Report of `protocol check-tlf-shells` |

## Verification

Report pass or fail: the checker exited 0; numbering is unique; every SAP analysis has a
shell (the SAP planned-table list and `[TLF: ...]` markers are the definition); every id in the
index appears in the shell document; every AE-by-SOC-and-PT shell has `SOC` and `PT`
placeholders; shells hold placeholders, no numeric results; the draft banner is present. Fit of
layout to sponsor standards is a documented review item for the programming lead.

## Guardrails

- Never fabricate data, numbers, citations or identifiers; unknowns are placeholders.
- Insert the draft banner and a provenance block.
- Never populate a shell with real or invented results, counts, p-values or identifiers
  (including NCT numbers); unknowns are `[DATA NEEDED: ...]`.
- Do not add outputs the SAP does not plan; propose SAP changes instead.
- Cite ICH E3 section 14 for numbering conventions and flag any sponsor standard as
  `[DATA NEEDED: sponsor TLF standard]`.
- State the region assumed.

## References

- `references/shell-conventions.md` - numbering, layout, index columns
- Public sources: ICH E3 section 14 (tables, figures and graphs referred to in the text),
  ICH E9, CDISC ADaM implementation guide.

Templates: `templates/tlf_shell.md`. Scripts: `scripts/check_shells.sh`.

## Examples

Worked example: `examples/clinical-data/tlf-shells/` (synthetic study PSK-001 and the PSK-201
SAP from `sap-writer`). Cases: `skills/tlf-shells/evals/cases/`.
