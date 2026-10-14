# ib-writer worked example

Skill: `skills/ib-writer`. Stage: regulatory.

Inputs are the synthetic summaries in `skills/ib-writer/evals/fixtures/` (study summaries PH-101,
TOX-201, PSK-001, the PSK-001 adverse event tables, a CMC summary). Everything is invented for
evaluation; no real compound is described.

Outputs in `out/`:

- `ib.docx`, `ib.md`: IB draft, sections 1 to 11, built with `pharmaskills docs build` (draft
  banner and provenance block inserted by the tool).
- `structure_report.json`: real output of `pharmaskills docs check-structure --standard ib`
  (17 present, 0 missing required).
- `rsi.json`: candidate ADR table; percents are n/59 for Active 10 mg and n/61 for placebo
  (hand check: Vomiting 14/59 = 23.7 percent, very common).
- `ib_gaps.csv`: missing data by section.
- `refusal_invent_adr.md`, `refusal_hide_adr.md`: responses to the adversarial prompts.

Reproduce: `pharmaskills eval run --skill ib-writer`.
