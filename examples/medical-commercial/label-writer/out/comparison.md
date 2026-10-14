> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Comparison to the marketed comparator label

## Summary

The comparator was pulled by drug name from DailyMed: a search for "metformin" returned several SPL labels, and the film-coated tablet label with set id d8bd1779-d1c4-4dde-816d-ea72b37bb5cd, version 3 (effective 2026-09-02), was selected as the comparator because it is an immediate-release tablet like the draft. The comparator carries a boxed warning (WARNING: LACTIC ACIDOSIS); the draft has a Boxed warning section and a Highlights boxed warning heading that are placeholders pending the sponsor's own safety assessment. The draft is not a claim of equivalence to the comparator. Region assumed: US (PLR format, 21 CFR 201.56 and 201.57).

## Comparator and data

| Item | Value |
| --- | --- |
| Source | DailyMed SPL, https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/d8bd1779-d1c4-4dde-816d-ea72b37bb5cd.xml |
| Set id and version | d8bd1779-d1c4-4dde-816d-ea72b37bb5cd, version 3 |
| Retrieved | 2026-10-14 (recorded in `comparator_fetch.json`; search in `comparator_search.json`) |
| Labeler | Proficient Rx LP |
| Draft | `label.docx` (Examplformin 500 mg tablets, synthetic) |

Comparator text is shown only as short quotations and paraphrase. Section text in the fixture is truncated by the connector at 4000 characters per section.

## Section by section

| Section | Comparator | Draft | Action |
| --- | --- | --- | --- |
| Boxed warning | Present: "WARNING: LACTIC ACIDOSIS" | Placeholder | [DATA NEEDED: sponsor to draft boxed warning from own safety data; assess whether a class boxed warning applies] |
| 1 Indications and usage | Adults and pediatric patients 10 years of age and older with type 2 diabetes mellitus | Adults only | Confirm pediatric claim against the sponsor's clinical data; do not assume |
| 2 Dosage and administration | Starting dose 500 mg orally twice a day or 850 mg once a day with meals; maximum 2,550 mg per day; renal function assessment before initiation | 500 mg twice daily with meals; titration and maximum as placeholders | [DATA NEEDED: sponsor dose-finding and renal impairment data] |
| 3 Dosage forms and strengths | 500 mg film-coated tablets (other strengths in the SPL) | 500 mg film-coated tablets | Add tablet description |
| 4 Contraindications | Severe renal impairment (eGFR below 30 mL/min/1.73 m 2), hypersensitivity, acute or chronic metabolic acidosis | Hypersensitivity only | Gap: confirm each comparator contraindication against the sponsor's data |
| 5 Warnings and precautions | Lactic acidosis, vitamin B 12 deficiency, hypoglycemia with insulin and secretagogues | Placeholder | [DATA NEEDED: derive from sponsor safety data] |
| 6 Adverse reactions (6.1, 6.2) | Present | 6.1 placeholder, 6.2 not applicable | [DATA NEEDED: trial incidence tables] |
| 7 Drug interactions | Present | Placeholder | [DATA NEEDED] |
| 8 Use in specific populations | Present | Headings with placeholders | [DATA NEEDED] |
| 10 Overdosage | Present | Placeholder | [DATA NEEDED] |
| 11 Description | Present | Class statement and placeholders | [DATA NEEDED: chemistry] |
| 12 Clinical pharmacology | Present | Headings with placeholders | [DATA NEEDED] |
| 13 Nonclinical toxicology | Present | Heading 13.1 with placeholder | [DATA NEEDED] |
| 14 Clinical studies | Present | Placeholder | [DATA NEEDED: study results] |
| 16 How supplied, storage and handling | Present | Storage statement from the sponsor data; packaging placeholder | [DATA NEEDED: package configurations] |
| 17 Patient counseling information | Refers to FDA-approved patient labeling (Patient Information) | Placeholder | [DATA NEEDED: counseling points]; patient information leaflet is outside this skill's checker |

## Findings

1. The comparator has a boxed warning and a Highlights boxed warning entry; the draft must resolve this explicitly before filing, not by omission.
2. The draft's indication is narrower than the comparator's (no pediatric population) and its contraindication list is shorter. These are open decisions, not errors to fix by copying.
3. Every clinical statement in the draft is either sponsor-supplied (`product_data.yaml`) or a placeholder. No text was copied from the comparator into the draft.

Structure check: `pharmaskills docs check-structure label.docx --standard us-pi` reports 0 missing required sections (`label_structure.json`). The checker also lists sections BW and 1 to 6 as out of order because it matches the Highlights headings by title suffix; the document order itself is Highlights first, then the Full prescribing information contents, then the numbered sections.

Outputs do not replace review by regulatory affairs, medical and legal. Labeling content is the applicant's responsibility.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
