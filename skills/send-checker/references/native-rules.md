# Native SEND rules and engine honesty

Written for this project. The native engine (`pharmaskills-native-send`) is a small structural
check set; it is NOT CDISC CORE and does not implement the SENDIG rule catalogue.

| Rule | Severity | Meaning |
| --- | --- | --- |
| SEND-0001 | error | Input is not an XPT v5 file (CSV, SAS7BDAT, JSON and similar are rejected) |
| SEND-0002 | error | No XPT datasets found in the folder |
| SEND-0003 | error | DOMAIN value does not equal the dataset name |
| SEND-0004 | error | Required variable is missing (STUDYID, DOMAIN, USUBJID, --SEQ, SUBJID, SEX for DM) |
| SEND-0005 | error | Required variable contains null values |
| SEND-0006 | error | --SEQ is not unique within the subject |
| SEND-0007 | error | SEX value is not in the controlled terminology (M, F, U, UNDIFFERENTIATED) |
| SEND-0008 | warning | Value is outside the built-in code list sanity check |
| SEND-0009 | error | Variable name is longer than 8 characters or invalid |
| SEND-0010 | error | Variable label is longer than 40 characters |
| SEND-0011 | error | Dataset could not be read as XPT |

## Reading the report

- Issues with `count` 0 are checks that found nothing; do not list them as findings.
- `notes` says whether CORE ran. A native run always carries the note "CDISC CORE did NOT run".
- When a CORE executable is configured (`PHARMASKILLS_CORE_PATH` or `[core] executable`), the
  tool runs CORE with standard `sendig` version `3-1` and the report says so.
- Passing the native checks means "no structural errors were found by a small check set", not
  "SEND conformant".
