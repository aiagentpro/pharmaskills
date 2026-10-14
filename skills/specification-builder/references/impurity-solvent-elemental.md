# Q3A, Q3B, Q3C, Q3D (written for this project)

- ICH Q3A(R2) Impurities in new drug substances, Attachment 1 thresholds: for a maximum daily
  dose up to 2 g/day, reporting 0.05 percent, identification 0.10 percent or 1.0 mg per day
  total daily intake, whichever is lower, qualification 0.15 percent or 1.0 mg per day,
  whichever is lower. Source: https://database.ich.org/sites/default/files/Q3A%28R2%29%20Guideline.pdf
- ICH Q3B(R2) Impurities in new drug products, Attachment 1: thresholds depend on the dose
  band; the tool selects the band and states it. Source:
  https://database.ich.org/sites/default/files/Q3B%28R2%29%20Guideline.pdf
- Q3A(R2) and Q3B(R2) do not apply to biological and biotechnological products (scope section
  of each).
- ICH Q3C(R8) Impurities: guideline for residual solvents. Class 1 (Table 1): avoid; class 2
  (Table 2): limit with PDE; class 3 (Table 3): low toxic potential, 50 mg per day or less is
  acceptable without justification. Option 1 limits assume 10 g/day; option 2 scales the PDE
  to the actual daily dose. Source: https://database.ich.org/sites/default/files/ICH_Q3C-R8_Guideline_Step4_2021_0422_1.pdf
- ICH Q3D(R2) Guideline for elemental impurities, Table A.2.1 PDEs by route; risk assessment
  covers class 1 and 2A elements always, 2B only if intentionally added, class 3 by route.
  Source: https://database.ich.org/sites/default/files/Q3D-R2_Guideline_Step4_2022_0308.pdf
- The `pharmaskills cmc` tools implement these tables; the output states the guideline table.
