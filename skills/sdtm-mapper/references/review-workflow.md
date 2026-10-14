# Review workflow

Every spec row has `confidence` (0 to 1), `rationale` and `status`
(`proposed`, `approved`, `auto_approved`, `rejected`).

- A row enters `review_queue.xlsx` when confidence is below the threshold (default 0.8) or when
  a Required SDTMIG variable is mapped by a derivation (expr, lookup, study_day, epoch, seq,
  baseline_flag, unit_convert).
- The reviewer fills the `decision` column with `approved` or `rejected`; apply with
  `pharmaskills sdtm review <study> --apply review_queue.xlsx`.
- Batch mode: `--auto-approve-above 0.8` approves rows at or above the threshold. Rows that stay
  `proposed` are listed in the cSDRG section "Mapping review status".
- Rejected rows must be replaced before a build is trusted.
- Record the rationale of every change; keep previous specs (the tool archives them in
  `.history/`).
