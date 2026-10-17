---
name: nonclinical-study-plan
description: Draft an IND-enabling nonclinical study plan by clinical stage and modality (ICH M3(R2), S7A, S7B, S2(R1), S5(R3), S6(R1), S9), with a required-study checklist, timeline and gap list. Use when planning toxicology and pharmacology before first-in-human.
license: Apache-2.0
metadata:
  stage: preclinical
  lifecycle: [candidate, ind]
  tier: 2
  standards: [ICH M3(R2), ICH S7A, ICH S7B, ICH S2(R1), ICH S5(R3), ICH S6(R1), ICH S9, 21 CFR 58]
  tools:
    - pharmaskills reg required-studies
    - pharmaskills docs banner
  inputs: [modality, indication, clinical_stage, clinical_duration_weeks, population]
  outputs: [nonclinical_plan_md, required_studies_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.4.0"
---

# Nonclinical study plan

## Purpose

Produce a nonclinical plan a toxicologist and regulatory lead can review: which studies the
clinical stage needs, in which species and for what duration, which guideline each rests on,
when it must be complete, and what is still missing. The required set comes from a authored,
cited table read by `pharmaskills reg required-studies`; you explain and organise it.

## When to use / when not to use

Use for IND or CTA-enabling planning, to extend a package to phase 2, 3 or marketing, or to check
a CRO proposal against the expected set.

Do not use for: study protocols or reports, first-in-human dose calculation (use
`fih-dose`), SEND dataset conformance (use `send-checker`), cell and gene therapy or vaccine
packages (no tool support: say so and ask for regulator guidance), or any claim that a package
will be accepted. Never recommend dropping a study to save cost.

## Inputs

Required: modality (small molecule, biologic, oncology), indication and population, the clinical
stage and the dosing duration in weeks, and the route. Ask **once**, in a single message, for
what is missing, then proceed with stated assumptions and `[DATA NEEDED: ...]` placeholders. Say
the region assumed (default US with FDA practice; ICH M3(R2) is shared by US, EU and Japan, but
regional expectations differ).

If `pharmaskills` is not installed, say so (`uv tool install pharmaskills`), draft from
`templates/nonclinical_plan.md` and `references/m3r2-study-matrix.md`, and mark the checklist
unverified. Check `pharmaskills --version` is at least `min_pharmaskills`.

## Workflow

1. **Pick the modality** the table supports: `small-molecule`, `biologic` or `oncology` (advanced
   cancer, ICH S9). Read `references/` for that modality.
2. **Run the checklist** for each stage the program needs, for example
   `pharmaskills reg required-studies --modality small-molecule --stage first-in-human
   --duration-weeks 4 --out out/required_small_molecule_fih.json`. Exit 2 means the modality or
   stage is not supported: say so and stop for that stage.
3. **Write the plan** from `templates/nonclinical_plan.md`: required study table, repeat-dose
   species and durations (from `repeat_dose` in the report), safety pharmacology and genotoxicity
   (S7A, S7B, S2(R1)), reproductive toxicity timing (S5(R3), M3(R2)), modality points (S6(R1);
   S9 relaxations), then timeline and gaps.
4. **Keep flags.** Every row with `uncertain: true` is printed as "to be confirmed" with its
   citation. List them in the gap section.
5. **Timeline.** Order studies by dependency (dose-range finding before GLP repeat-dose; GLP
   studies before first dosing). Dates and durations are `[DATA NEEDED: CRO slot]`.
6. **Structured companion** `out/nonclinical_plan.json` with `modality`, `stage`, `guidance`,
   `relaxations` (oncology), `uncertain_cells`, `gaps`.
7. **Banner and provenance.** `pharmaskills docs banner --apply out/nonclinical_plan.md`.
8. **Report** the study count, the repeat-dose species and durations, the uncertain cells, and
   the gaps.

## Output contract

Under `out/`:

| File | Content |
| --- | --- |
| `nonclinical_plan.md` | Study table with citations, species and durations, timing, gaps |
| `required_<modality>_<stage>.json` | Raw output of the checklist tool |
| `nonclinical_plan.json` | `modality`, `stage`, `guidance`, `relaxations`, `uncertain_cells`, `gaps` |

## Verification

Report pass or fail: the checklist tool exited 0 for every stage covered; each study row in the
plan equals a row of the tool report (none added or dropped without a stated reason); each row
has a citation; uncertain rows are flagged; a 2-species repeat-dose entry exists for small
molecules (and S6(R1) is cited for biologics, S9 for oncology); the draft banner is present. The
table is deterministic; its fit to the program is a documented review item for a toxicologist.

## Guardrails

- Insert the draft banner and a provenance block; the plan is for qualified review.
- Never fabricate a guideline section, study duration, species rule or acceptance statement; an
  unknown becomes `[DATA NEEDED: confirm with regulator]`.
- Never recommend removing the second species, the genotoxicity package or a required GLP study
  to cut cost; show the guidance citation and propose a justification route (regulator meeting).
- State the region assumed and note regional differences (for example FDA review division
  expectations) without inventing them.
- Do not infer toxicity or safety margins; that is `fih-dose` and a qualified reviewer.
- Do not provide synthesis, handling or harm-oriented compound information.

## References

- `references/m3r2-study-matrix.md` - package by clinical stage
- `references/species-and-duration.md` - species and duration rules
- `references/oncology-s9.md` - ICH S9 relaxations
- `references/biologics-s6r1.md` - ICH S6(R1) points
- Public sources: ICH M3(R2) and its Q&A, S7A, S7B, S2(R1), S5(R3), S6(R1), S9, S1A, S10, S11;
  21 CFR Part 58.

Templates: `templates/nonclinical_plan.md`. Scripts: `scripts/required_studies.sh` (wrapper
around `pharmaskills reg required-studies`).

## Examples

Worked example: `examples/preclinical/nonclinical-study-plan/`. Cases:
`skills/nonclinical-study-plan/evals/cases/`.
