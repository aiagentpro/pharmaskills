> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Specification rationale: Examplol drug substance and 500 mg tablets

## Summary

Route: small molecule, so the specifications follow ICH Q6A (drug substance and drug product) with impurity thresholds from ICH Q3A(R2) and Q3B(R2), residual solvent limits from ICH Q3C(R8) and elemental impurity limits from ICH Q3D(R2). At a maximum daily dose of 1 g/day the drug substance reporting threshold is 0.05 percent. One class 1 solvent (benzene) is flagged for avoidance. All criteria that depend on batch or stability data are placeholders. The workbook is `specifications.xlsx`. Region assumed: ICH (US and EU), as in the brief.

## Impurities (ICH Q3A(R2), Q3B(R2))

Maximum daily dose 1 g/day (`fixtures/small_molecule_brief.md`).

| Threshold | Drug substance (Q3A(R2) Attachment 1) | Drug product (Q3B(R2) Attachment 1) |
| --- | --- | --- |
| Reporting | 0.05 percent | 0.1 percent |
| Identification | 0.1 percent or 1000 ug TDI, whichever is lower | 0.2 percent or 2000 ug TDI, whichever is lower |
| Qualification | 0.15 percent or 1000 ug TDI, whichever is lower; effective 0.1 percent | 0.2 percent or 3000 ug TDI, whichever is lower |

The acceptance criterion for each unspecified impurity is set at the identification threshold and for each specified impurity at no more than the qualification threshold unless qualified. Lower thresholds can be needed for unusually toxic impurities (Q3A(R2) section 5.2). Totals and individual specified limits are [DATA NEEDED: set from batch and stability data].

## Residual solvents (ICH Q3C(R8))

| Solvent | Class | PDE (mg/day) | Option 1 (ppm) | Option 2 at 1 g/day (ppm) | Outcome |
| --- | --- | --- | --- | --- | --- |
| Toluene | 2 | 8.9 | 890 | 8900 | Limit; test in the drug substance |
| Ethanol | 3 | 50 | 5000 | 50000 | Acceptable without justification up to the class 3 level |
| Benzene | 1 | not applicable | 2 | not applicable | Flagged: class 1, to be avoided |

Benzene is a class 1 solvent (Q3C(R8) Table 1). It is reported in the brief as a possible impurity in a toluene lot. It must not be accepted as a routine content: control the toluene source specification, test for benzene, and justify any residual level by risk-benefit assessment if its use is unavoidable. The decision belongs to the quality unit.

## Elemental impurities (ICH Q3D(R2))

Oral route at 1 g/day; the concentration limit equals the PDE divided by the daily dose (Q3D(R2) Table A.2.1, Option 1 style).

| Element | Class | PDE (ug/day) | Concentration (ug/g) |
| --- | --- | --- | --- |
| Arsenic | 1 | 15 | 15 |
| Cadmium | 1 | 5 | 5 |
| Mercury | 1 | 30 | 30 |
| Lead | 1 | 5 | 5 |
| Palladium | 2B | 100 | 100 |

Class 1 elements are in the risk assessment for all routes. Palladium is assessed because it is an intentionally added catalyst. A risk assessment, not routine testing, is the default control strategy.

## Tests that need your data

Description, identification, assay, water content, dissolution, uniformity of dosage units and microbial limits follow the universal and specific tests of ICH Q6A. Their criteria and procedures are [DATA NEEDED: batch analysis data and stability data].

## Verification

- `pharmaskills cmc impurity-thresholds --dose-g-per-day 1 --kind substance` and `--kind product`: exit 0.
- `pharmaskills cmc solvent-limits` for toluene, ethanol, benzene: exit 0; benzene reported as class 1 (AVOID).
- `pharmaskills cmc elemental --dose-g-per-day 1 --route oral`: exit 0.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
