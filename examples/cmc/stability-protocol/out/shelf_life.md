> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Shelf-life estimate: Testamide 20 mg tablets, assay

## Summary

The assay data from three batches (0 to 18 months at 30 C / 75 % RH) support a proposed shelf life of 22.7 months if batches are not pooled, with the worst batch governing. The estimate extrapolates beyond the 18 months of observed data, which is allowed only if the ICH Q1E conditions for extrapolation are justified. A shelf life of 18 months is the figure fully covered by real-time data. The supplied data are synthetic.

## Method

- Tool: `pharmaskills stats shelf-life stability_assay.csv --criterion 95 --direction decreasing` (ICH Q1E, one-sided 95 percent confidence bound on the regression line, lower acceptance criterion 95.0 percent of label claim).
- Poolability tested at the 0.25 level (ICH Q1E): slopes are not poolable (F = 11.865, p = 0.0014) and intercepts are not poolable (F = 96.155, p < 0.0001). The recommended scenario is therefore separate lines per batch, with the worst batch governing.
- Real-time data period: 18 months. Extrapolation limit: at most twice the data period and at most 12 months beyond it, which is 30 months here.

## Results

| Scenario | Crossing (months) | Proposed shelf life (months) |
| --- | --- | --- |
| Pooled | 25.08 | 25 |
| Common slope | 24.33 | 24.3 |
| Separate batches (recommended) | 22.73 | 22.7 |

Crossing by batch line: A 27.85 months, B 22.73 months, C 31.93 months.

## Assessment

- The recommended estimate of 22.7 months lies within the extrapolation limit of 30 months and beyond the 18 months of data (status: extrapolated).
- Extrapolation needs supporting justification under ICH Q1E: no significant change at accelerated conditions, little variability, and a supporting degradation mechanism. Accelerated data were not supplied: [DATA NEEDED: 6-month accelerated data at 40 C / 75 % RH].
- Proposed claim for the submission: [DATA NEEDED: decision of the quality unit]; a conservative option is 18 months with a commitment to confirm 24 months from ongoing data.

## Independent check

A separate least-squares fit of all points with a one-sided 95 percent bound crosses 95.0 at 25.08 months, matching the pooled scenario.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
