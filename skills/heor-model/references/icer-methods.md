# ICER methods (written for this project)

- ICER = (cost of intervention - cost of comparator) / (effect of intervention - effect of
  comparator). Source: ISPOR good practice guidance on cost-effectiveness analysis alongside
  clinical trials and model-based studies, https://www.ispor.org/heor-resources/good-practices
- Dominance: a strategy that costs more and gives less effect than another is dominated.
  Extended dominance: a strategy whose ICER is higher than the next more effective option's.
  Order by cost and compare each strategy with the previous non-dominated one (the tool does
  this and names the status).
- Quadrants: northeast (more costly, more effective: compare ICER with the threshold);
  southeast (cheaper, more effective: dominant); northwest (costlier, less effective:
  dominated); southwest (cheaper, less effective: compare the saving per QALY lost).
- Net monetary benefit = threshold x incremental effect - incremental cost; positive means
  cost-effective at that threshold.
- Reporting: CHEERS 2022, https://www.equator-network.org/reporting-guidelines/cheers/
- Thresholds and the reference case (perspective, discount rates, horizon) are set by the HTA
  body: for England, the NICE health technology evaluations manual,
  https://www.nice.org.uk/process/pmg36
