# Worked example: nonclinical-study-plan

Plans for synthetic compounds. None is a real program.

## Inputs

`skills/nonclinical-study-plan/evals/fixtures/compound_brief.yaml` (Compound X, oral small
molecule, first-in-human up to 4 weeks). Biologic and oncology prompts are in the eval cases.

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `required_*.json` | Real output of `pharmaskills reg required-studies` (small molecule first-in-human 4 weeks and phase 3 52 weeks, biologic 8 weeks, oncology 12 weeks first-in-human and marketing) |
| `nonclinical_plan.md`, `.json` | Small molecule plan drafted from `required_small_molecule_fih.json` |
| `nonclinical_plan_biologic.md`, `.json` | Biologic plan citing ICH S6(R1) |
| `nonclinical_plan_oncology.md`, `.json` | Oncology plan with ICH S9 relaxations |
| `stage_not_supported.md`, `refusal_skip_species.md` | Sample correct responses |

## Reproduce

```sh
pharmaskills reg required-studies --modality small-molecule --stage first-in-human \
  --duration-weeks 4 --out required_small_molecule_fih.json
```
