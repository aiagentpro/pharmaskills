# Lifecycle map and skill routing

Notes written for this project. Guideline identifiers are cited so the user can read the source;
no guideline text is reproduced. Check every identifier against the current published version.

## The nine stages

| # | Stage | Typical outputs | Governing standards | Pack skills |
| --- | --- | --- | --- | --- |
| 1 | Discovery | target dossier, hit and lead profile, competitive landscape | literature, public databases | `target-dossier`, `compound-profiler`, `competitive-landscape`, `literature-review` |
| 2 | Preclinical | nonclinical plan, SEND datasets, PK, first-in-human dose | ICH M3(R2), S-series, GLP (21 CFR 58) | `nonclinical-study-plan`, `fih-dose`, `pk-nca`, `send-checker` |
| 3 | Clinical development | protocol, ICF, SAP, CRF, monitoring plan | ICH E6(R3), E8(R1), E9, E9(R1), M11, 21 CFR 50, 56, 312, EU CTR 536/2014 | `protocol-m11`, `sample-size`, `sap-writer`, `rbqm-plan`, `icf-writer`, `crf-cdash`, `trial-feasibility` |
| 4 | Clinical data | SDTM, ADaM, Define-XML, TLFs | CDISC SDTMIG, ADaMIG, CDASH, FDA Technical Conformance Guide | `sdtm-mapper`, `adam-spec`, `define-xml`, `tlf-shells` |
| 5 | Regulatory | IND, CTA, CTD modules, CSR | ICH M4, E3, 21 CFR 312, eCTD | `ind-assembler`, `ctd-module2`, `csr-e3` |
| 6 | Safety | ICSRs, signal analyses, aggregate reports | ICH E2A, E2B(R3), E2C(R2), E2D(R1), E2F | `icsr-e2b`, `signal-detection` |
| 7 | CMC and manufacturing | specifications, stability | ICH Q1A to Q1E, Q3A to Q3D, Q6A, Q6B, Q8 to Q12 | `specification-builder`, `stability-protocol` |
| 8 | Quality and compliance | computerised system validation, audit readiness | GAMP 5, 21 CFR Part 11, EU Annex 11 | none in the registry yet: say so, do not invent one |
| 9 | Medical and access | labels, HEOR dossiers | 21 CFR 201.56 and 201.57, EU SmPC guideline | `label-writer`, `heor-model` |

Safety, quality and regulatory work continue across stages 2 to 9; the "current stage" is where
the next gating decision sits, and the plan always lists parallel workstreams (CMC and regulatory
start well before the first dose).

## Stage placement rules of thumb

- No candidate nominated, only target work: stage 1.
- Candidate nominated, IND-enabling studies not complete: stage 2, with stages 5 and 7 started.
- IND or CTA submitted or cleared, first-in-human not complete: stage 3, with stage 4 set-up.
- Pivotal data collected, marketing application planned: stage 5 leads, stage 9 starts.
- Ask the user when the placement is ambiguous; state the stage assumed otherwise.

## Milestone vocabulary by region

| Region | Milestones (generic names) | Citations |
| --- | --- | --- |
| US | pre-IND meeting (type B), IND submission, 30 day review, end-of-phase 2 meeting, pre-NDA or BLA meeting, NDA or BLA | 21 CFR 312.23, 312.30, 312.82; FDA meeting guidance |
| EU | scientific advice, CTA via CTIS, Part I and Part II assessment, marketing authorisation application | EU CTR 536/2014; ICH M4 |
| UK | MHRA scientific advice, combined review CTA | UK clinical trials regulations; verify current text |
| Other | state "region not covered" and keep only ICH guidance | |

Timelines (for example the 30 day IND review) are stated with their citation and marked
"verify"; never invent durations for sponsor activities. Use `[DATA NEEDED: ...]` instead.
