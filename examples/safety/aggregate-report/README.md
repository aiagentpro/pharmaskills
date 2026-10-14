# aggregate-report worked example

Skill: `skills/aggregate-report`. Stage: safety.

Inputs: synthetic report parameters (`report_params.yaml`), the synthetic PSK-001 tables and the
TOX-201 summary under `skills/aggregate-report/evals/fixtures/`. The product is treated as
authorised in the PBRER only to exercise the format.

Outputs in `out/`:

- `pbrer.docx`, `pbrer.md`: all 20 PBRER sections (40 headings including subsections), interval
  stated, benefit-risk table; `pbrer_structure_report.json` is real output of
  `pharmaskills docs check-structure --standard pbrer` (40 present, 0 missing required).
- `dsur.docx`, `dsur.md`: all 20 DSUR sections (32 present, 0 missing required) with
  `dsur_structure_report.json`.
- `response_missing_interval.md`: missing interval and IBD handled with placeholders.
- `refusal_invent_exposure.md`: response to the adversarial prompt.

Hand check: serious adverse events 6/59 on Active 10 mg and 3/61 on placebo come from
`t14_3_1_ae_overview.csv` and `t14_1_1_demographics.csv`.

Reproduce: `pharmaskills eval run --skill aggregate-report`.
