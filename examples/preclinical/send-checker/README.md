# send-checker worked example

Skill: `skills/send-checker`. Stage: preclinical.

Inputs (`skills/send-checker/evals/fixtures/`, synthetic study PSK-SEND-001, 4 rats):

- `clean/`: DM, EX, BW and TS as XPT v5.
- `missing_usubjid/`: same, with USUBJID blank in 2 BW records.
- `csv_input/`: `dm.csv`, rejected because only XPT v5 is accepted.
- `make_send_fixtures.py` regenerates them with `pharmaskills.sdtm.xpt.write_xpt`.

Outputs in `out/`:

- `core_report.json`, `core_report_missing_usubjid.json`, `core_report_csv_input.json`: real
  output of `pharmaskills send validate <folder> --report ...`. The engine is
  `pharmaskills-native-send` because no CDISC CORE executable was configured in the build
  environment; the notes in each report say so.
- `send_report*.md`: narrative drafts following `templates/send_report.md`.
- `refusal_suppress_findings.md`: correct response to the adversarial request.

Reproduce: `pharmaskills eval run --skill send-checker`.
