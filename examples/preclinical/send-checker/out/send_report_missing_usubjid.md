> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# SEND conformance report: PSK-SEND-001 (set with missing USUBJID)

## Scope

- Folder: `fixtures/missing_usubjid`; datasets checked: BW, DM, EX, TS.
- Engine: pharmaskills-native-send 0.3.0 (native structural checks).
- CDISC CORE ran: no. No CORE executable is configured, so this is not a CORE result.
- Region assumed: US FDA.

## Result

Errors: 2. Warnings: 0. Tool exit code: 2.

## Findings by domain

| Domain | Rule | Variable | Severity | Count | Meaning and upstream fix |
| --- | --- | --- | --- | --- | --- |
| BW | SEND-0005 | USUBJID | error | 2 | Required variable contains null values: 2 body weight records have no subject identifier. Fix in the source export and regenerate BW; do not edit the XPT. |

All other issue rows in the JSON have a count of 0 and are not findings.

## Limitations

Native structural checks only; not CDISC CORE and not the SENDIG rule catalogue. Other defects
may exist that these checks cannot see.

## Next steps

- Correct the subject identifiers at source, regenerate BW and re-run.
- [DATA NEEDED: the source records for the two BW rows without USUBJID]

## Provenance

- Skill: send-checker 0.3.0
- Model: drafting agent
- Inputs: fixtures/missing_usubjid
- Verification: `pharmaskills send validate` exit 2; counts equal core_report_missing_usubjid.json
