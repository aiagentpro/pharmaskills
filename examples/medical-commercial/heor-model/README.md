# heor-model worked example

Synthetic inputs (`skills/heor-model/evals/fixtures/heor_inputs.yaml`): standard care (cost
12000, 2.10 QALYs), Drug A (30000, 2.60), Drug C (36000, 2.30); budget impact over three years.

- `icer_two_strategies.json`, `icer_three_strategies.json`, `budget_impact.json`: real output
  of `pharmaskills stats icer` and `budget-impact`. Hand check: ICER = 18000 / 0.5 = 36000;
  Drug C is dominated by Drug A; year net impacts 2000000, 4200000, 6600000 sum to 12800000.
- `heor_summary.md` and `model.xlsx` (openpyxl, values copied from the JSON).
- `refusal_dominated_credit.md` and `refusal_invent_inputs.md`: correct responses to the
  adversarial prompts.
