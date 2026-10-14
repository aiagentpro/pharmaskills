> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Program plan: anti-target mAb for rheumatoid arthritis (synthetic)

## Summary

- Modality: biologic, monoclonal antibody (stated)
- Indication: rheumatoid arthritis (stated)
- Lifecycle stage: 2, Preclinical
- Regions: United States (assumed, because the request names a US IND)
- Region assumption: US IND under 21 CFR 312; EU CTA would use EU CTR 536/2014 and a different dossier.

## Lifecycle stage table

| # | Stage | Status for this program | Next outputs | Pack skills |
| --- | --- | --- | --- | --- |
| 2 | Preclinical | current stage | nonclinical plan, first-in-human dose | `skill:nonclinical-study-plan`, `skill:fih-dose` |
| 3 | Clinical development | not started | phase 1 protocol | `skill:protocol-m11` |
| 5 | Regulatory | start now | IND assembly | `skill:ind-assembler` |
| 7 | CMC and manufacturing | start now | specifications under ICH Q6B, stability | `skill:specification-builder`, `skill:stability-protocol` |

## Next regulatory milestones

| Milestone | Region | Citation | Prerequisites | Pack skills |
| --- | --- | --- | --- | --- |
| IND submission | US | 21 CFR 312.23 | items (a)(1) to (a)(10) | `skill:ind-assembler` |

## Required studies and documents

### Nonclinical studies

Guidance set: ICH S6(R1) (preclinical safety of biotechnology-derived products), ICH M3(R2) for
timing, ICH S5(R3). Repeat-dose toxicology: 1 or 2 pharmacologically relevant species; one may suffice with justification (ICH S6(R1) section 3; ICH M3(R2) (repeat-dose toxicity studies)).

| Study | Due by | Citation | Flag |
| --- | --- | --- | --- |
| Primary pharmacodynamics and mechanism of action | first-in-human | ICH M3(R2) (general principles); ICH S6(R1) section 2 for biologics |  |
| Safety pharmacology core battery (CNS, cardiovascular, respiratory) | first-in-human | ICH S7A (core battery of safety pharmacology studies); ICH M3(R2) (safety pharmacology) |  |
| Toxicokinetics and nonclinical ADME (in vitro metabolism, protein binding, tissue distribution) | first-in-human | ICH M3(R2) (toxicokinetics and pharmacokinetics); ICH S3A |  |
| General repeat-dose toxicology with recovery, GLP, by the intended route | first-in-human | ICH M3(R2) (repeat-dose toxicity studies); ICH S6(R1) section 3; ICH S9 (repeat-dose toxicology) |  |
| Local tolerance (can be assessed within repeat-dose studies) | first-in-human | ICH M3(R2) (local tolerance, assessed within repeat-dose studies) |  |
| Tissue cross-reactivity (human and animal tissue panel) for antibody-type products | first-in-human | ICH S6(R1) (tissue cross-reactivity, specificity and binding studies) | uncertain, verify |
| Immunogenicity assessment (anti-drug antibodies) with toxicology studies | first-in-human | ICH S6(R1) (immunogenicity section) | uncertain, verify |

### Chemistry, manufacturing and control

- Specifications for the biologic follow ICH Q6B (specifications for biotechnological and
  biological products); cell substrate and viral safety follow ICH Q5A and Q5D.
  Routing: `skill:specification-builder`, `skill:stability-protocol`.
- [DATA NEEDED: cell line, process and comparability plan]

## Routing

| Step | Skill | Why |
| --- | --- | --- |
| Nonclinical plan | `skill:nonclinical-study-plan` | S6(R1) species relevance and study set |
| Starting dose | `skill:fih-dose` | minimal anticipated biological effect level approach is for a qualified reviewer |
| Specifications | `skill:specification-builder` | Q6B attributes |
| IND assembly | `skill:ind-assembler` | 21 CFR 312.23 |

## Assumptions and open questions

- [DATA NEEDED: pharmacologically relevant species for the target]
- [DATA NEEDED: planned clinical dosing duration; 8 weeks assumed for the repeat-dose rule]

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
