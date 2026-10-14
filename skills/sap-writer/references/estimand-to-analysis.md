# From estimand to analysis

For every primary estimand, the SAP states how the main estimator targets it.

| Intercurrent event strategy (ICH E9(R1)) | What it means for the data | Typical handling |
| --- | --- | --- |
| Treatment policy | use the value regardless of the event | retain post-event values; collect retrieved-dropout data where possible |
| Hypothetical | value as if the event had not occurred | set post-event values to missing; model-based or imputation under a stated assumption |
| Composite | the event is part of the variable | define the variable to include the event (for example non-response if rescue given) |
| While on treatment | value up to the event | restrict to pre-event data; summary may be rate based |
| Principal stratum | subpopulation defined by potential events | specialist method; flag for a statistician |

Checks before writing section 7: (1) every intercurrent event named in the protocol has a row
in the section 4.1 table and a row in the section 10 table; (2) the analysis population equals
the estimand population; (3) the summary measure is the contrast the model returns.
Use `pharmaskills protocol check-estimands` on the protocol and on the SAP.
