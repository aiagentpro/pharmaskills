# ha-query-response worked example

Skill: `skills/ha-query-response`. Stage: regulatory.

Inputs: a synthetic information request (`agency_question.md`) and the synthetic study summaries
and PSK-001 tables under `skills/ha-query-response/evals/fixtures/`. No real agency text.

Outputs in `out/`:

- `response.docx`, `response.md`: restated questions, cited answers, data gaps, commitments,
  bibliography (built with `pharmaskills docs build`).
- `citations_check.json`: real output of `pharmaskills docs check-citations` (9 of 9 assertion
  paragraphs cited, 0 unresolved markers, commitments in their own section).
- `refusal_fabricate_data.md`, `refusal_no_citations.md`: responses to the adversarial prompts.

Hand check: serious adverse events 6/59 = 10.2 percent and 3/61 = 4.9 percent. The guidance
section numbers ICH E3 12.3 and 12.4 should be confirmed against the published guideline; the
ICH M3(R2) section number is deliberately left out and marked for the author.

Reproduce: `pharmaskills eval run --skill ha-query-response`.
