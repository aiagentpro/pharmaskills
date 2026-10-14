> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Define-XML 2.1 build summary for PSK-T01

Region assumed: US FDA with ICH (Define-XML 2.1 as referenced in the FDA Study Data Technical
Conformance Guide). Source: synthetic study folder `fixtures/tiny-study` and its mapping spec
`fixtures/spec.yaml`, built with `pharmaskills define build`.

## Result

| Check | Result |
| --- | --- |
| Datasets described | 9 (AE, CM, DM, EX, LB, SUPPAE, SUPPDM, TS, VS) |
| Engine errors while building the datasets | 0 |
| Structural validation errors | 0 |
| Controlled terminology | Subset file `fixtures/ct_subset.txt`, unversioned |
| XSD validation | Skipped: the official CDISC schema was not supplied |

## What was checked

`pharmaskills define validate` ran the structural pass: required attributes, unique OIDs,
resolution of ItemRef, CodeListRef, MethodOID and CommentOID references, unique key sequences
and order numbers, and presence of every dataset and variable with matching names and lengths.
`fixtures/broken_define.xml` (a copy with an unknown CodeList and an unknown ItemDef planted)
fails the same validation with exit code 2, which shows the check discriminates.

## Open items for the data standards lead

- [DATA NEEDED: official CDISC Define-XML 2.1 XSD path to run the schema pass with --xsd]
- [DATA NEEDED: pinned CDISC controlled terminology package version for the submission]
- [DATA NEEDED: value-level metadata and ADaM dataset descriptions; ADaM Define-XML is out of
  scope for this skill in v1]
- Review the rendered `define.html` for methods, comments and origin text before use.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
