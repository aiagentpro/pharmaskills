> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# CTD Module 2 draft notes for Study Drug X (synthetic program)

Region assumed: US FDA with ICH M4 numbering (M4, M4S nonclinical, M4E clinical). Sources:
`fixtures/summaries/` (PH-101, TOX-201, PSK-001) and `fixtures/program_facts.yaml`.

## What was drafted

| CTD section | File | Status |
| --- | --- | --- |
| 2.4 Nonclinical overview | `module2/2.4-nonclinical-overview.docx` | Partial: pharmacology and 28-day toxicology only |
| 2.5 Clinical overview | `module2/2.5-clinical-overview.docx` | Partial: disposition and adverse event counts only |
| 2.6 Nonclinical written and tabulated summaries | `module2/2.6-nonclinical-summaries.docx` | Pharmacology and repeat-dose toxicology written; pharmacokinetics missing |
| 2.7 Clinical summary | `module2/2.7-clinical-summary.docx` | Safety and synopsis only; efficacy missing |
| Combined numbering check | `module2/module2_combined.docx` | Used for the M4 structure check |

## Verification

- `pharmaskills docs check-structure module2/module2_combined.docx --standard ich-m4`: 41
  sections present, 0 missing required, 0 out of order (`structure_report.json`).
- `pharmaskills reg ctd-map` resolved the Module 4 and 5 cross-references used in the text
  (`ctd_map.json`, `ctd_map_csr.json`, `ctd_map_tox.json`).
- Cross-references to Module 4 (sections 4.2.1, 4.2.3.2) and Module 5 (section 5.3.5.1) are
  present in sections 2.4, 2.5, 2.6 and 2.7.

## Gap list (`gap_list.csv`)

13 gaps are listed with the CTD section, severity and the module where the source belongs. The
critical gaps are the quality overall summary (2.3), nonclinical pharmacokinetics (2.6.4 and
2.6.5), genotoxicity and reproductive toxicology (2.6.6) and clinical efficacy (2.7.3).

## Open items for the regulatory writer

- [DATA NEEDED: pharmacologic class, indication and dosing for section 2.2]
- [DATA NEEDED: the study reports behind each summary; summaries here come from short study
  summaries, not full reports]
- Module 1 regional content (for the US, the FDA eCTD Module 1 specification) is not covered.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
