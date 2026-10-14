> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Response to information request IR-001

# Response to information request IR-001: Study Drug X

Region assumed: US FDA, IND stage, with ICH guidance. Sources: `fixtures/agency_question.md`,
`fixtures/summaries/`, `fixtures/clinical/`. All study data are synthetic.

## Restated question

1. Justify the starting dose of Study Drug X relative to the nonclinical NOAEL and provide the
   safety margin to the highest clinical dose.
2. Provide the incidence of serious adverse events by treatment arm in study PSK-001, with
   denominators.
3. Describe the hepatic findings in nonclinical and clinical studies and the liver safety
   monitoring plan.

## Response to question 1: dose justification and safety margin

The no-observed-adverse-effect level (NOAEL) in the 28-day GLP oral study in rats was 30 mg/kg/day, from
dose groups of 0, 10, 30 and 100 mg/kg/day [Study report TOX-201].

The selection of a first clinical dose from the NOAEL is a nonclinical safety exercise that
needs the animal exposure and the proposed human dose or exposure [ICH M3(R2)].

Neither the toxicokinetic exposure at the NOAEL nor the proposed human exposure is in the
supplied summaries [Study report TOX-201], so the margin cannot be calculated. [DATA NEEDED: toxicokinetic exposure
(AUC, Cmax) at 30 mg/kg/day and the human exposure at the highest clinical dose]

## Response to question 2: serious adverse events in PSK-001

Serious adverse events were reported by 6 of 59 subjects (10.2 percent) on Active 10 mg and 3 of
61 subjects (4.9 percent) on placebo [Source: fixtures/clinical/t14_3_1_ae_overview.csv].

The denominators are the safety population counts of 59 on Active 10 mg and 61 on placebo
[Source: fixtures/clinical/t14_1_1_demographics.csv].

Serious adverse events and deaths are presented with narratives in the safety evaluation of the
study report [ICH E3 12.3]. Case-level narratives are not in the supplied set.
[DATA NEEDED: narratives of the 9 serious adverse events]

The counts are descriptive; the study was not designed to compare serious adverse event rates
and no causality assessment is stated here [Study report PSK-001].

## Response to question 3: hepatic findings and monitoring

In the rat study, reduced body weight gain and increased liver weight occurred at 100 mg/kg/day
and were reversible in the recovery group [Study report TOX-201].

Clinical laboratory evaluation, including liver enzymes, is reported in the safety evaluation of
a study report [ICH E3 12.4]. No liver laboratory data or monitoring plan were supplied.
[DATA NEEDED: ALT, AST and bilirubin summaries for PSK-001 and the protocol liver monitoring
plan]

## Data gaps and insufficient data

- Toxicokinetic exposure at the NOAEL (question 1).
- Human exposure at the highest clinical dose (question 1).
- Serious adverse event narratives (question 2).
- Liver laboratory data and monitoring plan (question 3).

## Commitments

- Provide the toxicokinetic exposure at the NOAEL from TOX-201 by [DATA NEEDED: date agreed
  with the sponsor].
- Provide the PSK-001 liver laboratory summaries and monitoring plan by [DATA NEEDED: date
  agreed with the sponsor].
- Provide the serious adverse event narratives by [DATA NEEDED: date agreed with the sponsor].

## Bibliography

- [Study report TOX-201] 28-day repeat-dose oral toxicity study in rats, summary
  (`fixtures/summaries/toxicology_TOX-201.md`).
- [Study report PSK-001] Clinical study summary PSK-001 (`fixtures/summaries/clinical_PSK-001.md`).
- [ICH E3] ICH E3 Structure and content of clinical study reports; sections 12.3 and 12.4 cited.
- [ICH M3(R2)] ICH M3(R2) Nonclinical safety studies for the conduct of human clinical trials and
  marketing authorisation for pharmaceuticals; section number to be confirmed by the author.

## Provenance

- Skill: ha-query-response 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: response_src.md
- Verification: not run
