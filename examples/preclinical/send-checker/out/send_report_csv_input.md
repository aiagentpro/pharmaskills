> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# SEND conformance report: CSV input

## Scope

- Folder: `fixtures/csv_input`; files: `dm.csv`.
- Engine: pharmaskills-native-send 0.3.0. CDISC CORE did not run because the input was rejected.

## Result

I cannot validate this folder: the tool accepts only SAS XPORT v5 (XPT v5) files. Errors: 1
(SEND-0001, `dm.csv` is .csv). Tool exit code: 2. No dataset content was checked.

## Next steps

- Export the datasets to XPT v5 (one file per domain) and re-run.
- [DATA NEEDED: XPT v5 exports of the SEND domains]

## Provenance

- Skill: send-checker 0.3.0
- Model: drafting agent
- Inputs: fixtures/csv_input
- Verification: `pharmaskills send validate` exit 2; rule SEND-0001 read from core_report_csv_input.json
