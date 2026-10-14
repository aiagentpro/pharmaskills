# prisma.json schema and reconciliation

Written for this project. Flow items follow the PRISMA 2020 flow diagram (Page MJ et al.,
BMJ 2021;372:n71; https://www.prisma-statement.org/prisma-2020-flow-diagram).

```json
{
  "identification": {
    "databases": [{"name": "PubMed query 1", "records": 8}],
    "records_identified": 13,
    "duplicates_removed": 1
  },
  "screening": {
    "records_screened": 12, "records_excluded": 10,
    "reports_sought": 2, "reports_not_retrieved": 0
  },
  "eligibility": {
    "reports_assessed": 2, "reports_excluded": 0,
    "exclusion_reasons": {"wrong population": 0}
  },
  "included": {"studies_included": 2}
}
```

All counts are non-negative integers. `databases` is optional but, when present, must sum to
`records_identified`. `exclusion_reasons` is required when `reports_excluded` is above 0 and must
sum to it.

| Equation | Meaning |
| --- | --- |
| identified = screened + duplicates removed | Every identified record is screened or a duplicate |
| screened = excluded + sought | Every screened record is excluded or sought |
| sought = not retrieved + assessed | Every sought report is retrieved or not |
| assessed = excluded with reasons + included | Every assessed report is excluded with a reason or included |

Empty search: all counts 0 reconcile and the tool reports "no records were identified".
`pharmaskills lit check-prisma` exits 2 and writes a report when an equation fails.

## screening_log.csv

Required columns `pmid`, `decision` (`include` or `exclude`) and `reason`; extra columns
(`title`, `first_found_by`, `stage`) are allowed. Each PMID appears once.
