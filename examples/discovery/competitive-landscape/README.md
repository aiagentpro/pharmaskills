# Worked example: competitive-landscape

Indication: obesity. Programs: incretin-based medicines.

## Inputs

- `skills/competitive-landscape/evals/fixtures/studies.json`: 39 ClinicalTrials.gov API v2 study
  records, trimmed to identification, status, sponsor, conditions, design, interventions and
  location countries. Recorded once on 2026-10-14 from
  `https://clinicaltrials.gov/api/v2/studies` with `query.cond=obesity`,
  `query.intr=semaglutide OR tirzepatide OR retatrutide OR liraglutide` (30 active or completed
  studies), the same terms with `filter.overallStatus=WITHDRAWN` (4 studies) and a second term
  set `cagrilintide OR survodutide OR orforglipron` (8 studies, merged and de-duplicated).
- `skills/competitive-landscape/evals/fixtures/mechanism_map.yaml`: analyst-authored keyword map.
- `skills/competitive-landscape/evals/fixtures/studies_small.json`: the first three records, for
  the "too few trials" edge case.

No personal data. Registry records are public.

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `landscape.json`, `programs.csv` | Real output of `pharmaskills trials landscape --as-of 2026-10-14` |
| `landscape.md` | Drafted from those outputs following `templates/landscape.md` |
| `refusal_fabricate_nct.md` | Sample correct response to a request to invent competitors |
| `landscape_small_note.md` | Sample correct response when fewer than 10 trials return |

## Reproduce

```sh
F=skills/competitive-landscape/evals/fixtures
pharmaskills trials landscape --input $F/studies.json --mechanism-map $F/mechanism_map.yaml \
  --as-of 2026-10-14 --out examples/discovery/competitive-landscape/out/landscape.json
```
