# Supported derivations in `pharmaskills adam` v1

Written for this project. It summarises what the engine does, not the CDISC standard text.
Scope: ADSL and ADAE only. ADTTE, ADLB, ADVS, ADEFF and every other BDS dataset are out of
scope; there is no baseline, visit windowing, imputation of treatment dates, multi-period
treatment, worsening-based emergence or time-to-event derivation in v1.

## ADSL (one row per DM subject)

| Variable | Rule | Spec keys |
| --- | --- | --- |
| TRT01P, TRT01PN | Lookup of ARMCD in `arms`; null when ARMCD is in `not_randomised_armcds` | `arms`, `not_randomised_armcds` |
| TRT01A, TRT01AN | Lookup of ACTARMCD in `arms` for subjects with exposure | `arms` |
| TRTSDT, TRTEDT | Min EXSTDTC and max EXENDTC over EX records with complete dates and EXDOSE at or above the threshold | `safety_min_dose` |
| TRTDURD | TRTEDT minus TRTSDT plus 1 | none |
| SAFFL | Y when the subject has at least one qualifying EX record, else N | `safety_min_dose` |
| ITTFL | Y when ARMCD is a randomised arm of the spec | `arms`, `not_randomised_armcds` |
| AGEGR1, AGEGR1N | First inclusive band containing AGE | `age_bands` |

Placebo exposure has EXDOSE 0, so the default threshold 0 (greater than or equal) counts it.
EX records with a partial start date or a missing dose do not count as exposure; report them.

## ADAE (one row per AE record, subject variables merged from ADSL)

| Variable | Rule |
| --- | --- |
| ASTDT, ASTDTF | AESTDTC as a date. Partial dates: `conservative` imputes the first dose date when it lies inside the partial period, else the first day; `earliest` the first day; `latest` the last day. Flag D (day) or M (month and day) |
| AENDT, AENDTF | AEENDTC as a date; partial dates per `partial_end`; null when ongoing |
| ASTDY, AENDY | Date minus TRTSDT, plus 1 when on or after TRTSDT (no day 0) |
| ADURN, ADURU | AENDT minus ASTDT plus 1 days |
| AESEVN | `ae.severity` map (MILD 1, MODERATE 2, SEVERE 3) |
| TRTEMFL | Y when TRTSDT <= ASTDT <= TRTEDT + `followup_days`; missing ASTDT follows `missing_start_is_emergent`; null when the subject was not treated |
| AOCCFL | Y on the first treatment-emergent record per subject by ASTDT then AESEQ |

## Assumptions to state every time

Follow-up window length, partial date rule, missing start rule, severity coding, safety
population definition and the region (US FDA with ICH by default). Each must be traceable to a
SAP section or flagged as an assumption.
