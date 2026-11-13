# ICH M11 structure used by the checker

Written for this project. M11 (Clinical electronic Structured Harmonised Protocol, CeSHarP) is
published at https://www.ich.org/page/multidisciplinary-guidelines. The section list in
`pharmaskills` (`ich-m11`) follows the level-1 and level-2 headings of the Step 4 template
adopted on 19 November 2025 (checked 2026-11-13). The template says level-1 and level-2 headings
are not deleted or modified: a heading that does not apply stays, with "Not applicable". Level-2
headings may be added only at the end of a level-1 section (for example 12.4 in the appendix).

| Level 1 | Level 2 headings (content to draft) |
| --- | --- |
| 0 Title page | unnumbered; title, number, version, sponsor, region assumed |
| 1 Protocol summary | 1.1 synopsis, 1.2 trial schema, 1.3 schedule of activities |
| 2 Introduction | 2.1 purpose of trial, 2.2 assessment of risks and benefits |
| 3 Trial objectives and associated estimands | 3.1 primary (one estimand per endpoint), 3.2 secondary, 3.3 exploratory |
| 4 Trial design | 4.1 description, 4.2 rationale, 4.3 stopping rules, 4.4 start and end of trial, 4.5 access after end of trial |
| 5 Trial population | 5.1 description and rationale, 5.2 inclusion, 5.3 exclusion, 5.4 contraception, 5.5 lifestyle restrictions, 5.6 screen failure and rescreening |
| 6 Trial intervention and concomitant therapy | 6.1 description, 6.2 dose rationale, 6.3 administration, 6.4 dose modification, 6.5 overdose, 6.6 preparation, storage, handling and accountability, 6.7 assignment, randomisation and blinding, 6.8 adherence, 6.9 noninvestigational intervention, 6.10 concomitant therapy |
| 7 Participant discontinuation of trial intervention and discontinuation or withdrawal from trial | 7.1 discontinuation of intervention, 7.2 discontinuation or withdrawal from the trial, 7.3 loss to follow-up |
| 8 Trial assessments and procedures | 8.1 considerations, 8.2 screening/baseline, 8.3 efficacy, 8.4 safety, 8.5 pharmacokinetics, 8.6 biomarkers, 8.7 immunogenicity, 8.8 medical resource utilisation and health economics |
| 9 Adverse events, serious adverse events, product complaints, pregnancy and postpartum information, and special safety situations | 9.1 definitions, 9.2 timing and procedures for collection and reporting, 9.3 pregnancy and postpartum, 9.4 special safety situations |
| 10 Statistical considerations | 10.1 general, 10.2 analysis sets, 10.3 demographics and baseline, 10.4 primary analyses (hypotheses here), 10.5 secondary, 10.6 exploratory, 10.7 safety, 10.8 other, 10.9 interim, 10.10 multiplicity, 10.11 sample size |
| 11 Trial oversight and other general considerations | 11.1 regulatory and ethical, 11.2 oversight, 11.3 informed consent, 11.4 committees, 11.5 insurance and indemnity, 11.6 risk-based quality management, 11.7 data governance, 11.8 data protection, 11.9 source records, 11.10 protocol deviations, 11.11 early site closure, 11.12 data dissemination |
| 12 Appendix: supporting details | 12.1 clinical laboratory tests, 12.2 country/region-specific differences, 12.3 prior protocol amendments; add sponsor appendices after 12.3 (comparable trials go here) |
| 13 Appendix: glossary of terms and abbreviations | terms |
| 14 Appendix: references | cited guidance and literature |

**Checker behaviour.** A section is present when a heading carries its number or its title. Use
numbered headings: a number match wins, so a level-1 title that ends with a level-2 title (6 and
6.10 "Concomitant therapy", 9 and 9.4 "Special safety situations") is matched correctly.
`protocol check-estimands` ignores statistics headings such as 10.4 "Analyses associated with
the primary objective(s)"; write the estimand blocks under 3.1.

**Drafting notes.** Keep placeholders visible; do not delete a section, write
`[DATA NEEDED: ...]` or "Not applicable because ...". Use the DOCX heading styles so the checker
reads real headings.
