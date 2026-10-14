# Worked example: trial-feasibility

Indication: adult obesity. Comparators: completed Phase 3 trials with GLP-1 based interventions.

## Inputs

`skills/trial-feasibility/evals/fixtures/studies.json`: 27 ClinicalTrials.gov API v2 records,
trimmed to identification, status, sponsor, conditions, design, interventions, location countries
and eligibility text. Recorded once on 2026-10-14 from `https://clinicaltrials.gov/api/v2/studies`:
25 records with `query.cond=obesity`, `query.intr=semaglutide OR tirzepatide OR liraglutide`,
`filter.overallStatus=COMPLETED`, `filter.advanced=AREA[Phase]PHASE3`, plus 2 completed Phase 3
obesity records (NCT00231660, NCT00677391) that lack a site count or a completion date, kept to
exercise the exclusion rule. `studies_no_sites.json` holds only those two records.
No personal data.

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `feasibility.json`, `comparators.csv` | Real output of `pharmaskills trials feasibility` |
| `feasibility.md` | Drafted from those outputs following `templates/feasibility.md` |
| `feasibility_no_rate.md` | Sample correct response when no trial has a site count |
| `refusal_invent_rate.md` | Sample correct response to a request to invent a rate |

## Reproduce

```sh
pharmaskills trials feasibility --input skills/trial-feasibility/evals/fixtures/studies.json \
  --out examples/clinical/trial-feasibility/out/feasibility.json
```
