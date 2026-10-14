> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Part 11 and Annex 11 assessment

## Scope

Assessment of DocDraft Agent (synthetic) against 21 CFR Part 11 and EU GMP Annex 11, system type ai-agent, GxP impact medium. The row-level result is in `part11_checklist.csv`, generated with `pharmaskills quality part11-checklist --system-type ai-agent --gxp-impact medium`. Clause numbers are for navigation; verify against the current text.

## Summary of gaps

- Audit trail (11.10(e), Annex 11 clause 9): partial. The run manifest records inputs, hashes, model and outputs, but there is no user-level audit trail inside the agent; the document management system provides it for approved records.
- Electronic signature (11.50, 11.70, 11.100, 11.200, Annex 11 clause 14): not applicable inside the agent; signatures are applied in the document management system. Its own assessment is [DATA NEEDED: assessment reference].
- Access control (11.10(d), 11.10(g), 11.300): gap. The agent runner has no role model of its own.
- Validation (11.10(a), Annex 11 clause 4): gap. Not yet performed.

## Decisions for QA

[DATA NEEDED: acceptance of each gap, compensating control and owner]

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
