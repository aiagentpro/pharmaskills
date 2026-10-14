> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Disproportionality screening: metformin and lactic acidosis (FAERS)

## Summary

In the openFDA FAERS extract, reports of the term LACTIC ACIDOSIS are reported disproportionately often with metformin compared with all other drugs in the database: PRR 72.896, ROR 76.218, IC 4.850. All three statistical screening criteria are met. This is a statistical screening flag from spontaneous reports. It is not evidence of causality and it does not give an incidence or risk. Compare the finding with the current approved labelling before treating it as a new signal.

## Question and data

- Drug: metformin (matched on generic, brand and substance name in openFDA).
- Event: LACTIC ACIDOSIS (MedDRA preferred term as indexed in FAERS; the term was supplied by the user and is not coded by this tool).
- Date range: the whole FAERS database as served by openFDA (data last updated 2026-07-30). Date-range filtering was not applied; [DATA NEEDED: date range if the user wants a restricted period].
- Source: openFDA drug/event endpoint, https://api.fda.gov/drug/event.json, retrieved 2026-10-14T15:04:25+00:00. Recorded response: `fixtures/openfda_2x2_metformin_lactic_acidosis.json`.
- Region assumed: US FAERS data, interpreted with EU GVP Module IX concepts.

## 2x2 table

| | Event | No event | Total |
| --- | --- | --- | --- |
| Metformin | a = 19399 | b = 419766 | 439165 |
| All other drugs | c = 12273 | d = 20241252 | 20253525 |

Total reports N = 20692690. No cell is zero, so no continuity correction was applied.

## Results (`pharmaskills stats disproportionality`)

| Measure | Value | 95 percent interval | Screening criterion |
| --- | --- | --- | --- |
| PRR | 72.896 | 71.280 to 74.547 | PRR at least 2, chi-square at least 4, a at least 3 (Evans 2001): met |
| Chi-square | 533855.022 | not applicable | Uncorrected; Yates-corrected 533826.515 |
| ROR | 76.218 | 74.499 to 77.977 | Lower limit above 1: met |
| IC (BCPNN) | 4.850 | IC025 4.826 to IC975 4.867 | IC025 above 0: met |

Expected count under independence is 672.181 reports against 19399 observed.

## Thresholds used

- Evans et al. 2001 (PRR): PRR at least 2, chi-square at least 4 and at least 3 cases.
- ROR: lower bound of the 95 percent CI above 1.
- IC (Bate 1998, Noren 2006 interval approximation): IC025 above 0.
- These are screening thresholds. EU GVP Module IX, section IX.B describes statistical methods as a part of signal detection and states that they need clinical review; CIOMS Working Group VIII addresses practical aspects of signal detection.

## Limitations

- FAERS data are spontaneous reports. They are unverified, may be duplicated or incomplete, and are subject to under-reporting and reporting bias.
- There is no denominator of exposed patients, so incidence and risk cannot be estimated. The PRR is not a relative risk.
- Confounding by indication, co-medication, age and sex is not controlled.
- The measures describe association in the database only. They do not establish causality.
- Reporting patterns change with notoriety and media attention, and for older products with literature and litigation.

## Recommended next steps

1. Check whether the event is listed in the current labelling (for example via DailyMed, `label-writer` comparison).
2. Review case narratives for temporality, dechallenge and alternative causes with a qualified safety physician.
3. Repeat the analysis stratified by age and sex and with a restricted time window if clinically relevant.

Outputs do not replace the user's regulatory reporting obligations and timelines (for example 15-day expedited reports). Signal evaluation and any decision belong to a qualified person.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
