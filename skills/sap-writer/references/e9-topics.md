# ICH E9 and E9(R1) topics a SAP covers

Notes written for this project. The machine-readable section list is
`src/pharmaskills/standards/data/sap.yaml` (`pharmaskills docs check-structure --standard sap`).
Section numbers are cited as best known; verify against the published PDFs.

| SAP section | Topic | Source |
| --- | --- | --- |
| 1 Introduction | analysis plan is finalised before unblinding; changes documented | ICH E9 section 5.1 |
| 2 Objectives and endpoints | primary and secondary variables | ICH E9 section 2.2 |
| 4 Estimands | five attributes, intercurrent event strategies | ICH E9(R1) section A.3 |
| 5 Analysis sets | full analysis set, per-protocol set, safety set | ICH E9 section 5.2 |
| 6 Conventions | data handling, baseline, windows, software | ICH E9 section 5.4 |
| 7 Primary analysis | model, covariates, estimation | ICH E9 section 5.5 |
| 9 Sensitivity | robustness of the main estimator to assumptions | ICH E9(R1) section A.5 |
| 10 Missing data | handling per intercurrent event | ICH E9 section 5.3; E9(R1) |
| 11 Multiplicity | multiple endpoints, comparisons, interims | ICH E9 sections 2.2.5 and 5.6 |
| 12 Interim analyses | boundaries, blinding, who sees data | ICH E9 section 4.5 |
| 13 Subgroups, covariates | exploratory, interaction | ICH E9 section 5.7 |
| 14 Safety | adverse events, exposure, laboratory | ICH E9 section 6 |
| 15 Sample size | calculation and assumptions | ICH E9 section 3.5 |
| 16 Planned TLFs | numbering per ICH E3 section 14 | ICH E3 |
| 17 Changes | deviations from protocol | ICH E9 section 5.1 |

Each planned table is written as `Table 14.n.n Title (population)`, so
`pharmaskills protocol check-tlf-shells --sap` finds it.
