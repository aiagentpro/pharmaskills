# Species and repeat-dose duration

| Modality | Species | Duration rule | Source |
| --- | --- | --- | --- |
| Small molecule | 2 species, one rodent and one non-rodent | clinical duration up to 2 weeks: 2 weeks; up to 6 months: equal to the clinical duration; longer and marketing: 6 months rodent, 9 months non-rodent | ICH M3(R2) repeat-dose duration table |
| Biologic | pharmacologically relevant species, 1 may suffice with justification | typically 6 months chronic | ICH S6(R1) |
| Oncology (advanced cancer) | rodent and non-rodent for small molecules; 1 relevant species for biologics | tied to the clinical schedule; about 3 months can support marketing | ICH S9 |

`pharmaskills reg required-studies --duration-weeks N` applies these rules and reports
`rodent_weeks` and `nonrodent_weeks`. The tool never extrapolates beyond the rule table;
for anything outside it, write `[DATA NEEDED: confirm with regulator]`.

Examples: 4 weeks clinical gives 4 weeks rodent and 4 weeks non-rodent; 52 weeks gives 26 weeks
rodent and 39 weeks non-rodent (chronic).
