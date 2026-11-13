> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Risk-based quality management plan: PSK-201-DM2-01

## 1 Purpose and scope

This plan applies ICH E6(R3) quality management and ICH E8(R1) quality by design to protocol
PSK-201-DM2-01 (synthetic example, draft 0.1). It identifies what is critical to quality, ranks the
risks, and sets controls, key risk indicators (KRIs), quality tolerance limits (QTLs) and a
monitoring strategy. Region assumed: United States (21 CFR 312 and 21 CFR 50, 56) with ICH E6(R3)
principles; EU CTR 536/2014 and local requirements are not covered.

## 2 Critical to quality factors

| CtQ factor | Why it matters | Protocol source |
| --- | --- | --- |
| Primary endpoint data (HbA1c change from baseline at week 12) | the primary estimand depends on a complete, in-window, evaluable week 12 value | sections 3.1, 8.1 |
| Eligibility (HbA1c 7.5 to 10.0 percent, stable metformin) | defines the estimand population | section 5.1 |
| Randomisation and blinding | protects against bias | section 6.3 |
| Treatment adherence and rescue medicine | intercurrent events handled in the estimand | sections 6.4, 6.5 |
| Informed consent | participant protection | section 10.2 |
| Safety reporting (adverse events, hypoglycaemia) | participant protection | sections 8.2, 8.3 |
| Data integrity | reliability of the results | section 10.3 |

## 3 Risk assessment

The register `risk_register.csv` holds 10 risks. Each is rated for likelihood, impact and
detectability (low, medium, high) and has a mitigation. Three risks affect primary endpoint
data and each has a QTL (R01, R02, R03). Highest priority: R01 (missing week 12 HbA1c), because
missing primary data directly erodes the evaluable numbers behind the sample size (86 per arm
evaluable, 102 enrolled, protocol section 10.11).

## 4 Risk controls

| Risk id | Control | Type | Owner |
| --- | --- | --- | --- |
| R01 | visit reminders, retrieved-dropout collection, window tracking | prevent and detect | [DATA NEEDED: owner] |
| R02 | eligibility value required in the randomisation system | prevent | [DATA NEEDED: owner] |
| R03 | central laboratory kit and window alerts | prevent and detect | [DATA NEEDED: owner] |
| R04 | rescue medicine form with threshold fields | detect | [DATA NEEDED: owner] |
| R05 to R10 | see the register | see the register | [DATA NEEDED: owner] |

## 5 Key risk indicators

| KRI | Risk ids | Data source | Frequency | Threshold | Action |
| --- | --- | --- | --- | --- | --- |
| Participants with no week 12 HbA1c | R01 | EDC and central laboratory data | [DATA NEEDED: review cadence] | site above the study median by a margin set by the study team [DATA NEEDED: margin] | contact site; consider on-site visit |
| Participants randomised outside HbA1c range | R02 | EDC | [DATA NEEDED: review cadence] | any occurrence | review eligibility process at the site |
| Out-of-window or unevaluable week 12 samples | R03 | central laboratory data | [DATA NEEDED: review cadence] | [DATA NEEDED: site threshold] | retrain; check kit supply |
| Rescue medicine use against thresholds | R04 | EDC | [DATA NEEDED: review cadence] | outside protocol thresholds [DATA NEEDED: thresholds, protocol 6.5] | clarify with the site |
| AE reporting rate per visit | R07 | EDC | [DATA NEEDED: review cadence] | well below the study average [DATA NEEDED: margin] | on-site safety reporting review |

## 6 Quality tolerance limits

| QTL | Parameter | Limit | Basis | Action when crossed |
| --- | --- | --- | --- | --- |
| Q1 | Participants with missing week 12 HbA1c | above 15 percent of randomised | the dropout assumed in the sample size (protocol section 10.11) | evaluate causes, document, discuss with statistician whether the power assumption still holds, corrective action |
| Q2 | Randomised participants not meeting the HbA1c inclusion criterion | above 5 percent | proposed, to be confirmed by the study team | review eligibility process and the estimand population |
| Q3 | Week 12 HbA1c out of window or unevaluable | above 10 percent of participants | proposed, to be confirmed by the study team | review laboratory logistics and window handling |

Only Q1 traces to a protocol number. Q2 and Q3 are proposals and must be agreed by the study
team before use.

## 7 Monitoring strategy

- Central monitoring: KRIs in section 5 reviewed on a cadence set by the study team, with
  statistical review of the primary endpoint data for missingness, window violations and outliers.
- Targeted on-site monitoring: visits triggered by a KRI breach, a QTL signal or a serious
  quality issue, not on a fixed calendar; scope is the CtQ factors (consent, eligibility, primary
  endpoint source data, rescue medicine, serious adverse events).
- Source data review is targeted at the CtQ factors rather than complete verification of all
  fields; the rationale is that the primary endpoint is measured centrally and collected on a
  small number of visits.
- Remote activities: query management, eligibility review before randomisation, training records.
- Frequency of on-site visits and number of sites: [DATA NEEDED: site list and monitoring budget].

## 8 Review, communication and reporting

The risk register, KRI and QTL results are reviewed at a cadence the study team sets
([DATA NEEDED: review cadence and forum]); QTL crossings are escalated to the sponsor quality
lead and documented with root cause and corrective action; the clinical study report describes
important deviations from QTLs (ICH E3). The register is re-baselined after protocol amendments.

## Verification

- `pharmaskills protocol check-risk-register out/risk_register.csv`: exit 0, 10 risks, 3 primary
  endpoint risks, 3 with a QTL (`risk_register_check.json`).
- Q1 equals the 15 percent dropout assumption in protocol section 10.11.

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
