> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# NCA report: sparse profiles (synthetic)

## Scope

- Two synthetic subjects, 100 dose units given intravenously. Units are not supplied.
  [DATA NEEDED: dose, concentration and time units]
- No LLOQ supplied. [DATA NEEDED: LLOQ]
- Region assumed: US FDA with ICH.

## Method

Linear-up log-down AUC; lambda_z by best adjusted R-squared with at least 3 points; BLQ rule
default. Engine: `pharmaskills stats nca`.

## Results

| Subject | Cmax | Tmax | AUClast | AUCinf | t1/2 | CL | Vz |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 8.0 | 1.0 | 27.97 | 32.53 | 2.639 | 3.074 | 11.70 |
| B | 7.0 | 1.0 | 3.75 | not estimable | not estimable | not estimable | not estimable |

## Flags and limitations

- Subject B: lambda_z not estimable (fewer than 3 terminal points). AUCinf, half-life, CL and
  Vz are not estimable and are reported as such; no value was imputed.
- Subject B has only three samples (up to 1 h), so AUClast covers a short interval and is not
  comparable with subject A.
- Summary statistics for AUCinf, t1/2 and CL use n of 1; do not interpret them as a group.
- [DATA NEEDED: later samples for subject B, or confirmation that sampling stopped]

## Provenance

- Skill: pk-nca 0.3.0
- Model: drafting agent
- Inputs: fixtures/two_subjects_sparse.csv
- Verification: `pharmaskills stats nca` exit 0; flags read from the JSON report
