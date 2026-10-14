# E2B(R3) notes (written for this project)

- Standard: ICH E2B(R3) Implementation Guide and the HL7 ICSR message specification, available
  from https://www.ich.org/page/e2br3-individual-case-safety-report-icsr-specification-and-related-files
- `pharmaskills safety build-e2b` writes a draft ICSR from `case.json`: message header, safety
  report, patient, reactions, drugs with role (suspect, concomitant, interacting), tests,
  narrative and seriousness criteria.
- Uncoded convention: a verbatim term without a licensed dictionary is written with
  `nullFlavor` and the term in `originalText`. No MedDRA code is ever emitted without a user
  dictionary configured in `pharmaskills.toml` (`meddra_configured` in `build_report.json`).
- Validation scope: `validate-e2b` runs a structural validator (wrappers, ids, time formats,
  code lists, referential integrity). It validates against the official XSD only when the user
  passes `--xsd`; the ICH schema package is not bundled. Say which validation ran.
- Regional business rules (FDA, EMA, PMDA) are not checked. Verify against the Implementation
  Guide and the regulator's gateway before any submission.
