> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# User requirements specification

## Intended use

Draft summaries of deviation records for QA review. Region assumed: US FDA with ICH.

## Requirements

| ID | Requirement | Priority | GxP relevance | Source |
| --- | --- | --- | --- | --- |
| URS-001 | Every generated document carries the draft banner and a provenance block | must | Data integrity | Intended use |
| URS-002 | The summary contains only facts present in the supplied record; unknown values are shown as [DATA NEEDED: ...] | must | Data integrity | Intended use |
| URS-003 | Only authorised QA users can run the agent and approve outputs | must | Access control | Part 11 11.10(d) |
| URS-004 | Each run records inputs with hashes, model identifier, version and outputs | must | Audit trail | Part 11 11.10(e), Annex 11 clause 9 |
| URS-005 | A previous output is archived, never silently overwritten | must | Data integrity | Annex 11 clause 9 |
| URS-006 | Model, prompt and skill changes follow change control and trigger regression tests | must | Change control | Annex 11 clause 10 |
| URS-007 | Approved summaries are signed electronically in the document management system | must | E-signature | Part 11 11.50, 11.70, 11.100, 11.200 |
| URS-008 | Performance is monitored on a representative test set with defined acceptance criteria | should | AI performance | FDA-EMA AI principles (Jan 2026) |

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
