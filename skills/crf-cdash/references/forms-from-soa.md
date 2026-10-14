# Forms from the schedule of activities

Written for this project.

The SoA (`soa.csv`, layout in the `protocol-m11` reference `references/soa-layout.md`) lists
procedures and visits. `cdash build-spec` assigns each procedure to a form by case-insensitive
keyword:

| Keyword (any of) | Form |
| --- | --- |
| adverse event | AE |
| concomitant, prior medication | CM |
| demographics, medical history | DM |
| vital sign, blood pressure | VS |
| laboratory, HbA1c, pregnancy, glucose, urinalysis, haematology, chemistry | LB |
| study drug, study treatment, dispens, accountab, exposure | EX |

A form is collected at a visit when any of its procedures has a mark in that visit column.

**Unmapped procedures.** Everything else (informed consent, eligibility, physical examination,
ECG, randomisation, diaries) is listed with a suggested CDASH domain where a keyword matches
(PE, EG, DS, IE). The suggestion is a hint to verify. The CRF design for these needs sponsor
standards: `[DATA NEEDED]`.

**Judgement calls to state.** A pregnancy test is mapped to LB here; some sponsors use a
dedicated form. Medical history is grouped with demographics only for scheduling. Disposition
and randomisation are not modelled by this tool.
