> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# ADSL and ADAE derivation notes for PSK-001

Region assumed: US FDA with ICH (ADaMIG 1.3, ADaM OCCDS 1.0 for ADAE). Source data: SDTM DM, EX
and AE datasets from the synthetic study PSK-001. Analysis definitions come from the SAP excerpt
in `fixtures/sap_excerpt.md` (sections 4 to 7). Scope is ADSL and ADAE only (v1); no other ADaM
dataset was produced.

## Results of `pharmaskills adam build`

| Item | Value |
| --- | --- |
| ADSL records (one per DM subject) | 138 |
| ADAE records (one per AE record) | 168 |
| Subjects with SAFFL = Y | 120 |
| Subjects with SAFFL = N | 18 |
| AE records with TRTEMFL = Y | 161 |
| AE records with a partial start date | 6 |
| AE records with a missing start date | 2 |

## Derivation decisions

- SAFFL is derived from exposure: Y when at least one EX record has a complete start date and a
  non-missing EXDOSE at or above the spec threshold of 0, so placebo records count (ADaMIG 1.3,
  section 3.2 on population flags; SAP section 4).
- TRT01P comes from ARMCD and TRT01A from ACTARMCD of treated subjects through the spec arm
  table. Screen failures keep a missing TRT01P and TRT01A (SAP section 5).
- TRTSDT and TRTEDT are the first exposure start and last exposure end per subject.
- TRTEMFL is Y when ASTDT is on or after TRTSDT and no later than TRTEDT plus 30 days (SAP
  section 6; ADaM OCCDS 1.0). The window length is the spec value `followup_days`.
- Partial AE start dates use the conservative rule: the first dose date is used when it falls in
  the partial month, so the event cannot be ruled out as treatment-emergent. ASTDTF carries D.
- Missing AE start dates are treated as treatment-emergent per the SAP; this is a spec option
  (`missing_start_is_emergent`) and a candidate for sensitivity analysis.

## Verification (`pharmaskills adam test`)

18 of 18 derivation checks passed: ADSL has one row per subject, SAFFL agrees with an
independent recomputation from EX, TRTEMFL agrees with an independent recomputation from AE and
EX, ADAE has one record per AE record, and the subject and record values in
`fixtures/expected_values.yaml` match.

## Open items for the statistical programmer

- [DATA NEEDED: SAP rule for events that worsen after TRTSDT but started before it; v1 does not
  derive worsening-based emergence.]
- [DATA NEEDED: CDISC CORE ADaM rule run on the datasets; not executed in this draft.]
- Define-XML for the ADaM datasets was not produced here; use the `define-xml` skill.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
