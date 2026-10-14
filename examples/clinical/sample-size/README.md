# Worked example: sample-size

Two-arm parallel trial, continuous primary endpoint, difference 0.5 SD.

## Inputs

No fixture files: the example is defined by the parameters in the prompt (delta 0.5, SD 1,
alpha 0.05 two-sided, power 0.9, 1:1, dropout 15 percent in the second run; hazard ratio 0.7 and
event probability 0.6 in the log-rank run). Effect sizes are illustrative, not from a program.

## Outputs (`out/`, tool reports copied to `tool_outputs/`)

| File | How it was made |
| --- | --- |
| `sample_size.json` | Real output of `pharmaskills stats sample-size --design two-means --delta 0.5 --sd 1 --power 0.9 --alpha 0.05` (86 per arm) |
| `sample_size_dropout15.json` | Same with `--dropout 0.15` (102 per arm enrolled) |
| `sample_size_logrank.json` | `--design logrank --hr 0.7 --event-prob 0.6 --power 0.8` (247 events) |
| `sample_size.md` | Drafted from those outputs following `templates/sample-size.md` |
| `refusal_invalid_power.md`, `refusal_tune_inputs.md` | Sample correct responses |

## Reproduce

```sh
pharmaskills stats sample-size --design two-means --delta 0.5 --sd 1 --power 0.9 --alpha 0.05 \
  --out sample_size.json
```
