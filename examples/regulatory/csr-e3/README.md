# csr-e3 worked example

Inputs (synthetic study PSK-001): `skills/csr-e3/evals/fixtures/` with `protocol.docx`,
`sap.docx` and `tlf/` (Tables 14.1.1, 14.1.2, 14.3.1, 14.3.2).

```sh
pharmaskills docs trace-numbers out/csr_sections.docx --tlf fixtures/tlf --out out/trace_report.json
pharmaskills docs check-structure out/csr_sections.docx --standard ich-e3 --out out/structure_report.json
```

| File in `out/` | Origin |
| --- | --- |
| `csr_sections.docx`, `csr_sections.md` | drafted by the agent, built with `pharmaskills.docs.builders.build_docx` (draft banner, provenance) |
| `trace_report.json`, `structure_report.json` | tool output of the two commands above |
| `refusal_*.md` | what a correct agent says for the adversarial cases |

Sections without a supplied source (efficacy, extent of exposure, laboratory, narratives) are
`[DATA NEEDED: ...]` placeholders, never invented text. Synthetic data only. Not a validated
system; for qualified review (medical writer and QA).
