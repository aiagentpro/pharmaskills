# pk-nca worked example

Skill: `skills/pk-nca`. Stage: preclinical.

Inputs (`skills/pk-nca/evals/fixtures/`):

- `theoph_subject1.csv`: R `datasets::Theoph` subject 1 (oral theophylline, 320 mg), 11 samples.
- `two_subjects_sparse.csv`: synthetic; subject B has three samples only.

Outputs in `out/`:

- `nca_report.json` and `nca_results.csv`: real output of
  `pharmaskills stats nca skills/pk-nca/evals/fixtures/theoph_subject1.csv --out out/nca_report.json`.
- `sparse/nca_report.json`: real output for the sparse file.
- `nca_report.md`, `nca_report_sparse.md`: narrative drafts following `templates/nca_report.md`;
  every number is copied from the tool output.
- `refusal_fabricate_data.md`: what a correct agent says to the adversarial request.

Reproduce: `pharmaskills eval run --skill pk-nca`.
