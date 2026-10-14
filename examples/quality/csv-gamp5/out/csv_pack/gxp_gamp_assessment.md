> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# GxP impact and GAMP 5 category assessment

## System and intended use

DocDraft Agent (synthetic system) drafts summaries of deviation records for the QA documentation team. Each draft is reviewed and approved by a QA specialist in the document management system before use. Region assumed: US FDA with ICH; EU Annex 11 added for EU sites.

## GxP impact assessment

| Question | Answer | Basis |
| --- | --- | --- |
| Creates, modifies or stores GxP records | Drafts only; the approved record lives in the document management system | System description |
| Supports a GxP decision | Indirectly; a QA specialist decides | Intended use |
| Failure detected by another control | Yes, QA review | Intended use |

Proposed GxP impact: medium. This is a proposal for QA to confirm or change.

## GAMP 5 category (second edition)

| Component | Proposed category | Reason |
| --- | --- | --- |
| Hosted language model | 1 or 3 (supplier software, version not fully inspectable) | Used as supplied |
| Agent runner (open source) | 4 | Configured |
| Prompts, skills and retrieval sources | 4 or 5 effect | Under company change control |

GAMP 5 predates general-purpose language models; QA decides how the categories apply.

## Rigour

Standard rigour (medium impact): risk-based scripted tests on critical functions, exploratory testing elsewhere, supplier assessment, QA review. See the FDA CSA guidance (Computer Software Assurance for Production and Quality System Software) for critical thinking, applied here by analogy; section numbers not cited because they cannot be verified here.

## Open items

- [DATA NEEDED: confirmation of GxP impact by QA]
- [DATA NEEDED: supplier quality agreement status]

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
