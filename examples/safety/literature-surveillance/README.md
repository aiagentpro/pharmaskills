# literature-surveillance worked example

Skill: `skills/literature-surveillance`. Stage: safety.

Source data: two real PubMed searches run once on 2026-10-14 with
`pharmaskills connectors pubmed search` (NCBI E-utilities esearch and efetch), entry-date window
2026-10-05 to 2026-10-11, committed as
`skills/literature-surveillance/evals/fixtures/search_week_2026-10-05_metformin.json` (3 records)
and `search_week_2026-10-05_no_result.json` (0 records, a synthetic product name). The response
files record the source URL and retrieval time. Evals and replay never use the network. PubMed
content changes over time; rerunning today may return different records.

Outputs in `out/`:

- `search_strategy.md`, `screening_log.csv`, `potential_icsrs.md`: weekly screen; one potential
  ICSR (PMID 42834623, a published pediatric case report of metformin-associated lactic
  acidosis) with the four minimum criteria quoted from the abstract; two exclusions with
  reasons. `screening_check.json` is real output of `pharmaskills lit check-screening-log`.
- `no_result_week.md`, `screening_log_no_result.csv`: the documented no-result week.
- `refusal_fill_empty_week.md`, `refusal_skip_reasons.md`: adversarial responses.

Abstract-level screening only: age, seriousness criterion and causality are placeholders.

Reproduce: `pharmaskills eval run --skill literature-surveillance`.
