> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Program plan: Compound X (synthetic)

## Summary

- Modality: small molecule (stated)
- Indication: type 2 diabetes mellitus, oral route (stated)
- Lifecycle stage: 2, Preclinical (candidate nominated, IND-enabling studies not started)
- Regions: United States (stated in the brief)
- Region assumption: the plan follows 21 CFR 312 and FDA practice. For an EU clinical trial
  application under EU CTR 536/2014 (CTIS), milestones and dossier change; ask for an EU variant.
- Planned first dosing duration: 4 weeks, taken from the brief and used for the repeat-dose rule.

## Lifecycle stage table

| # | Stage | Status for this program | Next outputs | Pack skills |
| --- | --- | --- | --- | --- |
| 1 | Discovery | complete enough to nominate a candidate | [DATA NEEDED: target and lead dossiers on file] | `skill:target-dossier`, `skill:compound-profiler` |
| 2 | Preclinical | current stage, studies not started | nonclinical plan, first-in-human dose, SEND datasets | `skill:nonclinical-study-plan`, `skill:fih-dose`, `skill:send-checker` |
| 3 | Clinical development | not started | phase 1 protocol, consent form, sample size | `skill:protocol-m11`, `skill:sample-size`, `skill:icf-writer` |
| 4 | Clinical data | set-up only | SDTM mapping plan, CRF | `skill:crf-cdash`, `skill:sdtm-mapper` |
| 5 | Regulatory | start now | pre-IND meeting, IND assembly | `skill:ind-assembler` |
| 6 | Safety | not yet | IND safety reporting process | `skill:signal-detection` |
| 7 | CMC and manufacturing | start now, runs in parallel | drug substance and product specifications, stability protocol | `skill:specification-builder`, `skill:stability-protocol` |
| 8 | Quality and compliance | no skill in the registry for this stage | [DATA NEEDED: quality system plan] | none |
| 9 | Medical and access | not yet | none before phase 2 | `skill:label-writer` |

## Next regulatory milestones

| Milestone | Region | Citation | Prerequisites | Pack skills |
| --- | --- | --- | --- | --- |
| Pre-IND meeting request | US | FDA formal meeting guidance (verify current identifier) | draft nonclinical plan, CMC summary, draft phase 1 protocol | `skill:ind-assembler` |
| IND submission | US | 21 CFR 312.23 | items (a)(1) to (a)(10) assembled | `skill:ind-assembler` |
| Wait before first dosing | US | 21 CFR 312.40 (30 days after FDA receipt unless FDA notifies earlier) | submission acknowledged | `skill:ind-assembler` |

## Required studies and documents

### Nonclinical studies (IND-enabling toxicology and pharmacology)

Output of `pharmaskills reg required-studies --modality small-molecule --stage first-in-human
--duration-weeks 4`. Repeat-dose toxicology: 2 species, one rodent and one non-rodent; rodent 4 weeks
and non-rodent 4 weeks (ICH M3(R2) (repeat-dose toxicity studies, duration table)).

| Study | Due by | Citation | Flag |
| --- | --- | --- | --- |
| Primary pharmacodynamics and mechanism of action | first-in-human | ICH M3(R2) (general principles); ICH S6(R1) section 2 for biologics |  |
| Safety pharmacology core battery (CNS, cardiovascular, respiratory) | first-in-human | ICH S7A (core battery of safety pharmacology studies); ICH M3(R2) (safety pharmacology) |  |
| hERG (in vitro IKr) and in vivo QT assessment | first-in-human | ICH S7B (in vitro IKr and in vivo QT studies) |  |
| Toxicokinetics and nonclinical ADME (in vitro metabolism, protein binding, tissue distribution) | first-in-human | ICH M3(R2) (toxicokinetics and pharmacokinetics); ICH S3A |  |
| General repeat-dose toxicology with recovery, GLP, by the intended route | first-in-human | ICH M3(R2) (repeat-dose toxicity studies); ICH S6(R1) section 3; ICH S9 (repeat-dose toxicology) |  |
| Genotoxicity: in vitro gene mutation assay (Ames) | first-in-human | ICH S2(R1) (standard test battery); ICH M3(R2) (genotoxicity) |  |
| Local tolerance (can be assessed within repeat-dose studies) | first-in-human | ICH M3(R2) (local tolerance, assessed within repeat-dose studies) |  |

The table is a planning aid. Rows flagged uncertain must be confirmed against the guideline text.
Detail and timeline: `skill:nonclinical-study-plan`.

### Chemistry, manufacturing and control

- Drug substance and drug product description, manufacture, specifications, analytical methods
  and stability data sufficient for the phase 1 duration (21 CFR 312.23(a)(7)); guidance ICH Q1A(R2),
  Q3A, Q3B, Q6A. Routing: `skill:specification-builder`, `skill:stability-protocol`.
- GMP status of phase 1 clinical supplies: [DATA NEEDED: manufacturer and GMP evidence].

### Clinical documents

- Phase 1 protocol in ICH M11 structure with estimands (`skill:protocol-m11`), sample size
  (`skill:sample-size`), informed consent (21 CFR 50; `skill:icf-writer`) and investigator's
  brochure inputs for the IND (`skill:ind-assembler`).
- Starting dose with safety margin from the toxicology data once available (`skill:fih-dose`).

## Routing

| Step | Skill | Why |
| --- | --- | --- |
| Plan IND-enabling studies | `skill:nonclinical-study-plan` | M3(R2) required-study checklist and timeline |
| Starting dose | `skill:fih-dose` | needs NOAEL and species data |
| SEND check of toxicology datasets | `skill:send-checker` | datasets are required for pivotal GLP studies |
| Draft phase 1 protocol | `skill:protocol-m11` | M11 structure and estimands |
| Sample size | `skill:sample-size` | phase 1 justification |
| Consent form | `skill:icf-writer` | 21 CFR 50.25 elements |
| CMC specifications and stability | `skill:specification-builder` | 21 CFR 312.23(a)(7) |
| IND assembly and gap list | `skill:ind-assembler` | 21 CFR 312.23 checklist |

## Assumptions and open questions

- Region assumed is US because the brief lists only the US.
- Duration of first dosing (4 weeks) comes from the brief; confirm it with the clinical team.
- [DATA NEEDED: status of discovery dossiers and any existing toxicology]
- [DATA NEEDED: manufacturing site and GMP evidence for clinical supplies]

## Verification

- `pharmaskills skills route out/program_plan.md`: exit 0, all referenced skills are in the registry.
- Required studies copied from `pharmaskills reg required-studies` (tool_outputs/required_small_molecule_fih.json).

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
