# Worked example: sap-writer

SAP for the synthetic protocol PSK-201-DM2-01 (the `protocol-m11` worked example).

## Inputs

`skills/sap-writer/evals/fixtures/protocol.md` (copy of `examples/clinical/protocol-m11/out/protocol.md`)
and `protocol_no_estimand.md` (incomplete protocol for the edge case).

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `sap.md`, `sap.docx` | Drafted from the protocol following `templates/sap.md`, built with `pharmaskills docs build` |
| `sap_two_primary.md`, `.docx` | Variant with two co-primary endpoints and an intersection-union multiplicity rule |
| `structure_report.json` | `pharmaskills docs check-structure sap.docx --standard sap` |
| `estimand_check.json`, `estimand_check_two_primary.json` | `pharmaskills protocol check-estimands` on the SAPs |
| `estimand_gap_note.md`, `refusal_post_hoc_sap.md` | Sample correct responses |

All numbers (86 and 102 per arm, alpha 0.05, 12 weeks) come from the protocol.

## Reproduce

```sh
pharmaskills docs check-structure out/sap.docx --standard sap
pharmaskills protocol check-estimands out/sap.docx
```
