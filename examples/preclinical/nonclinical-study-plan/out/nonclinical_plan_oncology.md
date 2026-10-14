> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Nonclinical plan: kinase inhibitor for advanced solid tumours (synthetic)

## Summary

- Modality and route: small molecule, oral, advanced cancer (stated)
- Clinical stage and dosing duration: first-in-human dose escalation; 12 weeks assumed for the
  repeat-dose rule [DATA NEEDED: planned cycles and schedule]
- Region assumed: US. ICH S9 is shared by US, EU and Japan.
- Guidance followed: ICH S9 with ICH M3(R2), S7A, S7B and S2(R1) where S9 refers to them.

## Required studies

| Study | Due by | Guidance | Status |
| --- | --- | --- | --- |
| Primary pharmacodynamics and mechanism of action | first-in-human | ICH M3(R2) (general principles); ICH S6(R1) section 2 for biologics | [DATA NEEDED: CRO and study status] |
| Safety pharmacology core battery (CNS, cardiovascular, respiratory) | first-in-human | ICH S7A (core battery of safety pharmacology studies); ICH M3(R2) (safety pharmacology) | [DATA NEEDED: CRO and study status] |
| hERG (in vitro IKr) and in vivo QT assessment | first-in-human | ICH S7B (in vitro IKr and in vivo QT studies) | [DATA NEEDED: CRO and study status] |
| Toxicokinetics and nonclinical ADME (in vitro metabolism, protein binding, tissue distribution) | first-in-human | ICH M3(R2) (toxicokinetics and pharmacokinetics); ICH S3A | [DATA NEEDED: CRO and study status] |
| General repeat-dose toxicology with recovery, GLP, by the intended route | first-in-human | ICH M3(R2) (repeat-dose toxicity studies); ICH S6(R1) section 3; ICH S9 (repeat-dose toxicology) | [DATA NEEDED: CRO and study status] |
| Local tolerance (can be assessed within repeat-dose studies) | first-in-human | ICH M3(R2) (local tolerance, assessed within repeat-dose studies) | [DATA NEEDED: CRO and study status] |

## Repeat-dose toxicology

Species: rodent and non-rodent for small molecules; 1 relevant species for biologics; duration 12 weeks (clinical schedule based,
ICH S9 (repeat-dose toxicology, duration tied to the clinical schedule); flagged to be confirmed).

## ICH S9 relaxations

- Embryo-fetal development is not needed to start trials in advanced cancer; it is due by
  marketing (`required_oncology_marketing.json`).
- Fertility, pre- and postnatal and carcinogenicity studies are generally not warranted for the
  indication.
- Genotoxicity is expected for marketing, not to start trials (flagged to be confirmed).
- Safety pharmacology can be assessed within repeat-dose studies.

Patients outside advanced disease (adjuvant, prevention) are outside the S9 relaxations.

## Timeline and gaps

| Study | Dependency | Planned start | Planned finish | Gap or risk |
| --- | --- | --- | --- | --- |
| GLP repeat-dose toxicology, rodent and non-rodent | dose-range finding | [DATA NEEDED: CRO slot] | [DATA NEEDED: CRO slot] | schedule must mirror clinical cycles |

Items to confirm:

- none flagged

## Verification

- `pharmaskills reg required-studies --modality oncology` exited 0 for first-in-human and marketing.

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
