# Interpreting `pharmaskills chem profile`

Written for this project; thresholds are the published rules and are screening aids only.

| Rule | Definition | Source |
| --- | --- | --- |
| Lipinski rule of five | Poor oral absorption more likely with MW over 500, cLogP over 5, HBD over 5, HBA over 10; one violation is tolerated | Lipinski CA et al., Adv Drug Deliv Rev 2001;46:3-26 (originally 1997) |
| Veber | Good oral bioavailability in rat associated with rotatable bonds up to 10 and TPSA up to 140 square angstrom (or HBD plus HBA up to 12) | Veber DF et al., J Med Chem 2002;45:2615-2623 |
| PAINS (A, B, C) | Substructures that frequently interfere in AlphaScreen-type assays; family A is the most frequent hitters | Baell JB, Holloway GA, J Med Chem 2010;53:2719-2740 |
| Brenk | Reactive, metabolically labile or otherwise unwanted groups for lead-likeness | Brenk R et al., ChemMedChem 2008;3:435-444 |
| QED | Weighted desirability from eight descriptors, 0 to 1 | Bickerton GR et al., Nat Chem 2012;4:90-98 |

## Severity in the tool output

- `PAINS_ALERT` has severity `review`: say the compound needs counter-screens or orthogonal
  assays before the activity is believed.
- `BRENK_ALERT` has severity `info`: a prompt for chemistry review, not a rejection.
- `warnings` (for example `nitrogen_mustard`) must be repeated verbatim in the profile.

## Reading cautiously

- cLogP and TPSA are calculated estimates (RDKit), not measurements.
- Rule violations are not a verdict: many approved drugs, natural-product derivatives and
  targeted protein degraders sit outside the rule of five.
- Descriptors say nothing about potency, selectivity, toxicity or efficacy.
- Salts and mixtures: the tool profiles the SMILES as given; strip counter-ions upstream if
  descriptors of the parent are wanted (state this when a salt is present).
