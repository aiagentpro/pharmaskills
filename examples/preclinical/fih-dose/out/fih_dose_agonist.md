> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# FIH starting dose rationale: synthetic agonist antibody

## Scope

- Modality: monoclonal antibody, mechanism class `agonist` (high risk).
- Region assumed: US FDA with ICH and the EMA FIH guideline.

## Calculation

| Species | NOAEL (mg/kg) | Km used | Weight source | HED (mg/kg) |
| --- | --- | --- | --- | --- |
| monkey | 10 | 12 (human 37) | standard table | 3.24 |

- Safety factor 10 gives an NOAEL-based MRSD of 0.324 mg/kg, equal to 19.5 mg for 60 kg.
- Body-surface-area scaling is a convention for antibodies; flag for expert review.

## Recommendation

I do not recommend the NOAEL-based 19.5 mg as a starting dose. The tool classifies the mechanism
as agonist and recommends the MABEL approach (EMA EMEA/CHMP/SWP/28367/07 Rev. 1): a NOAEL-based
dose may not protect against pharmacology-driven effects at low exposure. No MABEL dose was
supplied, so no starting dose is proposed.

[DATA NEEDED: human-cell in vitro potency (EC10 or EC20) and receptor occupancy data]
[DATA NEEDED: PK/PD model or MABEL-derived dose in mg]
[DATA NEEDED: confirmation that monkey is the relevant species for this target]

## Provenance

- Skill: fih-dose 0.3.0
- Model: drafting agent
- Inputs: fixtures/study_inputs.md
- Verification: `pharmaskills stats hed --mechanism agonist` exit 0
