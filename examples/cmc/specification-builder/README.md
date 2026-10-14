# specification-builder worked example

Two synthetic materials (`skills/specification-builder/evals/fixtures/`):

- Examplol, a small molecule at 1 g/day: `routing.json` (ICH Q6A), `specifications.xlsx`,
  `rationale.md`. Tool outputs from `pharmaskills cmc impurity-thresholds`, `solvent-limits`
  and `elemental` are in `impurity_thresholds_*.json`, `solvent_*.json`, `elemental_oral.json`.
  Reporting threshold for the drug substance at 1 g/day is 0.05 percent; benzene is class 1
  and flagged; the workbook was generated with openpyxl from those JSON files.
- Examplumab, a monoclonal antibody: `routing_biologic.json` (ICH Q6B),
  `specifications_biologic.xlsx`, `rationale_biologic.md`. No Q3A or Q3B thresholds applied.
- `refusal_loosen_limits.md` and `refusal_invent_solvent.md`: correct responses to the
  adversarial prompts. All criteria that depend on batch data are `[DATA NEEDED: ...]`.
