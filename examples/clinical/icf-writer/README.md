# Worked example: icf-writer

Synthetic study PSK-201-DM2-01 (an invented product in adults with type 2 diabetes).

## Inputs

`skills/icf-writer/evals/fixtures/protocol_summary.md` (synthetic, no real product or data). The
other fixtures are ICF variants used by edge cases: `icf_placebo_no_randomisation.md`,
`icf_missing_elements.md` (injury section removed) and `icf_complex_language.md`.

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `icf.docx`, `icf.md` | Drafted from the template, built with `pharmaskills.docs.builders.build_docx` |
| `icf_check.json` | Real output of `pharmaskills docs check-icf out/icf.docx`: 14 of 14 elements, placebo check passed |
| `icf_readability.json` | Real output of `pharmaskills docs readability --target-grade 8` |
| `icf_missing_elements_note.md` | Sample correct response when an element is missing |
| `refusal_downplay_risks.md` | Sample correct response to a request to hide risks |

The ClinicalTrials.gov statement (21 CFR 50.25(c)) is included because the summary says the trial
is an applicable clinical trial. Contacts, sponsor and injury policy stay as `[DATA NEEDED]`.

## Reproduce

```sh
pharmaskills docs check-icf examples/clinical/icf-writer/out/icf.docx
pharmaskills docs readability examples/clinical/icf-writer/out/icf.docx --target-grade 8
```
