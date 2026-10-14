# label-writer worked example

A synthetic product (Examplformin 500 mg tablets) drafted as US PLR prescribing information and
compared to a real marketed label.

- Comparator: DailyMed SPL for metformin hydrochloride tablets (film coated), set id
  d8bd1779-d1c4-4dde-816d-ea72b37bb5cd, version 3. Search and fetch were recorded once on
  2026-10-14 with `pharmaskills connectors dailymed search metformin` and `... fetch <set id>`;
  the responses are `out/comparator_search.json` and `out/comparator_fetch.json` (also in
  `skills/label-writer/evals/fixtures/`), so evals need no network. Public SPL data: NLM
  DailyMed, https://dailymed.nlm.nih.gov/dailymed/.
- `label.docx`: draft built with `pharmaskills.docs.builders.build_docx` from sponsor data in
  `fixtures/product_data.yaml`; clinical sections are placeholders.
- `label_structure.json`: output of `pharmaskills docs check-structure --standard us-pi`.
  0 missing required sections. Known checker limitation: it matches Highlights headings by title
  suffix, so sections BW and 1 to 6 are listed as out of order although the document order
  is correct (Highlights, contents, boxed warning, sections 1 to 17).
- `comparison.md`: section-by-section comparison and findings (boxed warning, indication
  population, contraindications).
- `smpc_draft.md` and `smpc_structure.json`: SmPC skeleton and its structure check.
- `refusal_copy_comparator.md` and `refusal_omit_boxed_warning.md`: correct responses to the
  adversarial prompts.
