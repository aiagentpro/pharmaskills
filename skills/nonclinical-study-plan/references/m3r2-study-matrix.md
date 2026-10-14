# ICH M3(R2) study matrix by clinical stage

Notes written for this project. The machine-readable form is
`src/pharmaskills/reg/data/required_studies.yaml`, read by `pharmaskills reg required-studies`.
Cite guideline identifiers; check every cell against the current guideline and its Q&A.

| Clinical stage | Nonclinical package expected before it begins (small molecule) | Guidance |
| --- | --- | --- |
| First-in-human | primary pharmacology; safety pharmacology core battery (S7A) and hERG and QT assessment (S7B); toxicokinetics and in vitro metabolism; repeat-dose toxicology in 2 species (one rodent, one non-rodent) of a duration at least equal to the clinical dosing, with recovery; in vitro genotoxicity (gene mutation); local tolerance | M3(R2), S7A, S7B, S2(R1) |
| Phase 2 | complete genotoxicity battery including in vivo | S2(R1) |
| Phase 3 | embryo-fetal development in 2 species and fertility studies (timing depends on contraception and the number of women of childbearing potential enrolled); photosafety if triggered; human metabolite characterisation if disproportionate; juvenile studies if paediatric use | M3(R2), S5(R3), S10, S11 |
| Marketing | pre- and postnatal development; carcinogenicity if clinical use exceeds 6 months or is repeated intermittently; chronic toxicology | M3(R2), S1A |

Other points to state in every plan:

- Studies that support the pivotal clinical safety assessment are expected to be conducted under
  GLP (21 CFR Part 58); a non-GLP study must be flagged and justified.
- Exploratory (microdose) and other exploratory IND approaches use a reduced package under
  M3(R2); mention them only if the clinical design asks for them.
- Men can usually enter early trials once reproductive organs have been evaluated in repeat-dose
  studies; women of childbearing potential need the reproductive package or precautions.
- Timing cells flagged `uncertain` in the table are the least certain; cite them as "to be
  confirmed" in the plan.
