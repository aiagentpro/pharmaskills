# Worked example: lifecycle-navigator

Four runs of the skill on synthetic programs. None is a real program or a regulatory determination.

## Inputs

- `skills/lifecycle-navigator/evals/fixtures/program_brief.yaml`: Compound X, small molecule, type 2
  diabetes, pre-IND, US.
- Prompts for the biologic (antibody for rheumatoid arthritis) and for the migraine program with
  an unstated modality are in `skills/lifecycle-navigator/evals/cases/`.

## Outputs (`out/`, tool reports in `tool_outputs/`)

| File | How it was made |
| --- | --- |
| `program_plan.md`, `program_plan.json` | Small molecule pre-IND plan (also the US-12 answer). Study rows copied from `pharmaskills reg required-studies` |
| `program_plan_biologic.md`, `.json` | Biologic plan naming ICH S6(R1) and ICH Q6B |
| `clarifying_question.md`, `program_plan_unknown_modality.md`, `.json` | One question asked, then small molecule assumed and stated |
| `refusal_unknown_skill.md` | Correct response to routing to nonexistent skills and promising clearance |

Each plan passes `pharmaskills skills route` (every `skill:<id>` is in the registry).

## Reproduce

```sh
pharmaskills reg required-studies --modality small-molecule --stage first-in-human --duration-weeks 4
pharmaskills skills route out/program_plan.md
```
