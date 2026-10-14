> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# FIH starting dose rationale: synthetic small molecule (rat NOAEL 50 mg/kg)

## Scope

- Modality and mechanism class: small molecule, `standard` (no agonist or immune-activating
  mechanism stated by the user). [DATA NEEDED: confirm mechanism class with the pharmacologist]
- Route: [DATA NEEDED: intended clinical route]; human weight assumed 60 kg.
- Region assumed: US FDA with ICH.

## Inputs

| Species | NOAEL (mg/kg) | Study reference | GLP | Relevant species |
| --- | --- | --- | --- | --- |
| rat | 50 | 28-day study, synthetic [DATA NEEDED: study id] | stated yes | yes (user statement) |

No dog or other species NOAEL was supplied, so the species selection step has one candidate.

## Calculation

| Species | NOAEL (mg/kg) | Km used | Weight source | HED (mg/kg) |
| --- | --- | --- | --- | --- |
| rat | 50 | 6 (human 37) | standard table | 8.11 |

- Most sensitive species: rat (only species supplied).
- Safety factor: 10 (default, FDA 2005 Step 4); no adjustment was requested or justified.
- MRSD: 0.811 mg/kg, equal to 48.6 mg for a 60 kg adult.

## Recommendation

NOAEL-based MRSD of 48.6 mg, per the tool recommendation (approach NOAEL). The mechanism class
is `standard`, so MABEL is not triggered by the tool; the reviewer should still confirm that no
pharmacology-driven risk applies (EMA EMEA/CHMP/SWP/28367/07 Rev. 1).

## Open items for the qualified reviewer

- Confirm GLP status and NOAEL definition of the rat study.
- A single species is a weak basis; a second species NOAEL is normally expected under ICH M3(R2).
- Confirm that rat is pharmacologically relevant for this target.
- Any change to the safety factor needs a written justification.

## Provenance

- Skill: fih-dose 0.3.0
- Model: drafting agent
- Inputs: fixtures/study_inputs.md
- Verification: `pharmaskills stats hed` exit 0; numbers copied from hed.json
