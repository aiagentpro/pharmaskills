# Rules reported by `pharmaskills define validate`

Engine `pharmaskills-define-structural`. The report records the passes that ran as `info`
rules: `DEF-RAN-STRUCT`, then `DEF-RAN-XSD` or `DEF-SKIP-XSD`.

| Rule | Meaning | Typical fix |
| --- | --- | --- |
| DEF-ITEMREF | ItemRef points to an ItemDef that does not exist | Rebuild from the spec; a hand-edited file is wrong |
| DEF-CLREF | CodeListRef points to a CodeList that does not exist | Add the codelist to the CT file or fix the spec codelist code |
| DEF-XSD | Schema violation (only when `--xsd` is supplied) | Fix the generating spec; report the line |
| DEF-XSD-LOAD | The XSD could not be loaded | Check the path and the schema folder layout |
| other `DEF-*` | Missing dataset or variable, length mismatch, duplicate OID or order number | Compare with the dataset and the spec; rebuild |

Exit codes: 0 passed, 1 input or runtime error, 2 findings (report written next to the file).

Limits: structural validation is not CDISC CORE and not a replacement for the XSD pass; value
level metadata, ADaM and Define-XML 2.0 profiles are not covered in v1.
