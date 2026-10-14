# Weekly release cadence, weeks 2 to 6

Goal: keep a steady, honest stream of small releases driven by issues, and publish a benchmark
update whenever a measured number changes. Rules for every release: tag, changelog entry,
regenerate docs (`make docs`), re-run the benchmark commands and commit the new
`bench/results/<date>/` files before quoting any number, and never quote a number that has no
result file. Do not claim CORE conformance until a CORE run is committed.

| Week | Focus | Release content | Communication |
| --- | --- | --- | --- |
| 2 | Triage and fixes | Fixes from install and first-run issues (v1.0.1); verify install commands on each platform; correct citations reported by users | PHUSE and PharmaSUG forums, r/biotech, r/bioinformatics, CDISC community, Chinese developer channels |
| 3 | SDTM breadth | The most requested SDTM domain beyond the current seven (from issues), with a gold spec, tests and a benchmark row | Short post with the new benchmark row |
| 4 | CORE and ADaM | Run CDISC CORE where a rules cache is available and publish the result separately from native results; next ADaM dataset most requested | Benchmark update post if CORE results exist |
| 5 | Skills from issues | One or two new skills or major skill improvements chosen from issue votes, each with eval cases and an example | Release notes thread |
| 6 | Model comparison | Run model-mode evals for the current frontier models, record model names, publish per-model pass rates | Benchmark update per model release |

## Standing weekly routine

1. Monday: triage issues and discussions, label `skill-request`, `citation`, `bug`.
2. Midweek: implement, test (`make check`), regenerate docs.
3. Thursday: tag and release; update the catalogue and README via `make docs`.
4. Friday: one short post with the change and any new measured number.

## Metrics to watch (directional only)

Stars, install failures reported, skills requested, citation corrections received, and
organisations that say publicly they use it. Do not publish targets as achieved.
