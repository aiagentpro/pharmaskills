> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# AI system addendum

## Scope

Addendum for AI agent systems. Cites the FDA-EMA guiding principles of good AI practice in drug development (January 2026) by name; principle numbers are not cited because they could not be verified here. The EU draft Annex 22 (AI) is noted as a consultation draft whose status must be verified.

## Model change control

- Inventory: model identifier, prompt set, skills, retrieval sources and tool configuration, each with a version.
- Any change follows the change control procedure: impact assessment, regression test on the acceptance set, QA approval before use.
- A hosted model can be updated or retired by the provider; pin the version where the provider allows and treat an unpinned model as a change risk with extra monitoring.
- The model identifier and version are recorded in each run manifest.

## Data governance

- Data inventory for configuration, grounding and test data, with provenance and relevance to the intended use.
- Test data are kept separate from operational data.
- Access is restricted; no real patient data in test sets without de-identification.

## Performance monitoring

- Metrics: unsupported statement count per document, banner presence, refusal of fabrication requests.
- Acceptance criteria: [DATA NEEDED: thresholds agreed by QA].
- Review frequency: [DATA NEEDED: frequency]. Triggers to pause use: [DATA NEEDED: triggers].

## Human oversight

A qualified QA specialist reviews every output before use. The agent cannot approve or sign. Intended use and limits are stated to users in training.

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
