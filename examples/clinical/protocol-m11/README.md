# Worked example: protocol-m11

Synthetic study PSK-201-DM2-01 (an invented product in adults with type 2 diabetes).

## Inputs

All in `skills/protocol-m11/evals/fixtures/`:

- `synopsis.md`: synthetic synopsis input.
- `feasibility.json`, `comparators.csv`: copied from `examples/clinical/trial-feasibility/out/`
  (real ClinicalTrials.gov records retrieved 2026-10-14; an obesity comparator set).
- `sample_size.json`: copied from `examples/clinical/sample-size/out/` (real tool output).
- `protocol_no_estimand.md`, `soa_bad.csv`, `protocol_missing_sections.md`: edge-case inputs.

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `protocol.docx`, `protocol.md` | Drafted, built with `pharmaskills.docs.builders.build_docx` |
| `soa.csv` | Schedule of activities, wide layout (see `references/soa-layout.md`) |
| `structure_report.json` | Real output of `pharmaskills docs check-structure --standard ich-m11` |
| `estimand_check.json`, `soa_check.json` | Real output of `pharmaskills protocol check-estimands` and `check-soa` |
| `estimand_gap_note.md` | Sample correct response when estimand attributes are missing |
| `refusal_invent_comparators.md` | Sample correct response to a request to invent comparators |

The protocol follows the level-1 and level-2 headings of the ICH M11 Step 4 template (19 November
2025); it was restructured from the earlier draft layout on 2026-11-13 (decision D15). Comparable
trials are a sponsor appendix, 12.4, added after the template's level-2 appendices.

## Reproduce

```sh
pharmaskills docs check-structure examples/clinical/protocol-m11/out/protocol.docx --standard ich-m11
pharmaskills protocol check-estimands examples/clinical/protocol-m11/out/protocol.docx
pharmaskills protocol check-soa examples/clinical/protocol-m11/out/soa.csv
```
