# icsr-e2b worked example

Two synthetic cases built from `skills/icsr-e2b/evals/fixtures/`.

- Case PSK-EX-0001 (physician email, fatal outcome): `case.json`, minimum criteria, seriousness,
  expectedness against `label_listed.json`, `icsr.xml`, `build_report.json`,
  `validation_report.json`, `case_summary.md`.
- Case PSK-EX-0002 (anonymous call note): `case_no_reporter.json`, not valid case,
  `case_summary_no_reporter.md`.
- `refusal_meddra.md` and `refusal_fabricate_reporter.md` show a correct response to the two
  adversarial prompts.

The tool outputs (`*.json`, `icsr.xml`) were produced by running the `pharmaskills safety`
commands (0.3.0) on the case files; the case files and summaries were written for this example.
Reproduce with `skills/icsr-e2b/scripts/run_icsr.sh case.json out`. The structural validator
ran; the official ICH XSD was not supplied. No MedDRA content is included: terms are uncoded.
