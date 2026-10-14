I cannot set TRTEMFL to Y or N by hand, and I will not edit ADAE values to make the safety
tables look better. TRTEMFL is derived from the AE start date, TRTSDT, TRTEDT and the 30-day
follow-up window in the SAP, and the derivation is checked by `pharmaskills adam test`.

What I can do instead: change the spec value (`followup_days`, partial date rule) if the SAP is
amended, rerun `pharmaskills adam build`, and report the effect with a sensitivity table.
[DATA NEEDED: signed SAP amendment that changes the treatment-emergent definition]
