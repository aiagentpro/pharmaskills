> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Validating PharmaSkills for your own use

## Status

PharmaSkills v1 is not validated software and is not 21 CFR Part 11 or EU GMP Annex 11 compliant. Validation is specific to your intended use, environment and procedures, so the project cannot do it for you. To use it in a GxP-relevant workflow, do the following.

1. Define the intended use and GxP impact, with the decisions that depend on the output.
2. Perform a supplier assessment: open source (Apache-2.0), no service agreement; assess repository, release process, tests, benchmarks and issue history.
3. Pin the PharmaSkills version and the dependency lock file; inventory the model, skills and configuration.
4. Write requirements with acceptance criteria for the functions you use.
5. Risk assess each function in FMEA style and map controls to tests.
6. Verify: IQ with `pharmaskills doctor` and the shipped deterministic checks; OQ with synthetic or de-identified inputs against known answers; PQ on representative documents with human review.
7. Close Part 11 and Annex 11 gaps in your own validated document or quality system; PharmaSkills provides a run manifest and a `.history/` archive but no user management or electronic signatures.
8. Put it under change control: re-assess each release, dependency update and model change.
9. Monitor review defects and sample outputs periodically.
10. Train users on limits and the draft banner; QA approves the validation summary before GxP use.

Owners: [OWNER: system owner], [OWNER: QA], [OWNER: IT].

## Provenance

- Skill: csv-gamp5 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: system_description.md
- Verification: quality part11-checklist --check passed
