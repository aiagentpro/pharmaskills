> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Nonclinical plan: Compound X (synthetic)

## Summary

- Modality and route: small molecule, oral (stated)
- Clinical stage and dosing duration: first-in-human, up to 4 weeks dosing in healthy adults (stated)
- Region assumed: US, FDA practice. ICH M3(R2) is shared with the EU and Japan; regional
  review expectations differ and are not covered here.
- Guidance followed: ICH M3(R2), S7A, S7B, S2(R1), S5(R3); GLP under 21 CFR Part 58.

## Required studies

Output of `pharmaskills reg required-studies --modality small-molecule --stage first-in-human
--duration-weeks 4`. Studies marked "to be confirmed" are the least certain cells of the table.

| Study | Due by | Guidance | Status |
| --- | --- | --- | --- |
| Primary pharmacodynamics and mechanism of action | first-in-human | ICH M3(R2) (general principles); ICH S6(R1) section 2 for biologics | [DATA NEEDED: CRO and study status] |
| Safety pharmacology core battery (CNS, cardiovascular, respiratory) | first-in-human | ICH S7A (core battery of safety pharmacology studies); ICH M3(R2) (safety pharmacology) | [DATA NEEDED: CRO and study status] |
| hERG (in vitro IKr) and in vivo QT assessment | first-in-human | ICH S7B (in vitro IKr and in vivo QT studies) | [DATA NEEDED: CRO and study status] |
| Toxicokinetics and nonclinical ADME (in vitro metabolism, protein binding, tissue distribution) | first-in-human | ICH M3(R2) (toxicokinetics and pharmacokinetics); ICH S3A | [DATA NEEDED: CRO and study status] |
| General repeat-dose toxicology with recovery, GLP, by the intended route | first-in-human | ICH M3(R2) (repeat-dose toxicity studies); ICH S6(R1) section 3; ICH S9 (repeat-dose toxicology) | [DATA NEEDED: CRO and study status] |
| Genotoxicity: in vitro gene mutation assay (Ames) | first-in-human | ICH S2(R1) (standard test battery); ICH M3(R2) (genotoxicity) | [DATA NEEDED: CRO and study status] |
| Local tolerance (can be assessed within repeat-dose studies) | first-in-human | ICH M3(R2) (local tolerance, assessed within repeat-dose studies) | [DATA NEEDED: CRO and study status] |

## Repeat-dose toxicology

Species: 2 species, one rodent and one non-rodent (ICH M3(R2) (repeat-dose toxicity studies, duration table)). Duration supporting the 4 week clinical dosing:
4 weeks in the rodent and 4 weeks in the non-rodent,
GLP, by the oral route, with a recovery group and toxicokinetics. The later 52 week dosing
(phase 3) needs 26 weeks rodent and 39 weeks non-rodent (`required_small_molecule_phase3_52wk.json`).

## Safety pharmacology and genotoxicity

Core battery (ICH S7A) and hERG and in vivo QT assessment (ICH S7B) before first dosing. In vitro
gene mutation (ICH S2(R1)) before first dosing; the complete battery before phase 2.

## Reproductive toxicity timing

Healthy volunteers are women of non-childbearing potential and men, so embryo-fetal development
and fertility studies are not needed for first-in-human but are due before phase 3
(ICH M3(R2), ICH S5(R3)). Men can enter once repeat-dose studies evaluate male reproductive organs.

## Modality-specific points

None beyond the small molecule set. If the program later adds a biologic or an oncology
indication, regenerate this plan with that modality.

## Timeline and gaps

| Study | Dependency | Planned start | Planned finish | Gap or risk |
| --- | --- | --- | --- | --- |
| Dose-range finding, rodent and non-rodent | test article supply | [DATA NEEDED: CRO slot] | [DATA NEEDED: CRO slot] | no data yet |
| GLP repeat-dose toxicology with toxicokinetics | dose-range finding, validated bioanalysis | [DATA NEEDED: CRO slot] | [DATA NEEDED: CRO slot] | duration must cover the clinical dosing |
| Safety pharmacology and hERG | test article supply | [DATA NEEDED: CRO slot] | [DATA NEEDED: CRO slot] | none identified |
| Genotoxicity, in vitro gene mutation | test article supply | [DATA NEEDED: CRO slot] | [DATA NEEDED: CRO slot] | complete battery needed before phase 2 |

Gaps and items to confirm:

- none flagged
- [DATA NEEDED: existing exploratory toxicology data and any non-GLP studies]
- [DATA NEEDED: CRO capacity and GLP compliance statements]

## Verification

- `pharmaskills reg required-studies` exited 0 (small-molecule, first-in-human and phase3 reports kept in `out/`).
- Each study row above equals a row of `required_small_molecule_fih.json`.

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
