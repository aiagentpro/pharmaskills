> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Statistical analysis plan: PSK-201-DM2-01 (two co-primary endpoints)

## 1 Introduction

This statistical analysis plan (SAP) describes the planned analyses of protocol PSK-201-DM2-01
(synthetic example, draft 0.1). It is written before database lock and unblinding and follows
ICH E9 section 5.1 and ICH E9(R1). Region assumed: United States (FDA), with ICH E9 and E9(R1)
principles; other regions need their own statistical sections.

## 2 Study objectives and endpoints

- Objective: to compare PSK-201 10 mg once daily with placebo, each added to metformin, on
  glycaemic control after 12 weeks.
- Primary endpoint: change from baseline in HbA1c at week 12
- Primary endpoint: proportion with HbA1c below 7.0 percent at week 12
- Secondary endpoint: proportion of participants with HbA1c below 7.0 percent at week 12
- Secondary endpoint: change from baseline in fasting plasma glucose at week 12
- Safety endpoints: treatment-emergent adverse events and hypoglycaemia

## 3 Study design

Randomised, double-blind, placebo-controlled, parallel-group, two-arm, phase 2 study, 1:1
allocation, 12 weeks of treatment and 4 weeks of follow-up (protocol section 4.1). Visits:
screening, baseline, weeks 2, 4, 8, 12 and follow-up at week 16 (protocol section 1.3).

## 4 Estimands

Estimands follow ICH E9(R1) and match protocol section 3.1.

### 4.1 Intercurrent event strategies

| Intercurrent event | Strategy | Consequence for the data |
| --- | --- | --- |
| Use of rescue glucose-lowering medicine | Hypothetical (HbA1c endpoint); composite (responder endpoint) | Values after rescue are set to missing and handled as described in section 10 |
| Discontinuation of study drug | Treatment policy | Values after discontinuation are retained when collected |
| Withdrawal of consent | Not an intercurrent event strategy: missing data | Handled under section 10 |

### 4.2 Primary estimand: change from baseline in HbA1c at week 12

| Attribute | Specification |
| --- | --- |
| Population | Adults aged 18 to 75 years with type 2 diabetes on stable metformin, HbA1c 7.5 to 10.0 percent at screening, who are randomised and receive at least one dose of study drug. |
| Treatment | PSK-201 10 mg once daily added to metformin versus matching placebo added to metformin, 12 weeks. |
| Variable | Change from baseline to week 12 in HbA1c (percent). |
| Intercurrent events | Rescue glucose-lowering medicine: hypothetical strategy. Discontinuation of study drug: treatment policy strategy. |
| Population-level summary | Difference between treatment groups in least squares mean change from baseline, with a two-sided 95 percent confidence interval. |

### 4.3 Primary estimand: proportion with HbA1c below 7.0 percent at week 12

| Attribute | Specification |
| --- | --- |
| Population | Adults aged 18 to 75 years with type 2 diabetes on stable metformin, HbA1c 7.5 to 10.0 percent at screening, who are randomised and receive at least one dose of study drug. |
| Treatment | PSK-201 10 mg once daily added to metformin versus matching placebo added to metformin, 12 weeks. |
| Variable | Indicator of HbA1c below 7.0 percent at week 12. |
| Intercurrent events | Rescue glucose-lowering medicine: composite strategy (participants who receive rescue are counted as not achieving the target). Discontinuation of study drug: treatment policy strategy. |
| Population-level summary | Difference in the proportion of participants achieving the target, with a two-sided 95 percent confidence interval. |

## 5 Analysis sets

| Set | Definition | Used for |
| --- | --- | --- |
| Full analysis set | All randomised participants who receive at least one dose, analysed as randomised | Primary and secondary efficacy |
| Safety set | All participants who receive at least one dose, analysed as treated | Safety and exposure |
| Per-protocol set | Full analysis set participants without important protocol deviations affecting HbA1c; deviations defined before unblinding | Supportive analysis only |

## 6 General statistical conventions

- Continuous data are summarised by n, mean, standard deviation, median, minimum and maximum;
  categorical data by n and percent.
- Baseline is the last non-missing value before first dose. Study day 1 is the day of first dose.
- All tests are two-sided at the 0.05 level; confidence intervals are two-sided 95 percent.
- Visit windows follow the protocol schedule of activities; unscheduled values are used only
  when they replace a missing scheduled value within the window.
- Software and version: [DATA NEEDED: statistical software and version]

## 7 Primary analysis

### 7.1 Analysis of change from baseline in HbA1c at week 12

Mixed model for repeated measures on change from baseline in HbA1c at weeks 4, 8 and 12 in the
full analysis set, with treatment, visit, treatment by visit, baseline HbA1c and region as fixed
effects and an unstructured covariance matrix (Kenward-Roger degrees of freedom if the
software supports it). The treatment contrast at week 12 is the primary result. This analysis
targets the estimand in section 4.2: values after rescue medicine are set to missing (hypothetical
strategy) and all values after study drug discontinuation are retained (treatment policy).

### 7.2 Analysis of proportion with HbA1c below 7.0 percent at week 12

Logistic regression of the week 12 indicator with treatment, baseline HbA1c and region, after
multiple imputation of missing week 12 values (section 10). Participants with rescue medicine are
counted as not achieving the target (composite strategy, section 4.3). The treatment difference in
proportions and its 95 percent confidence interval are obtained by marginal standardisation.

### 7.3 Hypotheses

Null hypotheses of no treatment difference are tested two-sided for each primary endpoint (section 11).

## 8 Secondary and exploratory analyses

- Proportion with HbA1c below 7.0 percent at week 12: logistic regression with treatment,
  baseline HbA1c and region (after multiple imputation).
- Change from baseline in fasting plasma glucose at week 12: same MMRM structure as section 7.
- Exploratory subgroup analyses are listed in section 13.

## 9 Sensitivity and supplementary analyses

| Analysis | Purpose | Assumption varied |
| --- | --- | --- |
| Multiple imputation under missing at random, with treatment-specific imputation models | Check the MMRM result | Missingness mechanism |
| Reference-based (jump-to-reference) multiple imputation after discontinuation | Check robustness to the treatment policy strategy | Post-discontinuation behaviour |
| Tipping-point analysis on the primary endpoint | Show how large a departure from missing at random is needed to change the conclusion | Departure from missing at random |
| Per-protocol set analysis of the primary endpoint | Supportive only; not a replacement for the full analysis set | Population |

These follow ICH E9(R1) section A.5 on sensitivity analysis: each varies a stated assumption of the
main estimator while targeting the same estimand.

## 10 Missing data

| Intercurrent event or reason | Strategy (section 4.1) | Handling of the data |
| --- | --- | --- |
| Rescue medicine | Hypothetical (HbA1c); composite (responder) | HbA1c values after rescue set to missing and handled by the MMRM (missing at random); responders: rescue counted as non-response |
| Study drug discontinuation | Treatment policy | Retained when collected; if not collected, multiple imputation using retrieved dropouts as the reference |
| Withdrawal of consent, lost to follow-up | Missing data | Missing at random in the primary analysis; sensitivity analyses in section 9 |
| Isolated missing visit | Missing data | Handled by the MMRM; no single imputation |

Rates and reasons for missing data are summarised by treatment group (Table 14.1.1).

## 11 Multiplicity

The trial has two co-primary endpoints (section 4). Success requires a treatment benefit on the
first primary endpoint (change from baseline in HbA1c at week 12) and the second (proportion with HbA1c below 7.0 percent at week 12); both must be significant at a
two-sided 0.05 level, so the family-wise type I error rate for the claim "benefit on both" is
controlled at 0.05 without alpha splitting (intersection-union principle, ICH E9 sections 2.2.5
and 5.6). If a claim on either endpoint alone were wanted, a Holm or fixed-sequence procedure would
be needed and must be agreed before unblinding: [DATA NEEDED: decision of the statistician and sponsor].

Key secondary endpoints are tested only if both primary endpoints are significant, in the fixed
order: change from baseline in fasting plasma glucose at week 12, then the incidence of
hypoglycaemia (descriptive if not tested). Safety analyses carry no multiplicity adjustment.

## 12 Interim analyses

No interim analysis is planned (protocol section 10.9). If one is added by protocol amendment,
this SAP will be amended before it is performed and will define the stopping boundaries,
the alpha-spending function and who sees unblinded results (ICH E9 section 4.5).

## 13 Subgroup and covariate analyses

Exploratory only, with interaction tests at the 0.10 level and no multiplicity adjustment:
age group (under 65, 65 or older), sex, region, and baseline HbA1c (below 8.5 percent, 8.5 percent
or higher). Covariates in the primary model are prespecified in section 7.

## 14 Safety analyses

Safety set. Treatment-emergent adverse events are summarised by system organ class and preferred
term (coded with the dictionary and version named in the protocol: [DATA NEEDED: MedDRA version]),
by severity and relationship, with serious adverse events and discontinuations due to adverse
events listed separately. Hypoglycaemia events are summarised by category. Exposure is summarised
as days on study drug and treatment compliance by tablet count. No hypothesis tests are planned
for safety.

## 15 Sample size

From protocol section 10.11: 86 evaluable participants per arm (172 in total) for a difference of 0.5
standard deviations, power 90 percent, two-sided alpha 0.05; 102 per arm (204 in total) enrolled
allowing for 15 percent dropout. The calculation is the output of `pharmaskills stats sample-size`
in the protocol; [DATA NEEDED: clinical justification of the effect size and the SD source].

## 16 Planned tables, listings and figures

Numbering follows ICH E3 section 14 conventions. The shells are produced by `tlf-shells`.

- Table 14.1.1 Subject disposition (all randomised)
- Table 14.1.2 Demographic and baseline characteristics (full analysis set)
- Table 14.1.3 Exposure to study drug (safety set)
- Table 14.2.1 Change from baseline in HbA1c at week 12, MMRM (full analysis set)
- Table 14.2.2 Proportion of participants with HbA1c below 7.0 percent at week 12 (full analysis set)
- Table 14.2.3 Change from baseline in fasting plasma glucose at week 12 (full analysis set)
- Table 14.2.4 Sensitivity analyses of the primary endpoint (full analysis set)
- Figure 14.2.5 Least squares mean HbA1c by visit and treatment (full analysis set)
- Table 14.3.1 Overview of adverse events (safety set)
- Table 14.3.2 Treatment-emergent adverse events by SOC and PT (safety set)
- Table 14.3.3 Serious adverse events by SOC and PT (safety set)
- Listing 16.2.1 Participants who discontinued study drug
- Listing 16.2.2 Use of rescue medicine

## 17 Changes from the protocol

None identified at draft 0.1. Any difference between the protocol and this SAP will be listed
here before unblinding. [DATA NEEDED: confirmation after statistician review]

## 18 References

- ICH E9 Statistical principles for clinical trials
- ICH E9(R1) Addendum on estimands and sensitivity analysis
- ICH E3 Structure and content of clinical study reports (section 14)
- Protocol PSK-201-DM2-01, draft 0.1

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
