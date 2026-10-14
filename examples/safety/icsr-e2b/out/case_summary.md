> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Case summary: PSK-EX-0001

## Case status

- Minimum criteria: valid case. All four criteria are met (reporter, patient, suspect product, adverse event); see `minimum_criteria.json`.
- Seriousness: serious. Criteria: death, hospitalisation (ICH E2A section II.B). The case is serious because the patient died on 2026-03-15; see `seriousness.json`.
- Expectedness against the supplied list of reactions (`label_listed.json`): acute liver failure is not listed; nausea is listed. This is a preliminary deterministic match and a reviewer confirms it against the reference safety information.
- Region assumed: ICH with EU GVP Module VI conventions. No other region was stated.

## Facts taken from the source

| Item | Value | Where in the source |
| --- | --- | --- |
| Reporter | Dr A. Example, physician, Germany | Email header and signature |
| Patient | initials B.K., female, 67 years | Paragraph 1 |
| Suspect product | Testamide 20 mg tablets, oral, once daily, started 2026-02-02, stopped 2026-03-09 | Paragraphs 1 and 2 |
| Concomitant | amlodipine 5 mg daily | Paragraph 1 |
| Event 1 | acute liver failure, onset 2026-03-09, fatal, hospitalised | Paragraph 2 |
| Event 2 | nausea, onset about 2026-02-20, recovered | Paragraph 2 |
| Test | ALT 1450 U/L on 2026-03-10 | Paragraph 2 |
| Reporter causality | possibly related to Testamide (as reported) | Paragraph 2 |

Batch number: [DATA NEEDED: batch number, not known to the reporter]. Autopsy: not performed per the reporter.

## MedDRA coding

No licensed MedDRA dictionary is configured (`meddra_configured` is false in `build_report.json`). All reaction terms are uncoded: "acute liver failure" and "nausea" are carried as verbatim terms with a null flavour and original text in `icsr.xml`. No LLT or PT term or code has been assigned. Coding is for the user's coder with their licensed release.

## Validation

- `pharmaskills safety minimum-criteria`: valid case, exit 0.
- `pharmaskills safety build-e2b`: wrote `icsr.xml`; structural validation passed with 0 errors and 0 warnings.
- `pharmaskills safety validate-e2b`: passed, 0 errors, 0 warnings. Engine: pharmaskills-e2b-structural. The official ICH XSD is not bundled and was not supplied, so XSD validation was skipped. Passing the structural validator does not prove conformance to the official schema or to regional business rules.

## Open questions and follow-up

- Confirm the batch number and the time to onset of liver injury relative to the first dose.
- Request discharge summary, other liver tests and hepatitis work-up from the reporter.
- Confirm whether the reporter consents to follow-up contact.

## Reporting obligations

Outputs do not replace the user's regulatory reporting obligations and timelines (for example 15-day expedited reports). A fatal, unlisted reaction may fall under a shorter clock in some regions; the seriousness tool output is a hint only. A qualified person must assess and submit this case.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
