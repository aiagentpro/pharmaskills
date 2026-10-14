# CDASH forms covered by `pharmaskills cdash`

Written for this project. CDASH is the CDISC standard for data collection fields
(https://www.cdisc.org/standards/foundational/cdash). The variable table in
`src/pharmaskills/cdash/data/cdash.yaml` is a working subset authored for this project from the
public CDASH model structure and is not a copy of the CDASHIG. Verify names, core designations
and codelists against the CDASHIG version in use.

| Form | Variables covered (examples) | Codelists used |
| --- | --- | --- |
| AE adverse events | AETERM, AESTDAT, AEENDAT, AEONGO, AESEV, AESER, AEACN, AEREL, AEOUT, seriousness criteria | NY, AESEV, ACN, OUT |
| CM concomitant medications | CMTRT, CMINDC, CMDOSE, CMDOSU, CMROUTE, CMSTDAT, CMENDAT, CMONGO | NY, UNIT, FRM, ROUTE |
| DM demographics | BRTHDAT, AGE, AGEU, SEX, RACE, ETHNIC | AGEU, SEX |
| VS vital signs | VSDAT, VSTIM, VSTEST, VSORRES, VSORRESU, VSPOS | VSTEST, VSRESU, POSITION |
| LB laboratory | LBDAT, LBTIM, LBTEST, LBORRES, LBORRESU, LBSPEC, LBFAST | LBTEST, UNIT, NY |
| EX exposure | EXTRT, EXDOSE, EXDOSU, EXDOSFRM, EXROUTE, EXSTDAT, EXENDAT | UNIT, FRM, ROUTE |

**Core designations.** HR highly recommended, RC recommended or conditional, O optional. The
`missing_highly_recommended` list in each report names HR variables no field maps to.

**Matching.** Exact match on the variable label or name, then alias match, then a close
fuzzy match (flagged "confirm"). Anything else is `unknown field`; never rename it to fit.

**Uncertain variables.** Entries marked `uncertain` carry their note into the flag column
(for example AEREL, where the causality scale is sponsor defined).

**Terminology.** Values resolve against the CT package (cache or `--ct-file`) by submission
value, case-insensitive match or synonym, within the variable's codelist. Extensible codelists
accept sponsor terms: the flag says so; document any addition. The project test subset does not
contain every codelist (for example RACE, ETHNIC, FREQ).

**Not covered.** All other CDASH domains (for example PE, EG, DS, IE, MH): the workbook lists
the procedure on the unmapped sheet with a suggested domain to verify.
