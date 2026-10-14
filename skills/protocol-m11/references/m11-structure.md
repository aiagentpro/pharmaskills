# ICH M11 structure used by the checker

Written for this project. M11 (Clinical electronic Structured Harmonised Protocol, CeSHarP) is
published at https://www.ich.org/page/multidisciplinary-guidelines. The section list in
`pharmaskills` is a working list of level-1 and level-2 headings authored for this project;
verify it against the current M11 template and technical specification before relying on exact
numbering.

| Level 1 | Content to draft |
| --- | --- |
| 0 Title page | title, number, version, sponsor, region assumed |
| 1 Protocol summary | 1.1 synopsis, 1.2 trial schema, 1.3 schedule of activities |
| 2 Introduction | purpose, risk and benefit assessment |
| 3 Objectives, endpoints and estimands | primary, secondary, exploratory; estimand per endpoint |
| 4 Trial design | description, rationale, stopping rules |
| 5 Trial population | inclusion, exclusion, lifestyle, screen failures |
| 6 Trial intervention | description, handling, blinding, compliance, concomitant therapy |
| 7 Discontinuation and withdrawal | intervention discontinuation, withdrawal, lost to follow-up |
| 8 Assessments and procedures | efficacy, safety, adverse events, PK and other |
| 9 Statistical considerations | hypotheses, analysis sets, analyses, sample size, interim |
| 10 Oversight and general considerations | regulatory and ethics, consent, data, QA, publication |
| 11 Appendix: supporting details | supporting tables, comparable trials |
| 12 Appendix: glossary | terms |
| 13 References | cited guidance and literature |

**Checker behaviour.** A section is present when a heading carries its number or its title.
Use numbered headings. A level-1 title that ends with another section's title can capture that
section (for example "Trial intervention and concomitant therapy" and 6.5 "Concomitant
therapy"); a number-only or shortened level-1 heading avoids it.

**Drafting notes.** Keep placeholders visible; do not delete a required section, write
`[DATA NEEDED: ...]` or "Not applicable because ...". Use the DOCX heading styles so the checker
reads real headings.
