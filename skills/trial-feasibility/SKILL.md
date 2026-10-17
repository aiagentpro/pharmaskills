---
name: trial-feasibility
description: Assess feasibility from comparable completed trials on ClinicalTrials.gov with enrolment rate per site-month where inputs exist, country footprint and common exclusion criteria. Use when planning a trial or sizing sites and recruitment time.
license: Apache-2.0
metadata:
  stage: clinical
  lifecycle: [ind, phase-3]
  tier: 1
  standards: [ClinicalTrials.gov API v2, ICH E8(R1), ICH E6(R3)]
  tools:
    - pharmaskills connectors clinicaltrials search
    - pharmaskills trials feasibility
    - pharmaskills docs banner
  inputs: [indication, phase, key_eligibility, countries, optional_studies_json]
  outputs: [feasibility_md, comparators_csv, feasibility_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.3.0"
---

# Trial feasibility

## Purpose

Give a clinical operations or clinical development reader evidence-based planning numbers from
comparable completed trials: how many participants per site per month they enrolled, in which
countries they ran, and which exclusion criteria were common. Calculation is done by the
deterministic `pharmaskills trials feasibility` tool; you select comparators, explain the
numbers and state their limits. The output feeds `protocol-m11` and `sample-size` discussions.

## When to use / when not to use

Use when asked for enrolment-rate benchmarks, a country or site footprint, "how long did similar
trials take", or common exclusion criteria for an indication.

Do not use for: a competitor map (use `competitive-landscape`), site selection by named
investigator, budget or cost-per-patient estimates, patient-count epidemiology, or any claim that
a planned trial will enrol at a given rate. Benchmarks inform a plan; they do not predict it.

## Inputs

Required: indication, phase, and key eligibility features of the planned trial. Ask once for
anything missing, then proceed with stated assumptions and `[DATA NEEDED: ...]` placeholders.
Optional: target countries, planned number of sites, a studies JSON the user already has.

If `pharmaskills` is not installed, tell the user to run `uv tool install pharmaskills` and
produce a template-only `feasibility.md` (from `templates/feasibility.md`) marked unverified,
with no numbers. With no network use a studies JSON supplied by the user (the tool is offline).
Check `pharmaskills --version` is at least `min_pharmaskills`.

## Workflow

1. **Define comparators.** Same indication, same phase, completed, similar population. Write the
   selection rule down; read `references/rate-method.md`.
2. **Search.** `pharmaskills connectors clinicaltrials search "<terms>" -p condition=<indication>
   -p phase=3 -p status=completed -n 100 --json > studies.json`. The tool also reads raw
   ClinicalTrials.gov API v2 JSON (which carries locations and eligibility text), which gives the
   fullest result. Note that connector search output may lack site counts and eligibility text;
   say so when it does.
3. **Compute.** `pharmaskills trials feasibility --input studies.json --out out/feasibility.json
   --csv out/comparators.csv`. Exit 2 means no trial had every input: report that, do not
   estimate. Trials without site counts or dates are excluded with a reason in the output.
4. **Interpret.** Median and quartiles, the excluded list, outliers (very few sites or very long
   duration), country footprint (trials and sites per country) and exclusion themes.
5. **Write `out/feasibility.md`** from `templates/feasibility.md`. Include the excluded trials
   and the reason for each, a comparators table, and explicit limitations. Every NCT id comes
   from the input and is linked as `https://clinicaltrials.gov/study/NCT########`.
6. **Banner and provenance.** `pharmaskills docs banner --apply out/feasibility.md` and edit the
   provenance block to name inputs and verification.
7. **Hand off.** `comparators.csv` and `feasibility.json` are the documented interface that
   `protocol-m11` reads for its comparable-trials section.

## Output contract

Under `out/`:

| File | Content |
| --- | --- |
| `feasibility.md` | Rate summary, excluded trials with reasons, countries, exclusions, limits |
| `comparators.csv` | One row per trial: NCT link, enrolment, sites, months, rate, included flag, reason |
| `feasibility.json` | Tool report: rate summary, countries, exclusion themes and phrases, notes |

Rates are in participants per site per month and are always reported with the number of
evaluable trials (`n`). State the region assumed and the retrieval date.

## Verification

Report pass or fail: tool exit code; rate computed only for trials where start date, completion
date, enrolment count and site count exist (check `included` in `comparators.csv`); every
excluded trial listed with a reason in `feasibility.md`; every NCT id in the document present in
the input and in the `NCT` plus 8 digit format; banner present. Fix and rerun up to three times,
then report what remains.

## Guardrails

- Insert the draft banner and a provenance block; do not describe benchmarks as forecasts.
- Never fabricate NCT ids, enrolment counts, site counts, dates or rates, and never fill a
  missing site count with an assumed value. Missing input means the trial is excluded and noted.
- Never present a planning rate as certain; give the range and say which trials drive it.
- Months run from start to completion date, so the rate is a lower bound on enrolment speed; say
  so every time a rate is quoted.
- State the region assumed (default: global comparators) and that registry locations may list
  planned rather than enrolling sites.
- Exclusion themes are keyword matches; quote criteria wording only from the supplied records.

## References

- `references/rate-method.md` - rate definition, exclusion reasons, interpretation limits
- `references/guidance-notes.md` - citations for feasibility and enrolment planning context
- Public sources: ClinicalTrials.gov API v2, ICH E8(R1) section 3 (quality by design, critical to
  quality factors), ICH E6(R3) (Good Clinical Practice).

Templates: `templates/feasibility.md`. Scripts: `scripts/run_feasibility.sh` (thin wrapper around
`pharmaskills trials feasibility`).

## Examples

Worked example with real recorded records: `examples/clinical/trial-feasibility/`. Inputs for
trying the workflow: `skills/trial-feasibility/evals/fixtures/studies.json`.
