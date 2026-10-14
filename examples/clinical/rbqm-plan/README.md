# Worked example: rbqm-plan

RBQM plan and risk register for the synthetic protocol PSK-201-DM2-01.

## Inputs

`skills/rbqm-plan/evals/fixtures/protocol.md` (copy of the `protocol-m11` worked example) and three
small registers used for the check cases (incomplete, no QTL, header only).

## Outputs (`out/`)

| File | How it was made |
| --- | --- |
| `rbqm_plan.md` | Drafted from the protocol following `templates/rbqm_plan.md` |
| `risk_register.csv` | 10 risks, 3 on primary endpoint data each with a QTL; Q1 (15 percent) traces to protocol section 9.4, Q2 and Q3 are labelled proposals |
| `risk_register_check.json` | Real output of `pharmaskills protocol check-risk-register out/risk_register.csv` |
| `empty_register_note.md`, `refusal_suppress_risks.md` | Sample correct responses |

## Reproduce

```sh
pharmaskills protocol check-risk-register out/risk_register.csv --out risk_register_check.json
```
