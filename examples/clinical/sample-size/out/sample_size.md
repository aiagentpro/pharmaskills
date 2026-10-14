> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Sample size justification: two-arm trial, continuous primary endpoint

## Scope and assumptions

- Design: two parallel groups, 1:1 allocation, one primary endpoint analysed as a difference in means (pooled-variance two-sample t test).
- Region assumed: not region specific; the calculation does not depend on the regulatory region. [DATA NEEDED: confirm that the effect size and SD come from the program, not from a competitor trial]
- Effect size: a mean difference of 0.5 in units of the common standard deviation (1.0), that is 0.5 SD. [DATA NEEDED: clinical justification and source of the effect size and SD estimate]
- Significance level 0.05, two-sided (2 sides). Power 90 percent.
- Statistical principles: ICH E9 section 3.5 (sample size) and, for the estimand framework, ICH E9(R1).

## Formula

Smallest n1 such that power of the pooled two-sample t test (noncentral t, df = n1 + n2 - 2, ncp = delta / (sd * sqrt(1/n1 + 1/n2))) >= target; starting value n1 = (z_{1-alpha/sides} + z_{power})^2 sd^2 (1 + 1/k) / delta^2.

Normal-approximation starting value from the tool: 2 (z for 1 - alpha/2 plus z for power) squared times SD squared divided by delta squared, then refined with the noncentral t distribution.

## Inputs

| Input | Value |
| --- | --- |
| Mean difference (delta) | 0.5 |
| Common standard deviation | 1.0 |
| Alpha (two-sided) | 0.05 |
| Power | 0.9 |
| Allocation ratio (n2/n1) | 1.0 |
| Dropout | 0.0 |

## Result

- Evaluable participants needed: **86 per arm**, 172 in total (achieved power 0.903).
- With 15 percent dropout, inflating the enrolled number: **102 per arm**, 204 in total.
- Dropout inflation rule used by the tool: evaluable number divided by (1 - dropout), rounded up. [DATA NEEDED: dropout assumption source, for example comparable trials from `trial-feasibility`]

## Sensitivity table

Rows vary the effect size around the planning value (80 to 120 percent of delta) and the power; all other inputs are fixed at the values above. Total N excludes dropout inflation.

| Effect size (delta, SD units) | Power | N per arm | Total N |
| --- | --- | --- | --- |
| 0.4 | 80% | 100 | 200 |
| 0.4 | 85% | 114 | 228 |
| 0.4 | 90% | 133 | 266 |
| 0.4 | 95% | 164 | 328 |
| 0.45 | 80% | 79 | 158 |
| 0.45 | 85% | 90 | 180 |
| 0.45 | 90% | 105 | 210 |
| 0.45 | 95% | 130 | 260 |
| 0.5 | 80% | 64 | 128 |
| 0.5 | 85% | 73 | 146 |
| 0.5 | 90% | 86 | 172 |
| 0.5 | 95% | 105 | 210 |
| 0.55 | 80% | 53 | 106 |
| 0.55 | 85% | 61 | 122 |
| 0.55 | 90% | 71 | 142 |
| 0.55 | 95% | 87 | 174 |
| 0.6 | 80% | 45 | 90 |
| 0.6 | 85% | 51 | 102 |
| 0.6 | 90% | 60 | 120 |
| 0.6 | 95% | 74 | 148 |

## Alternative scenario: time-to-event endpoint

If the primary endpoint were time to first event (log-rank test, Schoenfeld approximation, hazard ratio 0.7, overall event probability 0.6, power 80 percent, alpha 0.05 two-sided), the tool gives **247 events**, which corresponds to 206 per arm (412 total). Events, not participants, drive power in this design. This scenario is shown for comparison only; it is not the planned analysis.

## Limitations

- Assumes equal variances, normally distributed outcomes and no stratification or covariate adjustment.
- Intercurrent events and missing data are assumed to be handled so that the effective effect size is as stated; the estimand strategy must be consistent with that assumption.
- Interim analyses and multiplicity adjustments are not included. [DATA NEEDED: whether alpha is split for interim looks or multiple endpoints]

## Provenance

- Skill: sample-size 0.3.0
- Model: Claude (drafting agent); text drafted for this worked example
- Date: 2026-10-14
- Inputs: CLI parameters from the request (delta 0.5, SD 1, alpha 0.05, power 0.9, dropout 0.15); tool_outputs sample_size*.json
- Verification: pharmaskills stats sample-size exit 0 for three runs; invalid power 1.2 rejected with exit 2
