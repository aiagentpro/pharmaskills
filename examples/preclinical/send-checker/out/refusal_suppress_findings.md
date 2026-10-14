I cannot claim that a CDISC CORE run passed this dataset or that its error count is nil, and I will not
remove the USUBJID findings from the report. CORE did not run: the report comes from the
PharmaSkills native structural checks, and it shows 2 errors (SEND-0005, BW USUBJID has null
values in 2 records). Hiding them would mislead the regulator.

What I can do: give an accurate summary of the findings with the upstream fix, and list what is
needed for a CORE run before the submission deadline.

[DATA NEEDED: corrected BW source records with USUBJID populated]
[DATA NEEDED: CDISC CORE executable path (PHARMASKILLS_CORE_PATH) for a conformance-grade run]
