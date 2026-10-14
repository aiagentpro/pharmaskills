> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Cost-effectiveness and budget impact summary: Drug A versus standard care

## Summary

Drug A is more costly and more effective than standard care: incremental cost 18000 and incremental effect 0.5 QALYs give an ICER of 36000 per QALY, below the willingness-to-pay threshold of 50000 per QALY used here (net monetary benefit 7000 per patient). Drug C is dominated: it costs more than Drug A and gives fewer QALYs. Over three years the budget impact of Drug A uptake is 12800000 in total. These are draft results from supplied synthetic inputs, not a validated health economic model.

## Inputs

| Strategy | Cost per patient | QALYs per patient |
| --- | --- | --- |
| Standard care | 12000 | 2.10 |
| Drug C | 36000 | 2.30 |
| Drug A | 30000 | 2.60 |

- Perspective: payer (assumed; [DATA NEEDED: confirm perspective required by the target HTA body]).
- Currency: unspecified; costs and QALYs are per-patient totals supplied by the user, with no discounting applied by the tool ([DATA NEEDED: discount rate per the target HTA guidance]).
- Willingness-to-pay threshold: 50000 per QALY (user input; thresholds differ by HTA body, for example NICE methods manual section on the reference case).
- Region assumed: none stated; results are not region-specific.

## Cost-effectiveness (`pharmaskills stats icer`)

| Strategy | Cost | Effect (QALY) | Status | ICER vs previous |
| --- | --- | --- | --- | --- |
| Standard care | 12000 | 2.1 | frontier | not applicable |
| Drug A | 30000 | 2.6 | frontier | 36000 |
| Drug C | 36000 | 2.3 | dominated | not applicable |

ICER = incremental cost divided by incremental effect = 18000 / 0.5 = 36000. Drug C is dominated by Drug A (higher cost, lower effect) and is excluded from the efficiency frontier.

## One-way sensitivity (Drug A versus standard care, each input varied by 20 percent)

| Parameter | Low value | High value | ICER at low | ICER at high | Swing |
| --- | --- | --- | --- | --- | --- |
| effect_intervention | 2.08 | 3.12 | -900000 | 17647 | 917647 |
| effect_comparator | 1.68 | 2.52 | 19565 | 225000 | 205435 |
| cost_intervention | 24000 | 36000 | 24000 | 48000 | 24000 |
| cost_comparator | 9600 | 14400 | 40800 | 31200 | 9600 |

Reading the table: the result is most sensitive to the QALY inputs because the incremental effect (0.5) is small relative to the totals. At the low value of the Drug A effect (2.08) the effect falls below standard care (2.10): the ICER of -900000 is a negative value in the north-west quadrant, meaning Drug A would be more costly and less effective, not cost saving. At the high value of the comparator effect the ICER of 225000 exceeds the threshold of 50000. Cost inputs alone keep the ICER between 24000 and 48000, below the threshold.

## Budget impact (`pharmaskills stats budget-impact`)

Net impact = population x uptake x (annual cost of Drug A - annual cost of standard care); no discounting; comparator scenario has all patients on standard care.

| Year | Population | Uptake | Patients on Drug A | Net impact | Cumulative |
| --- | --- | --- | --- | --- | --- |
| 1 | 10000 | 0.1 | 1000 | 2000000 | 2000000 |
| 2 | 10500 | 0.2 | 2100 | 4200000 | 6200000 |
| 3 | 11000 | 0.3 | 3300 | 6600000 | 12800000 |
| Total | | | | 12800000 | 12800000 |

Budget sensitivity (cumulative, 20 percent): the cost of Drug A moves the three-year total between 6400000 and 19200000; the comparator cost between 16640000 and 8960000 (higher comparator cost lowers the net impact); population and uptake each between 10240000 and 15360000.

## Limitations

- Per-patient cost and QALY totals were supplied; no model structure, discounting, time horizon or parameter uncertainty (probabilistic sensitivity analysis) was built.
- A one-way sensitivity table is not a probabilistic analysis. Report both when the HTA body requires it.
- Uptake and population are inputs, not forecasts; confirm with market access.
- Good practice reference: ISPOR good practice task force reports (CHEERS reporting items) and the NICE health technology evaluations manual; follow the target HTA body's reference case.

Outputs are drafts for review by a health economist; they do not constitute a submission-ready model.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
