# NCA methods used by `pharmaskills stats nca`

Written for this project; summarises standard noncompartmental practice. Verify against the
current guidance before relying on it.

## Parameters

| Parameter | Definition in this tool |
| --- | --- |
| Cmax, Tmax | Highest observed concentration and its time |
| AUClast | Linear-up log-down trapezoidal area from time 0 to the last quantifiable time |
| lambda_z | Terminal slope from log-linear regression: best adjusted R-squared over the last n points (n of at least 3, Cmax excluded); a larger set is preferred when R-squared is within 1e-4 |
| t1/2 | ln 2 divided by lambda_z |
| AUCinf | AUClast plus Clast (observed) divided by lambda_z |
| CL or CL/F | Dose divided by AUCinf (CL/F for oral dosing) |
| Vz or Vz/F | Dose divided by (lambda_z times AUCinf) |
| AUC extrapolated percent | 100 times (AUCinf minus AUClast) divided by AUCinf; above 20 percent flags AUCinf as unreliable |

## BLQ rules

| Rule | Treatment |
| --- | --- |
| `default` | BLQ before the first quantifiable value is 0; BLQ after it is dropped |
| `zero` | all BLQ values are 0 |
| `drop` | all BLQ values are dropped |
| `half-lloq` | BLQ values are LLOQ divided by 2 |

The rule must be stated in the report. The tool prints the rule text in `method.blq_rule_text`.

## Flags to explain

- `lambda_z not estimable (fewer than 3 terminal points)`: AUCinf, t1/2, CL and Vz are missing
  for that subject; report them as not estimable, never as estimates.
- `AUC extrapolated more than 20 percent: AUCinf unreliable`: report AUClast as primary and
  qualify AUCinf-based parameters.

## Source

- R `datasets::Theoph` (Boeckmann, Sheiner and Beal, NONMEM Users Guide Part V, 1994): the
  example profile is subject 1, dose 320 mg (4.02 mg/kg x 79.6 kg), oral theophylline.
- Gibaldi M, Perrier D. Pharmacokinetics, 2nd edition, 1982: trapezoidal AUC and terminal
  phase extrapolation.
