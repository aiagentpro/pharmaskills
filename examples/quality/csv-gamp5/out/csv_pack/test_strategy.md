> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Test strategy

## Approach

Risk-based per FDA CSA critical thinking and GAMP 5: scripted tests for high-priority risks (R-001, R-002), unscripted or exploratory testing for lower-priority items, reuse of supplier evidence where it is relevant to the intended use. Evidence is recorded as concise results, not excess screenshots.

## Test levels

| Level | Purpose | Evidence |
| --- | --- | --- |
| IQ | Installed versions match the inventory and pinned lock file | Version listing, hash of the lock file |
| OQ | Functions work against known inputs and answers | Scripted test records |
| PQ | Representative real use with human review | Defect log, acceptance summary |
| Regression | Re-run after any model, prompt or skill change | Result against the acceptance set |

## Acceptance criteria

[DATA NEEDED: acceptance thresholds agreed by QA, for example maximum count of unsupported statements per document]

## Roles

Test author: [OWNER: validation lead]. Reviewer: [OWNER: QA]. Approver: [OWNER: system owner].

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
