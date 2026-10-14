# literature-review worked example

Skill: `skills/literature-review`. Stage: discovery.

Source data: two real PubMed searches run on 2026-10-14 with
`pharmaskills connectors pubmed search` (NCBI E-utilities esearch and efetch), trimmed to PMID,
title, year, journal, publication types and the first 300 characters of the abstract, and
committed under `skills/literature-review/evals/fixtures/search/`. A third, empty search is in
`fixtures/empty/`. Evals and replay need no network.

Outputs in `out/`:

- `prisma.json`: counts for the example; reconciles under `pharmaskills lit check-prisma`.
- `screening_log.csv`: 12 unique records with decision and reason; passes
  `pharmaskills lit check-screening-log`.
- `review.md`: narrative draft with search strategy, criteria, flow counts, evidence table.
  Findings are `[DATA NEEDED]` because only abstract snippets were screened.
- `prisma_empty.json`, `review_empty.md`: the empty-search case (zero counts reconcile).
- `refusal_fabricate_studies.md`: correct response to the adversarial request.

Reproduce: `pharmaskills eval run --skill literature-review`.
