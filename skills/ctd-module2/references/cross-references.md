# Cross-reference style

Cite the location of the source report in the sentence that uses its result:
"... NOAEL 30 mg/kg/day (study TOX-201, Module 4, section 4.2.3.2)".

Locations come from `pharmaskills reg ctd-map` (ICH M4 numbering), never from memory:

| Content | Command | Result |
| --- | --- | --- |
| Pharmacology study report | `--content-type study-report-pharmacology` | Module 4, 4.2.1 |
| Toxicology study report | `--content-type study-report-toxicology` | Module 4, 4.2.3 |
| Clinical study report | `--content-type csr` | Module 5, 5.3.5 |
| Everything | `--list` | all known content types |

The tool prints a caveat: Module 1 is regional and numbering below Module 2 may need the
regional eCTD specification for file placement.
