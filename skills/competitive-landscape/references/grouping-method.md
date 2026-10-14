# Grouping method of `pharmaskills trials landscape`

Written for this project.

- **Phase normalisation.** API enumerations are combined: `PHASE1` and `PHASE2` give
  `Phase 1/2`; `EARLY_PHASE1` gives `Early Phase 1`; `NA` or empty gives
  `Not applicable or not stated`. Free text such as `Phase II` is accepted for non-registry input.
- **Withdrawn separation.** Studies with status `WITHDRAWN` are removed from the active counts
  and listed in `withdrawn` and in `programs.csv` with `group = withdrawn`.
- **Mechanism.** Taken from a `mechanism` field when present, else from the first keyword of the
  mechanism map found in the intervention names or title (case-insensitive), else
  `Unassigned (needs review)`. The map is an analyst assumption.
- **Readout.** `upcoming` when the completion date is on or after the as-of date, `past` when
  earlier, `no completion date` when absent. A partial date `YYYY-MM` is the last day of month.
- **Minimum.** A common indication should return at least 10 trials; fewer gives a warning and
  exit code 2 so the shortfall is stated rather than hidden.
- **Duplicates.** The same NCT id appearing twice is counted once. Records with an invalid NCT id
  are excluded and listed in `invalid_nct_ids`.
