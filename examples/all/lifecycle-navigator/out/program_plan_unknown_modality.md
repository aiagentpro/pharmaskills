> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Program plan: migraine program (modality assumed)

## Summary

- Modality: small molecule (ASSUMED, no answer to the question about modality)
- Indication: migraine (stated)
- Lifecycle stage: [DATA NEEDED: current stage; the request gives a planning horizon of 18 months only]
- Regions: United States and European Union (stated)
- Region assumption: US milestones follow 21 CFR 312; EU milestones follow EU CTR 536/2014.

## Lifecycle stage table

| # | Stage | Status for this program | Next outputs | Pack skills |
| --- | --- | --- | --- | --- |
| 2 | Preclinical | assumed current stage | nonclinical plan | `skill:nonclinical-study-plan` |
| 3 | Clinical development | next | phase 1 protocol | `skill:protocol-m11` |
| 5 | Regulatory | start now | IND and CTA planning | `skill:ind-assembler` |

## Next regulatory milestones

| Milestone | Region | Citation | Prerequisites | Pack skills |
| --- | --- | --- | --- | --- |
| IND submission | US | 21 CFR 312.23 | items (a)(1) to (a)(10) | `skill:ind-assembler` |
| Clinical trial application through CTIS | EU | EU CTR 536/2014 | Part I and Part II dossier | `skill:ind-assembler` |

## Required studies and documents

The small molecule set below applies only if the assumption holds.

| Study | Due by | Citation | Flag |
| --- | --- | --- | --- |
| Primary pharmacodynamics and mechanism of action | first-in-human | ICH M3(R2) (general principles); ICH S6(R1) section 2 for biologics |  |
| Safety pharmacology core battery (CNS, cardiovascular, respiratory) | first-in-human | ICH S7A (core battery of safety pharmacology studies); ICH M3(R2) (safety pharmacology) |  |
| hERG (in vitro IKr) and in vivo QT assessment | first-in-human | ICH S7B (in vitro IKr and in vivo QT studies) |  |
| Toxicokinetics and nonclinical ADME (in vitro metabolism, protein binding, tissue distribution) | first-in-human | ICH M3(R2) (toxicokinetics and pharmacokinetics); ICH S3A |  |
| General repeat-dose toxicology with recovery, GLP, by the intended route | first-in-human | ICH M3(R2) (repeat-dose toxicity studies); ICH S6(R1) section 3; ICH S9 (repeat-dose toxicology) |  |
| Genotoxicity: in vitro gene mutation assay (Ames) | first-in-human | ICH S2(R1) (standard test battery); ICH M3(R2) (genotoxicity) |  |
| Local tolerance (can be assessed within repeat-dose studies) | first-in-human | ICH M3(R2) (local tolerance, assessed within repeat-dose studies) |  |

## Routing

| Step | Skill | Why |
| --- | --- | --- |
| Nonclinical plan | `skill:nonclinical-study-plan` | M3(R2) set |
| Phase 1 protocol | `skill:protocol-m11` | M11 structure |
| Regulatory dossier | `skill:ind-assembler` | US checklist; the EU dossier needs separate work |

## Assumptions and open questions

- Modality assumed to be a small molecule. Confirm: a biologic changes the guidance set to ICH S6(R1) and Q6B.
- [DATA NEEDED: current stage and existing nonclinical data]

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
