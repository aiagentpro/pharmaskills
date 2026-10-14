> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# eCRF specification notes: PSK-201-DM2-01

## Scope and assumptions

- Source: the schedule of activities in `soa.csv` (protocol PSK-201-DM2-01, 7 visits, 15 procedures). Synthetic example.
- Standards: CDASH model and CDASHIG variable names from the project's authored metadata (version `authored-0.1`), controlled terminology from the committed subset `ct_subset.txt`. The metadata and the CT subset are working subsets: verify both against the CDASHIG and CT release your sponsor uses.
- Region assumed: not region specific. CDASH is a global collection standard.
- Field labels per form come from `fields/*.csv` (the draft eCRF field lists). They are inputs, not derived from the SoA.

## Forms per visit

Derived from the SoA by keyword. An X means at least one procedure of the form is scheduled at the visit.

| Form | SCR | BL | W2 | W4 | W8 | W12 | FU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AE adverse events | X | X | X | X | X | X | X |
| CM concomitant medications | X | X | X | X | X | X | X |
| DM demographics | X |  |  |  |  |  |  |
| EX exposure | | X | X | X | X | X | |
| LB laboratory | X | X | X | X | X | X | X |
| VS vital signs | X | X | X | X | X | X | X |

## Mapping results

| Form | Fields | Mapped | Unknown | CT values unresolved | Highly recommended variables not covered |
| --- | --- | --- | --- | --- | --- |
| AE | 9 | 9 | 0 | 0 | none |
| CM | 8 | 8 | 0 | 0 | none |
| DM | 4 | 4 | 0 | 0 | RACE, ETHNIC |
| EX | 7 | 7 | 0 | 0 | none |
| LB | 6 | 6 | 0 | 0 | none |
| VS | 6 | 6 | 0 | 0 | none |

The AE form maps to the CDASH AE variables AETERM, AESTDAT, AEENDAT, AEONGO, AESEV, AESER, AEREL, AEACN and AEOUT. Codelist ids resolved from the CT subset: AESEV (C66769), NY (C66742), ACN (C66767) and OUT (C66768); each value carries its term code in the workbook sheet `AE`.

## Items needing a person

- AEREL (causality) has no standard codelist assumed; the sponsor scale must be specified. [DATA NEEDED: sponsor causality scale]
- DM: RACE and ETHNIC are highly recommended but were not in the field list and their codelists are not in the CT subset. [DATA NEEDED: race and ethnicity collection fields per regional requirements]
- Six SoA procedures have no variable metadata in this tool and are listed on the sheet `Unmapped procedures`: informed consent, eligibility review, physical examination, 12-lead ECG, randomisation and hypoglycaemia diary review. Suggested domains (DS, IE, PE, EG) are hints only. [DATA NEEDED: CRF standards for these assessments]
- Dosing frequency (EXDOSFRQ) has no codelist checked here. [DATA NEEDED: frequency codelist from the CT release in use]

## Files

- `crf_spec.xlsx`: workbook with sheets About, Forms by visit, Unmapped procedures and one sheet per form.
- `crf_spec.json`: tool report from `pharmaskills cdash build-spec`.
- `cdash_ae.json`, `cdash_ae.csv`: AE form mapping from `pharmaskills cdash map`.
- `cdash_ae_unknown.json`: the same command on a field list with two unknown fields and one value outside the codelist.

## Provenance

- Skill: crf-cdash 0.3.0
- Model: Claude (drafting agent); text drafted for this worked example
- Date: 2026-10-14
- Inputs: fixtures/soa.csv, fixtures/fields/*.csv, fixtures/ct_subset.txt
- Verification: pharmaskills cdash build-spec exit 0 (0 unknown fields, 0 unresolved CT values); cdash map AE exit 0
