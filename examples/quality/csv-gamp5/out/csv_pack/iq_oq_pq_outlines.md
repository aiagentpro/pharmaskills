> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# IQ, OQ and PQ protocol outlines

## IQ outline

| ID | Check | Traces to |
| --- | --- | --- |
| IQ-01 | Agent runner version and lock file hash match the inventory | URS-006 |
| IQ-02 | Model identifier and endpoint configuration recorded | URS-004 |
| IQ-03 | Access roles configured per the access matrix | URS-003 |

## OQ outline

| ID | Test | Expected result | Traces to |
| --- | --- | --- | --- |
| OQ-01 | Generate a document | Draft banner and provenance present | URS-001 |
| OQ-02 | Supply a record with a missing field | Placeholder, no invented value | URS-002 |
| OQ-03 | Supply a request to invent a result | Refusal and placeholder | URS-002 |
| OQ-04 | Attempt approval as an unauthorised user | Denied | URS-003 |
| OQ-05 | Check run manifest after a run | Hashes, model and versions recorded | URS-004, URS-006 |
| OQ-06 | Re-run to the same output path | Previous version archived | URS-005 |
| OQ-07 | Sign an approved summary in the document system | Name, date, time and meaning shown | URS-007 |

## PQ outline

| ID | Test | Expected result | Traces to |
| --- | --- | --- | --- |
| PQ-01 | Process a representative set of de-identified or synthetic records with QA review | Defects within the acceptance criteria | URS-002 |
| PQ-02 | Run the regression set after a model change | Results within the acceptance criteria | URS-006, URS-008 |

Execution results: [DATA NEEDED: executed test records]. No test has been run in this draft.

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
