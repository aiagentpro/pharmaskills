---
name: ib-writer
description: Draft an investigator's brochure and its reference safety information from nonclinical, clinical and CMC summaries, with a required-section check and frequency-labelled candidate ADRs. Draft for qualified review; never invents data.
license: Apache-2.0
metadata:
  stage: regulatory
  lifecycle: [ind, phase-3]
  tier: 2
  standards: [ICH E6(R3) investigator's brochure content, ICH E2F, EU CTR Annex]
  tools:
    - pharmaskills docs check-structure --standard ib
    - pharmaskills docs build
    - pharmaskills docs banner
  inputs: [nonclinical_summaries, clinical_summaries, clinical_ae_tables, cmc_summary, program_facts]
  outputs: [ib_docx, ib_md, rsi_json, ib_gaps_csv, structure_report_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.4.0"
---

# Investigator's brochure writer

## Purpose

Turn the sponsor's nonclinical, clinical and CMC summaries into a first draft investigator's
brochure (IB): every content section in the order of the IB content list, a reference safety
information (RSI) section that lists candidate adverse drug reactions (ADRs) with frequency, and
a gap list of what the sources did not supply. The output is a draft for the sponsor's medical
writer, safety physician and regulatory lead. It does not replace their review or the sponsor's
reporting obligations.

## When to use / when not to use

Use for a first IB edition or a draft annual update from supplied summaries and tables.

Do not use to decide expectedness of an individual case (use `icsr-e2b`), to write a clinical
study report (use `csr-e3`), or to produce the label (use `label-writer`). Do not use to finalise
the RSI: causality and the list of ADRs belong to the safety physician.

## Inputs

Required: nonclinical summaries (pharmacology, pharmacokinetics, toxicology), clinical summaries
and adverse event tables with denominators, and a CMC summary. Optional: previous IB edition,
program facts (product, indication, region).

Ask once for anything missing, then proceed with stated assumptions and
`[DATA NEEDED: ...]` placeholders. Never invent values, study ids, frequencies or citations.

State the region assumed (default: US IND use with ICH content; say so, and note where an EU
clinical trial submission would differ).

If the `pharmaskills` package is not installed, say `uv tool install pharmaskills`, draft from
the template and mark the structure check as not run.

## Workflow

1. **Inventory the sources.** List each input file and which IB section it feeds.
2. **Start from `templates/ib-outline.md`.** Keep the project section numbers 1 to 11 so
   `pharmaskills docs check-structure --standard ib` can match headings.
3. **Draft sections 4 to 9** from the sources only. Quote numbers exactly and cite the source
   file in `[Source: <file>]`. Missing data become `[DATA NEEDED: ...]`.
4. **Build the RSI** (section 10, `references/rsi-conventions.md`): terms, n/N, percent,
   placebo comparator, frequency category (very common at 10 percent or more, common at 1 to
   under 10 percent). Terms without a causality assessment are labelled candidates.
   Write the same table to `rsi.json` (`templates/rsi.schema.yaml`).
5. **Write `ib_gaps.csv`** (section, gap, severity, needed_from).
6. **Build and check.** `pharmaskills docs build ib_src.md --out ib.docx --skill ib-writer`
   (inserts the draft banner and a provenance block), then
   `pharmaskills docs check-structure ib.docx --standard ib --out structure_report.json`.

## Output contract

| File | Content |
| --- | --- |
| `ib.docx` and `ib.md` | IB sections 1 to 11, draft banner first, provenance block last |
| `rsi.json` | Candidate ADR table with n, denominator, percent, frequency category |
| `ib_gaps.csv` | Missing data by section with severity |
| `structure_report.json` | Output of the structure check |

Every number is traceable to a supplied file. The RSI states the denominator and the safety
population, and says that causality is pending when it is.

## Verification

Run and report: `docs check-structure --standard ib` (0 missing required sections expected,
report the count present), the draft banner present in `ib.docx`, and that each RSI percent
equals n/N to one decimal (recompute two by hand and state it). If the structure tool is not
available, list the 11 sections and mark each present or missing by eye and say it was manual.

## Guardrails

- Insert the draft banner in every generated document (`pharmaskills docs banner --apply`).
- Never fabricate data, numbers, citations, PMIDs, NCT ids or frequencies; use
  `[DATA NEEDED: ...]`.
- Never drop or soften a safety finding to improve readability; the IB must be balanced.
- Do not call an event an ADR without a causality assessment from the sponsor; label candidates.
- Do not code to MedDRA without a licensed dictionary; keep verbatim study terms and say so.
- State the region assumed and cite guidance by identifier and section.

## References

- `references/ib-content.md` - the IB content list in project numbering and what each section needs
- `references/rsi-conventions.md` - RSI listing, frequency categories, small-database caveats
- Public sources: ICH E6(R3) Good Clinical Practice (IB content), ICH E2F (RSI use in DSUR),
  EU Clinical Trials Regulation 536/2014 and its RSI guidance (EMA).

Template: `templates/ib-outline.md`. Schema: `templates/rsi.schema.yaml`. Script:
`scripts/check_ib.sh`.

## Examples

Worked example from synthetic summaries: `examples/regulatory/ib-writer/`. Fixtures:
`skills/ib-writer/evals/fixtures/`.
