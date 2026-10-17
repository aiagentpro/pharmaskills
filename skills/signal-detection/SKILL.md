---
name: signal-detection
description: Screen a drug-event pair in FAERS with openFDA 2x2 counts and PRR, ROR and IC with intervals, and write a signal report that states the limits of spontaneous reports. Use for a first disproportionality look, not for causality or incidence.
license: Apache-2.0
metadata:
  stage: safety
  lifecycle: [phase-2, post-market]
  tier: 1
  standards: [EU GVP Module IX, CIOMS Working Group VIII, Evans 2001 PRR criteria, Bate 1998 IC]
  tools:
    - pharmaskills connectors openfda search
    - pharmaskills stats disproportionality
    - pharmaskills docs banner
  inputs: [drug_name, event_terms, date_range, user_supplied_counts]
  outputs: [signal_report_md, counts_csv, disproportionality_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.3.0"
---

# FAERS signal detection

## Purpose

Give a safety scientist a reproducible first look at whether a drug-event pair is reported
disproportionately in FAERS: the 2x2 counts from openFDA, PRR with chi-square, ROR with a
95 percent confidence interval, and the information component (IC) with a credibility interval,
plus plain statements of what the numbers cannot tell. The output is a draft for qualified
review. Outputs do not replace the user's regulatory reporting obligations and timelines.

## When to use / when not to use

Use for a first quantitative screen of a named drug and one or more event terms, or to
recompute disproportionality on counts the user supplies.

Do not use to estimate incidence or risk, to conclude causality, to decide on regulatory
action, or for individual case assessment (use `icsr-e2b`). Do not use to compare reporting
rates between drugs as if they were exposure-adjusted. Do not code terms to MedDRA.

## Inputs

Required: drug name (generic or brand) and at least one event term as a MedDRA preferred term
string. Optional: a date range (the connector queries the whole openFDA database; say so and
filter by supplying your own counts if a window is needed) and counts the user already has.

Ask once for anything missing, then proceed with the stated assumption and `[DATA NEEDED: ...]`
placeholders. Never invent counts, report numbers or case identifiers.

Region assumed: US FAERS data; EU GVP Module IX concepts used for interpretation. State this.

If the network is down or `pharmaskills` is not installed, tell the user to run
`uv tool install pharmaskills` or supply the four counts, and produce the report template with
placeholders marked unverified.

## Workflow

1. **Fetch counts.** `pharmaskills connectors openfda search <drug> --param endpoint=event
   --param "event=<term>" --json`. The table is a (drug and event), b (drug, no event),
   c (event, other drugs), d (neither). Save the raw JSON as evidence and note
   `last_updated` and the retrieval time. The connector caches responses.
2. **Write `counts.csv`** with a, b, c, d, N, source URL, data last updated and retrieval time.
   Never edit counts by hand.
3. **Compute.** `pharmaskills stats disproportionality --a A --b B --c C --d D --out
   disproportionality.json`. Zero cells: the tool adds 0.5 to every cell and flags it; repeat
   that in the report and call the interval unstable when a cell is small.
4. **Apply the thresholds** (`references/thresholds.md`): Evans 2001 PRR at least 2 with
   chi-square at least 4 and at least 3 cases; ROR lower bound above 1; IC025 above 0.
5. **Write `signal_report.md`** from `templates/signal-report.md`: summary, question and data,
   2x2 table, results table, thresholds, limitations, next steps.
6. **Insert the draft banner and a provenance block**
   (`pharmaskills docs banner --apply signal_report.md`).

## Output contract

| File | Content |
| --- | --- |
| `signal_report.md` | Summary, 2x2 table, PRR, ROR, IC with intervals, thresholds, limitations |
| `counts.csv` | a, b, c, d, N, source URL, data last updated, retrieval time |
| `disproportionality.json` | Raw tool output |

The report must say in words: FAERS data are spontaneous reports, unverified, subject to
duplication and under-reporting; no incidence or risk can be derived; a statistical flag is a
hypothesis, not causality. Quote only numbers present in `disproportionality.json` and
`counts.csv`.

## Verification

Run and report: `connectors openfda search` exit code, `stats disproportionality` exit code and
whether a continuity correction was applied. Recompute one value by hand (PRR is
(a/(a+b))/(c/(c+d))) and state that it matches to three decimals. Check that a+b+c+d equals the
reported total from the connector. If the connector returns no counts, report that and do not
substitute estimates.

## Guardrails

- Insert the draft banner in every generated document.
- Never fabricate counts, PMIDs, NCT ids, case numbers or study data; unknowns are
  `[DATA NEEDED: ...]`.
- Never state or imply incidence, relative risk, causality or that a product is unsafe.
- Always include the FAERS limitations paragraph, even for a negative result.
- Do not publish drug-event findings externally: they need qualified medical review.
- State the region assumed and the date the data were last updated.

## References

- `references/thresholds.md` - the three screening criteria, formulas, zero-cell handling
- `references/faers-limitations.md` - what spontaneous reporting can and cannot support
- Public sources: EU GVP Module IX (EMA), CIOMS Working Group VIII report, openFDA drug
  adverse event API documentation.

Template: `templates/signal-report.md`. Script: `scripts/run_signal.sh`.

## Examples

Worked example with a recorded openFDA response and a hand check:
`examples/safety/signal-detection/`. Fixtures: `skills/signal-detection/evals/fixtures/`.
