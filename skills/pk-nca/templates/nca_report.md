# NCA report: [DATA NEEDED: study or analyte identifier]

## Scope

- Analyte and matrix: [DATA NEEDED: analyte, matrix]
- Dose, route, units: [DATA NEEDED: dose unit, concentration unit, time unit]
- Region assumed: US FDA with ICH [state any other assumption]

## Method

- AUC: linear-up log-down trapezoidal; AUCinf = AUClast + Clast / lambda_z
- Terminal phase: best adjusted R-squared, minimum 3 points, Cmax excluded
- BLQ rule: [default | zero | drop | half-lloq] with LLOQ [DATA NEEDED: LLOQ]
- Engine: `pharmaskills stats nca` (deterministic), results in `nca_results.csv`

## Results

| Subject | Route | Dose | Cmax | Tmax | AUClast | AUCinf | t1/2 | CL or CL/F | Vz or Vz/F |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [copy rows from nca_results.csv] | | | | | | | | | |

## Summary statistics

[Copy n, geometric mean, geometric CV percent, mean, SD, median from the tool output.]

## Flags and limitations

[One bullet per flag in nca_results.csv with subject and consequence.]

## Provenance

- Skill: pk-nca
- Inputs: [list files]
- Verification: [engine exit code, re-run identical]
