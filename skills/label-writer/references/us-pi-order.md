# US prescribing information order (written for this project)

Source: 21 CFR 201.56 (requirements on content and format), 21 CFR 201.57 (specific
requirements), https://www.ecfr.gov/current/title-21/chapter-I/subchapter-C/part-201/subpart-B

Order of a PLR label:

1. Highlights of prescribing information (21 CFR 201.57(a)): boxed warning, recent major changes,
   indications and usage, dosage and administration, dosage forms and strengths,
   contraindications, warnings and precautions, adverse reactions, drug interactions, use in
   specific populations.
2. Full prescribing information: contents (21 CFR 201.57(b)).
3. Boxed warning (21 CFR 201.57(c)(1)) when required, then sections 1 Indications and usage to
   17 Patient counseling information in the fixed order of 21 CFR 201.57(c); omit a section only
   as the rule allows.

The structure data used by `pharmaskills docs check-structure --standard us-pi` is in the
package (`standards/data/us-pi.yaml`); it lists the sections and their citations.
Subsections 6.1 and 6.2, 8.1 to 8.5, 12.1 to 12.5 and 13.1, 13.2 follow the rule.
