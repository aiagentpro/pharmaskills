# Search and log conventions

- Fields: product terms in `[Title/Abstract]`; add the MeSH heading when appropriate. Safety
  terms with OR; restrict by entry date `"YYYY/MM/DD"[EDAT] : "YYYY/MM/DD"[EDAT]` for weekly
  runs so records are not missed because publication dates lag.
- Record the query text, window, database, retrieval time and the count returned. Keep the raw
  response with the log.
- Limit: use the returned count; if records found exceed the limit, rerun with a larger limit.
- Log columns: `pmid, title, decision, reason, potential_icsr, screen_stage`. `lit
  check-screening-log` requires `pmid`, `decision` (include or exclude) and `reason`.
- PMID duplicates within a week are errors; across weeks, note repeats in the reason.
- No-result week: header-only log plus a note stating the query, window, retrieval time and
  count 0. The note is the evidence that the search was done.
- Re-running an old window: record that it is a rerun and the original retrieval date.
