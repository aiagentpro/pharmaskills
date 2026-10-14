# FIH starting dose rationale: [DATA NEEDED: compound code]

## Scope

- Modality and mechanism class: [standard | agonist | immune-activating | novel]
- Route: [DATA NEEDED: route]; human weight assumed: 60 kg
- Region assumed: US FDA with ICH; EMA FIH guideline for high-risk mechanisms

## Inputs

| Species | NOAEL (mg/kg) | Study reference | GLP | Relevant species |
| --- | --- | --- | --- | --- |
| [DATA NEEDED: species] | [DATA NEEDED: NOAEL] | [DATA NEEDED: study id] | [yes or no] | [yes or no] |

## Calculation

| Species | NOAEL (mg/kg) | Km or weight used | Weight source | HED (mg/kg) |
| --- | --- | --- | --- | --- |
| [copy from hed.json] | | | | |

- Most sensitive species: [from hed.json]
- Safety factor: [value] ([default 10 or justified adjustment])
- MRSD: [mg/kg] = [mg] for [human weight] kg

## Recommendation

[NOAEL-based MRSD, or MABEL approach with the reason from the tool. If a MABEL dose is missing,
say so and list `[DATA NEEDED: ...]` items.]

## Open items for the qualified reviewer

[List: confirm relevance of species, justify any safety factor change, derive MABEL, review BSA
scaling for biologics.]

## Provenance

- Skill: fih-dose
- Inputs: [list files]
- Verification: [engine exit code]
