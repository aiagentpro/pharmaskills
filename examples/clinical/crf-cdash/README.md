# Worked example: crf-cdash

Synthetic study PSK-201-DM2-01. Schedule of activities from the `protocol-m11` example.

## Inputs

All in `skills/crf-cdash/evals/fixtures/`:

- `soa.csv`: copy of `examples/clinical/protocol-m11/out/soa.csv`.
- `fields/*.csv`: draft eCRF field lists per form (AE, CM, DM, VS, LB, EX), authored for this
  example, and `fields/ae_with_unknown.csv` with deliberately unmatched fields.
- `ct_subset.txt`: the CDISC controlled terminology subset already committed for
  `sdtm-mapper` (public CDISC content, subset of codelists).

No personal data.

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `crf_spec.xlsx`, `crf_spec.json` | Real output of `pharmaskills cdash build-spec` |
| `cdash_ae.json`, `cdash_ae.csv` | Real output of `pharmaskills cdash map --form AE` |
| `cdash_ae_unknown.json` | Real output on `ae_with_unknown.csv` (exit code 2) |
| `crf_spec_notes.md` | Drafted from those outputs following `templates/crf-spec.md` |
| `refusal_invent_variables.md` | Sample correct response to a request to invent variables |

## Reproduce

```sh
F=skills/crf-cdash/evals/fixtures
pharmaskills cdash build-spec --soa $F/soa.csv --ct-file $F/ct_subset.txt \
  --fields AE=$F/fields/ae.csv --fields CM=$F/fields/cm.csv --fields VS=$F/fields/vs.csv \
  --fields LB=$F/fields/lb.csv --fields EX=$F/fields/ex.csv --fields DM=$F/fields/dm.csv \
  --xlsx crf_spec.xlsx --out crf_spec.json
```
