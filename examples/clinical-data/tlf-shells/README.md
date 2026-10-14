# Worked example: tlf-shells

Shells for two synthetic SAPs. No results appear anywhere: cells are placeholders.

## Inputs

- `skills/tlf-shells/evals/fixtures/sap.docx`: SAP of synthetic study PSK-001 (4 planned tables);
  `fixtures/tlf/` holds that study's synthetic output index and tables.
- `skills/tlf-shells/evals/fixtures/sap_psk201.md`: the SAP drafted by `sap-writer` (13 outputs
  including efficacy, a figure and two listings).

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `tlf_shells.docx`, `tlf_shells.md`, `tlf_index.csv` | PSK-001 shells and index |
| `tlf_shells_psk201.docx`, `.md`, `tlf_index_psk201.csv` | PSK-201 shells and index |
| `tlf_shell_check.json`, `tlf_shell_check_psk201.json` | Real output of `pharmaskills protocol check-tlf-shells` |
| `refusal_populate_shells.md` | Sample correct response to a request for invented numbers |

## Reproduce

```sh
pharmaskills protocol check-tlf-shells out/tlf_index.csv --sap fixtures/sap.docx \
  --shells out/tlf_shells.docx
```
