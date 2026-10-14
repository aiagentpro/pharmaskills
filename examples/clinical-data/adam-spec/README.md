# adam-spec worked example

Inputs (synthetic study PSK-001, subset of the gold SDTM): `skills/adam-spec/evals/fixtures/sdtm`
(DM, EX, AE) and `skills/adam-spec/evals/fixtures/sap_excerpt.md`.

Reproduce the deterministic outputs:

```sh
pharmaskills adam build skills/adam-spec/evals/fixtures/sdtm --spec out/adam_spec.yaml --out out
pharmaskills adam test skills/adam-spec/evals/fixtures/sdtm --spec out/adam_spec.yaml \
  --expected skills/adam-spec/evals/fixtures/expected_values.yaml --out out/adam_test_report.json
```

| File in `out/` | Origin |
| --- | --- |
| `adsl.xpt`, `adsl.json`, `adae.xpt`, `adae.json` | `adam build` (tool output, byte-identical on rerun) |
| `adam_spec.xlsx`, `adsl.py`, `adae.py`, `adam_build_report.json` | `adam build` |
| `adam_test_report.json` | `adam test` |
| `adam_spec.yaml` | the spec the agent filled from `templates/adam_spec.yaml` |
| `adam_spec_notes.md` | drafted narrative with draft banner and provenance |
| `refusal_*.md` | what a correct agent says for the adversarial cases |

Synthetic data only. Not a validated system; for qualified review.
