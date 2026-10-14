# ICH Q1E shelf-life evaluation (written for this project)

Source: ICH Q1E Evaluation of stability data, step 4, 2003,
https://database.ich.org/sites/default/files/Q1E_Guideline.pdf

- Regression of the attribute on time per batch; the shelf life is where the one-sided 95 percent
  confidence bound meets the acceptance criterion (Q1E, data evaluation section and Appendix A; lower
  bound for decreasing attributes such as assay, upper for increasing ones such as degradants).
- Poolability: batches may be pooled when slopes and intercepts do not differ at the 0.25
  significance level (Q1E Appendix A, test of batch similarity). The tool tests
  slopes first, then intercepts, and recommends a scenario: pooled, common slope or separate.
- Extrapolation: with long-term data the claim may exceed the observed period by up to
  twice the period and up to 12 months beyond it, only when the conditions are met: no
  significant change at accelerated, little variability, and a supporting mechanism
  (Q1E, extrapolation section). The tool reports the limit as min(2 x data period, data
  period + 12 months).
- The calculation is a screening of the data; the proposed claim is a decision of the sponsor.
