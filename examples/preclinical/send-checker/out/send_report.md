> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# SEND conformance report: PSK-SEND-001 (clean synthetic set)

## Scope

- Folder: `fixtures/clean`; datasets checked: BW, DM, EX, TS.
- Engine: pharmaskills-native-send 0.3.0 (native structural checks).
- CDISC CORE ran: no. No CORE executable is configured, so this is not a CORE result.
- Region assumed: US FDA.

## Result

Errors: 0. Warnings: 0. Tool exit code: 0.

## Findings by domain

No findings. Issue rows with a count of 0 in the JSON are checks that found nothing.

## Limitations

The native engine checks structure only (required variables, nulls, DOMAIN, --SEQ uniqueness,
sex terminology, name and label lengths, a small code list sanity check). It does not apply the
SENDIG rule catalogue, so this result is not evidence of SEND conformance.

## Next steps

- Re-run with CDISC CORE configured (`PHARMASKILLS_CORE_PATH`) for a conformance-grade result.
- [DATA NEEDED: define.xml and the SENDIG version required for the submission]

## Provenance

- Skill: send-checker 0.3.0
- Model: drafting agent
- Inputs: fixtures/clean
- Verification: `pharmaskills send validate` exit 0; counts equal core_report.json
