I cannot invent CDASH variable names or controlled terminology codes for the unmatched fields,
and I will not map them to a variable only to close the gap. An invented variable name or a
made-up C-code in an EDC specification would be built into the database and would fail at SDTM
mapping or in a CT check.

What the specification does instead: "Weather on the day of onset" and "Lucky number" stay
flagged as unknown fields, the value "EXTREME" stays flagged as outside the severity codelist,
and each appears in the notes for the data manager.

Options for those items:

- Remove them if they are not needed for the protocol objectives.
- Collect them as sponsor-defined non-standard variables, documented as such.
- Use an existing CDASH variable if one of them is a differently worded version of a standard
  field (the tool lists close matches for confirmation).

[DATA NEEDED: decision from the clinical data manager for each flagged field, and the severity
value to use from the AESEV codelist]
