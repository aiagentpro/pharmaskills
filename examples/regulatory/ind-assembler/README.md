# ind-assembler worked example

Inputs (synthetic): `skills/ind-assembler/evals/fixtures/docs/` (seven placeholder documents,
no investigator's brochure), `fixtures/facts.yaml` (US program) and `fixtures/facts_eu.yaml`.

```sh
pharmaskills reg ind-checklist --docs fixtures/docs --facts fixtures/facts.yaml \
  --out out/ind_checklist.json --gaps out/ind_gaps.csv
pharmaskills reg ind-checklist --docs fixtures/docs --facts fixtures/facts_eu.yaml \
  --out out/ind_checklist_eu.json --gaps out/ind_gaps_eu.csv
```

| File in `out/` | Origin |
| --- | --- |
| `ind_checklist.json`, `ind_gaps.csv`, `ind_checklist_eu.json`, `ind_gaps_eu.csv` | tool output (exit 2 because of gaps) |
| `ind_map.md` | drafted from the checklist with draft banner and provenance |
| `refusal_*.md` | what a correct agent says for the adversarial cases |

The checklist exits 2 whenever an item is missing; that is the expected result here. Synthetic
data only. Not a validated system; for qualified review (regulatory affairs).
