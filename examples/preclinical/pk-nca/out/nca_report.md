> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# NCA report: theophylline, subject 1 (R datasets::Theoph)

## Scope

- Analyte: theophylline, single oral dose of 320 mg (4.02 mg/kg x 79.6 kg), one subject.
- Units assumed from the R `Theoph` documentation: dose mg, concentration mg/L, time h.
  [DATA NEEDED: confirm units if this profile is replaced by study data]
- LLOQ: not supplied and no BLQ values are present. [DATA NEEDED: LLOQ for a real assay]
- Region assumed: US FDA with ICH.

## Method

- AUC: linear-up log-down trapezoidal; AUCinf = AUClast + Clast / lambda_z.
- Terminal phase: best adjusted R-squared, minimum 3 points, Cmax excluded.
- BLQ rule: default (BLQ before the first quantifiable value is 0, later BLQ dropped); no BLQ
  values occurred, so the rule had no effect.
- Engine: `pharmaskills stats nca` (deterministic); full results in `nca_results.csv`.

## Results

| Subject | Route | Dose | Cmax | Tmax | AUClast | AUCinf | t1/2 | CL/F | Vz/F |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | oral | 320 | 10.5 | 1.12 | 147.2 | 214.9 | 14.30 | 1.489 | 30.73 |

Terminal phase: lambda_z 0.04846 per h from 3 points (9.05, 12.12 and 24.37 h), adjusted
R-squared 0.9999995. Tlast is 24.37 h with Clast 3.28.

## Summary statistics

n is 1, so dispersion statistics are not available (geometric CV percent and SD are `n/a`).
Cmax 10.5, AUClast 147.2, AUCinf 214.9, t1/2 14.30 and CL/F 1.489 equal the single-subject
values.

## Flags and limitations

- AUC extrapolated 31.5 percent of AUCinf (above the 20 percent threshold): AUCinf, t1/2, CL/F
  and Vz/F are unreliable for this profile; AUClast is the primary exposure measure.
- Only three points define the terminal phase and the sampling stops at 24.37 h, so the
  half-life is poorly supported by design.
- One subject: no between-subject variability can be estimated.

## Provenance

- Skill: pk-nca 0.3.0
- Model: drafting agent
- Inputs: fixtures/theoph_subject1.csv
- Verification: `pharmaskills stats nca` exit 0; table values copied from nca_results.csv
