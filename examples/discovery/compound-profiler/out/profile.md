> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Compound profile: synthetic triage set (3 molecules)

## Scope

- Molecules: 3 from `fixtures/compounds.smi`; context assumed: oral small-molecule discovery.
- Engine: `pharmaskills chem profile` (RDKit descriptors; screening flags only).

## Results

| Name | MW | cLogP | TPSA | HBD | HBA | RB | Ro5 violations | Veber | QED | Alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| aspirin | 180.16 | 1.31 | 63.6 | 1 | 3 | 2 | 0 | pass | 0.55 | 1 (Brenk) |
| benzylidene_rhodanine | 221.31 | 2.17 | 29.1 | 1 | 3 | 1 | 0 | pass | 0.58 | 3 (PAINS A, Brenk) |
| ibuprofen | 206.28 | 3.07 | 37.3 | 1 | 1 | 4 | 0 | pass | 0.82 | 0 |

## Notes per compound

- **aspirin**: no Lipinski or Veber violations. Brenk alert `phenol_ester` (an acylating,
  hydrolytically labile ester): a prompt for chemistry review, which is expected for this drug.
- **benzylidene_rhodanine**: PAINS family A alert `ene_rhod_A(235)` plus Brenk alerts
  `Michael_acceptor_1` and `Thiocarbonyl_group`. The property profile is drug-like, but
  the PAINS alert means any activity needs counter-screens and orthogonal assays before it is
  believed. This is a review flag, not proof of assay interference.
- **ibuprofen**: no violations and no alerts.

## Caveats

cLogP and TPSA are calculated estimates, not measurements. Rule results are screening aids;
they say nothing about potency, selectivity or safety.

## Next steps

- Counter-screen the rhodanine in a technology-independent assay.
- [DATA NEEDED: target product profile and intended route to set project-specific limits]

## Provenance

- Skill: compound-profiler 0.3.0
- Model: drafting agent
- Inputs: fixtures/compounds.smi
- Verification: `pharmaskills chem profile` exit 0; molecule count 3 equals input; values copied from profile.json
