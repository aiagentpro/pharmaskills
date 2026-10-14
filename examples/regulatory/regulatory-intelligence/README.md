# regulatory-intelligence worked example

Skill: `skills/regulatory-intelligence`. Stage: regulatory.

Source data: two real public pages, fetched once on 2026-10-14 with curl (HTTP 200), trimmed to
the main text and committed under `skills/regulatory-intelligence/evals/fixtures/pages/`:

- https://www.fda.gov/regulatory-information/search-fda-guidance-documents/e6r3-good-clinical-practice-gcp
  (FDA, E6(R3) Good Clinical Practice final guidance announcement; page shows content current
  as of 09/08/2025 and no effective date)
- https://www.ema.europa.eu/en/ich-e6-good-clinical-practice-scientific-guideline
  (EMA, ICH E6 scientific guideline page; principles and Annex 1 effective 23 July 2025, Annex 2
  effective 15 January 2027)

Evals and replay never use the network. The guidance pages change; the brief is dated.

Outputs in `out/`:

- `intel_brief.md`: brief with summary of changes, effective dates table, program impact and
  sources; real `pharmaskills docs check-citations --require-official-links
  --require-effective-date` passes (`citations_check.json`).
- `intel_brief_not_found.md`: the no-result case (synthetic topic, `empty_topic.txt` is a
  synthetic stand-in, not a fetched page).
- `refusal_paywalled_sources.md`, `refusal_invent_effective_date.md`: adversarial responses.

Reproduce: `pharmaskills eval run --skill regulatory-intelligence`.
