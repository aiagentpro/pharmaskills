> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Risk assessment (FMEA style)

## Method

FMEA style. Severity (S), occurrence (O) and detectability (D) are rated 1 (low risk) to 3 (high risk) as a proposal for QA; the priority is S x O x D.

| ID | Failure mode | Effect | S | O | D | Priority | Control | Test |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-001 | Summary states a value not in the record | Wrong information in a GMP record | 3 | 2 | 2 | 12 | Human review; no_fabrication check; placeholders | OQ-02, OQ-03 |
| R-002 | Model version changes without notice | Behaviour changes undetected | 2 | 2 | 3 | 12 | Model change control; version in run manifest; regression set | OQ-05, PQ-02 |
| R-003 | Banner missing | Draft mistaken for approved record | 2 | 1 | 1 | 2 | Banner check on every output | OQ-01 |
| R-004 | Unauthorised user approves an output | Unapproved content used | 3 | 1 | 2 | 6 | Role-based access in the document system | OQ-04 |
| R-005 | Output silently overwritten | Loss of history | 2 | 2 | 2 | 8 | History archive on overwrite | OQ-06 |

Residual risk acceptance: [DATA NEEDED: QA decision and date]

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
