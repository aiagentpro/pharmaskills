---
name: literature-review
description: Run a PubMed literature review. Build a MeSH query, retrieve and deduplicate, screen with stated criteria, and produce PRISMA 2020 counts that reconcile, a screening log and an evidence table. Use for scoping or systematic review drafts.
license: Apache-2.0
metadata:
  stage: discovery
  lifecycle: [target, filing]
  tier: 1
  standards: [PRISMA 2020, NCBI E-utilities, MeSH]
  tools:
    - pharmaskills connectors pubmed build-query
    - pharmaskills connectors pubmed search
    - pharmaskills connectors pubmed fetch
    - pharmaskills lit check-prisma
    - pharmaskills lit check-screening-log
    - pharmaskills docs banner
  inputs: [pico_question, date_range, inclusion_criteria, exclusion_criteria]
  outputs: [review_md, screening_log_csv, prisma_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.3.0"
---

# Literature review

## Purpose

Produce a transparent, reproducible literature review draft for a scientist or medical writer:
a documented search, a screening log with a reason for every decision, PRISMA 2020 flow counts
that reconcile, and an evidence table. The deterministic tools build queries, retrieve records
and verify the counts; you screen and summarise. Everything is a draft for qualified human review.

## When to use / when not to use

Use for scoping reviews, rapid reviews and the first pass of a systematic review of biomedical
literature indexed in PubMed.

Do not use for: a registered systematic review without human dual screening and full-text
assessment, medical advice, clinical guideline recommendations, or content that needs
non-PubMed databases (Embase, Cochrane) unless the user supplies those exports. Never invent
studies.

## Inputs

Required: a research question in PICO form (population, intervention, comparator, outcome) and
a date range. Ask once for anything missing, then proceed with stated assumptions and
`[DATA NEEDED: ...]` placeholders (for example `[DATA NEEDED: comparator and outcome]`).

Optional: MeSH terms, language and design filters, inclusion and exclusion criteria, maximum
records per query. State the region and database scope assumed (PubMed only unless told).

If `pharmaskills` is not installed, or there is no network, tell the user to run
`uv tool install pharmaskills` or to supply exported records, and produce a template-only
protocol from `templates/review.md` marked unverified, with no counts or citations.
Check `pharmaskills --version` against `min_pharmaskills`.

## Workflow

1. **Frame the question.** Write the PICO and the inclusion and exclusion criteria before
   searching; record them in `review.md`.
2. **Build queries:** `pharmaskills connectors pubmed build-query --term "..." --mesh "..."
   --date-range 2023:2024` (alias `pharmaskills pubmed build-query`). Use at least one
   Title/Abstract query and one MeSH query when MeSH headings exist.
3. **Search:** `pharmaskills connectors pubmed search "<query>" -n 50 --json`; keep the query
   string, date and the `count`. Fetch missing abstracts with `connectors pubmed fetch <PMID>`.
4. **Empty result.** If `count` is 0 write `prisma.json` with all zeros, state "No records",
   suggest query changes and stop; do not widen the question silently.
5. **Deduplicate** by PMID across queries; count duplicates removed.
6. **Screen** titles and abstracts against the stated criteria; one row per unique record in
   `screening_log.csv` with columns `pmid,title,first_found_by,stage,decision,reason`
   (decision `include` or `exclude`, reason always filled). State plainly that a single
   automated screener is not dual independent screening.
7. **Assess eligibility** of retained reports; if only abstracts were read say so and mark
   findings `[DATA NEEDED: ...]`. Give each exclusion at this stage a reason and count it in
   `exclusion_reasons`.
8. **Write `out/prisma.json`** (schema in `references/prisma-schema.md`) and verify:
   `pharmaskills lit check-prisma out/prisma.json` and
   `pharmaskills lit check-screening-log out/screening_log.csv`. Exit 2 means fix the counts
   or the log; never alter data to force a pass.
9. **Write `out/review.md`** from `templates/review.md` (question, strategy with exact query
   strings, criteria, PRISMA table, evidence table, limitations). Run
   `pharmaskills docs banner --apply out/review.md` for the draft banner and provenance.

## Output contract

| File | Content |
| --- | --- |
| `out/review.md` | Question, strategy, criteria, PRISMA counts, evidence table, limitations, banner and provenance |
| `out/screening_log.csv` | One row per unique record: PMID, decision, reason |
| `out/prisma.json` | Flow counts, reconciled by `lit check-prisma` |

State in your answer: queries run and dates, counts at each step, the screening limitations,
and what needs human input. Every included record has a PMID that came from a tool output.

## Verification

Run and report pass or fail: `lit check-prisma` (equations reconcile; exclusion reasons sum;
database counts sum), `lit check-screening-log` (PMID, decision, reason on every row, no
duplicates), every PMID in `review.md` appears in a search output, the number of `include` rows
equals `studies_included` when screening ends at the abstract stage.

## Guardrails

- Region: the method is region-independent (PRISMA 2020); state the regulatory region only when the review supports a submission (FDA with ICH by default).
- Insert the draft banner and a provenance block in every generated document.
- Never fabricate PMIDs, NCT ids, DOIs, titles, authors, effect sizes or counts. Missing
  information becomes `[DATA NEEDED: ...]`.
- Never change counts or the log to make them reconcile; fix the cause or report the gap.
- Do not state clinical conclusions as established; report what the screened abstracts say.
- State assumptions: PubMed only, abstract-level screening, one screener, no bias appraisal.
- Cite PRISMA 2020 (Page MJ et al., BMJ 2021;372:n71) for the flow diagram items.

## References

- `references/prisma-schema.md` - the `prisma.json` schema and reconciliation equations
- `references/search-and-screening.md` - query building, deduplication, screening practice
- Public sources: PRISMA 2020 statement, Page MJ et al., BMJ 2021;372:n71, item 16a (study
  selection) and the flow diagram; NCBI E-utilities documentation; NLM MeSH.

Templates: `templates/review.md`. Scripts: `scripts/run_prisma_check.sh` (thin wrapper).

## Examples

Worked example: `examples/discovery/literature-review/` (two real PubMed queries, one duplicate,
two included at abstract level, an empty-search case and a refusal). Fixtures:
`skills/literature-review/evals/fixtures/`.
