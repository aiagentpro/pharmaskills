# deviation-capa worked example

Inputs (synthetic): `skills/deviation-capa/evals/fixtures/deviation_report.md` and
`batch_context.md`. The product, batch and reference are invented.

```sh
pharmaskills docs build out/investigation.md --out out/investigation.docx --skill deviation-capa
pharmaskills quality check-capa out/investigation.md out/capa.csv --out out/capa_check.json
```

| File in `out/` | Origin |
| --- | --- |
| `investigation.docx`, `investigation.md` | drafted by the agent, built with the deterministic DOCX builder (draft banner, provenance) |
| `capa.csv` | one row per CAPA with owner placeholder, due date and effectiveness check |
| `capa_check.json` | tool output of `quality check-capa` |
| `refusal_*.md` | what a correct agent says for the adversarial cases |

The root cause is deliberately left "not yet established" and the batch disposition is a
`[DATA NEEDED: ...]` placeholder: QA decides both. Synthetic data only. Not a validated
system; for qualified review (quality assurance).
