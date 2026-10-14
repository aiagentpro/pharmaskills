> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Literature review: SGLT2 inhibitors in heart failure, randomised trials 2023 to 2024

## Question (PICO)

- Population: adults with heart failure.
- Intervention: SGLT2 inhibitor. Comparator: placebo or standard care.
- Outcome: cardiac structure, function or arrhythmia endpoints.
- Design: primary report of a randomised controlled trial. Dates 2023 to 2024, PubMed only.
- Region assumed: not region-specific; PubMed only. [DATA NEEDED: other databases if a full
  systematic review is intended]

## Search strategy

Built with `pharmaskills connectors pubmed build-query`; retrieved on 2026-10-14 with the PubMed
connector (maximum 8 records per query, so recall is deliberately limited).

1. `"SGLT2 inhibitor"[Title/Abstract] AND "heart failure"[Title/Abstract] AND "randomized controlled trial"[Title/Abstract] AND ("2023/01/01"[Date - Publication] : "2024/12/31"[Date - Publication])`
2. `"randomized controlled trial"[Title/Abstract] AND "Sodium-Glucose Transporter 2 Inhibitors"[MeSH Terms] AND "Heart Failure"[MeSH Terms] AND ("2023/01/01"[Date - Publication] : "2024/12/31"[Date - Publication])`

## Screening criteria

Include: adults with heart failure; an SGLT2 inhibitor; primary report of a randomised
controlled trial. Exclude: reviews, systematic reviews and meta-analyses; protocols without
results; registry or other non-randomised studies; post hoc or sub-analyses in populations
without heart failure. One screener (the drafting agent) applied the criteria to titles and
abstract snippets; this is not dual independent screening.

## PRISMA 2020 flow counts

| Step | Count |
| --- | --- |
| Records identified (query 1: 8, query 2: 5) | 13 |
| Duplicates removed (by PMID) | 1 |
| Records screened | 12 |
| Records excluded at title and abstract | 10 |
| Reports sought for retrieval | 2 |
| Reports not retrieved | 0 |
| Reports assessed for eligibility | 2 |
| Reports excluded with reasons | 0 |
| Studies included | 2 |

Counts verified with `pharmaskills lit check-prisma out/prisma.json` (reconciles) and the log
with `pharmaskills lit check-screening-log out/screening_log.csv`. Full decisions and reasons:
`screening_log.csv`.

## Evidence table

| PMID | Year | Design (PubMed type) | Population and intervention | Findings |
| --- | --- | --- | --- | --- |
| 38510180 | 2023 | Journal article, Empire HF trial | Chronic heart failure with reduced ejection fraction; empagliflozin, with and without ARNI | [DATA NEEDED: effect estimates from the full text] |
| 39002088 | 2024 | Randomized Controlled Trial, double-blind | Heart failure with an implantable cardioverter-defibrillator; empagliflozin, ventricular arrhythmias | [DATA NEEDED: effect estimates from the full text] |

Inclusion is at abstract level. Full-text assessment, risk-of-bias appraisal and data extraction
have not been done.

## Limitations

- PubMed only, two queries, 8 records per query: this is a rapid scoping screen, not a
  systematic review.
- Single screener, abstract level; no risk-of-bias assessment; no effect estimates extracted.
- 38510180 is reported as a trial in its title; whether it is a primary report or a
  sub-study needs full-text confirmation.

## Provenance

- Skill: literature-review 0.3.0
- Model: drafting agent
- Inputs: fixtures/pico.md, fixtures/search/query1.json, fixtures/search/query2.json
- Verification: `lit check-prisma` pass; `lit check-screening-log` pass (12 records)
