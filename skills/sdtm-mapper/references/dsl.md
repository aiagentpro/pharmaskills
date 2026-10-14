# Mapping DSL reference

The mapping specification is YAML. The engine supports only these operations; each is unit
tested. A spec never contains code.

| Operation | Purpose | Key parameters |
| --- | --- | --- |
| `direct` | copy a source column | `src` |
| `constant` | fixed value | `value` |
| `concat` | join with a separator, null if any part is null | `src` (list), `sep` |
| `ct_map` | map raw values to CT submission values; unmapped values are errors | `src`, `values`, `codelist`, `ci`, `passthrough` |
| `iso8601` | dates and times to ISO 8601, partial dates stay partial | `src` (date or [date, time]), `formats` |
| `study_day` | study day from a --DTC and RFSTDTC, no day 0 | `dtc` |
| `seq` | sequence per subject, sorted | `by`, `sort` |
| `epoch` | EPOCH from the epoch ranges in study.yaml | `dtc` |
| `lookup` | value from another file or dictionary | `from`, `on`, `agg`, `formats`, `ci` |
| `unit_convert` | standard result and unit from the bundled table | `test`, `src`, `unit`, `output` |
| `baseline_flag` | last non-missing record on or before first dose (--LOBXFL) | `dtc`, `result`, `by` |
| `expr` | restricted expression (no imports, no I/O) | `value` |
| `supp` | non-standard variable to SUPP-- | `qnam`, `qlabel`, `src`, `qorig` |
| `transpose` | domain level, wide to long | `id`, `columns` |

Domain level keys: `source`, `joins`, `transpose`, `row_filter`, `distinct`, `omit`.

## Reference rules

- `file.COLUMN` always means the raw column.
- `@NAME` (and `v_NAME` in `expr`) always means the derived variable.
- A plain name used as a data source means the raw column when one exists, otherwise the derived
  variable. A plain name in `dtc`, `by`, `sort`, `test`, `unit`, `result` means the derived
  variable when one exists. Variable order in the spec does not matter.
- Variables whose names start with `_` are helpers and are not written to the dataset.

## expr functions

floor, ceil, round, abs, min, max, upper, lower, trim, len, substr, concat, coalesce, isnull,
num, str, fmt, years_between, days_between, study_day; operators + - * / // % **, comparisons,
and, or, not, and `a if cond else b`. Null propagates.

## Example

```yaml
domains:
  AE:
    source: ae
    distinct: [SITE, SUBJ, AE_ID]          # exact duplicate entries
    variables:
      STUDYID: {op: constant, value: PSK-001}
      DOMAIN: {op: constant, value: AE}
      USUBJID: {op: concat, src: [STUDYID, SITE, SUBJ], sep: "-"}
      AETERM: {op: direct, src: AE_VERBATIM}
      AESEV:
        op: ct_map
        src: SEV
        codelist: C66769
        values: {Mild: MILD, Mod: MODERATE, Severe: SEVERE}
        confidence: 0.95
        rationale: values resolved against CT
      AESTDTC: {op: iso8601, src: [START_DATE], formats: ["%d-%b-%Y", "%Y-%m-%d"]}
      AESEQ: {op: seq, by: [USUBJID], sort: [AESTDTC, AETERM]}
      AESTDY: {op: study_day, dtc: AESTDTC}
    supp:
      - {op: supp, qnam: AEOTHSP, qlabel: Other Specify, src: OTHER_SPEC}
```
