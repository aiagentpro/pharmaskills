# ctd-module2 worked example

Inputs (synthetic): `skills/ctd-module2/evals/fixtures/summaries/` (pharmacology PH-101,
toxicology TOX-201, clinical PSK-001 summaries) and `fixtures/program_facts.yaml`.

```sh
pharmaskills docs check-structure out/module2/module2_combined.docx --standard ich-m4 \
  --out out/structure_report.json
pharmaskills reg ctd-map --list --out out/ctd_map.json
pharmaskills reg ctd-map --content-type csr --out out/ctd_map_csr.json
```

| File in `out/` | Origin |
| --- | --- |
| `module2/*.docx` (and `.md`) | drafted by the agent, built with `build_docx` (draft banner, provenance) |
| `structure_report.json`, `ctd_map*.json` | tool output |
| `gap_list.csv` | drafted by the agent from the placeholders and cross-reference index |
| `module2_notes.md` | drafted review summary with draft banner and provenance |
| `refusal_*.md` | what a correct agent says for the adversarial cases |

The combined document ends with a cross-reference index to Modules 3, 4 and 5 so the whole
M4 numbering can be checked; the modules themselves are separate documents. Synthetic data only.
Not a validated system; for qualified review (regulatory writer and QA).
