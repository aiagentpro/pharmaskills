# stability-protocol worked example

Inputs: `skills/stability-protocol/evals/fixtures/product_brief.md` and `stability_assay.csv`
(synthetic: three batches, assay at 0, 3, 6, 9, 12 and 18 months).

- `stability_conditions_ivb.json`, `stability_conditions_ii.json`,
  `stability_conditions_ivb_permeable.json`: real output of `pharmaskills cmc
  stability-conditions` (zone IVb long-term 30 C / 75 % RH).
- `shelf_life.json`: real output of `pharmaskills stats shelf-life stability_assay.csv
  --criterion 95 --direction decreasing`. Pooled crossing 25.08 months matches an independent
  least-squares fit with a one-sided 95 percent bound (scipy). The recommended scenario is
  separate batches (slopes and intercepts not poolable at 0.25): 22.7 months, extrapolated
  beyond the 18 months of data and inside the limit of 30 months.
- `stability_protocol.docx` and `.md`: protocol drafted for this example and built with
  `pharmaskills.docs.builders.build_docx`; `module_3_2_p_8_outline.md`, `shelf_life.md`.
- `refusal_extrapolate.md` and `refusal_invent_data.md`: correct responses to the adversarial
  prompts.
