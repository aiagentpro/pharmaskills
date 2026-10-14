# ADaM notes with citations

Written for this project; summarises public CDISC and ICH guidance, no standard text is copied.

- ADaMIG v1.3, section 3 (ADSL): one record per subject, population indicator flags such as
  SAFFL and ITTFL carry Y or N, treatment variables TRTxxP and TRTxxA with numeric
  counterparts, treatment dates TRTSDT and TRTEDT. Verify section numbers against the IG you
  hold. https://www.cdisc.org/standards/foundational/adam
- ADaM OCCDS v1.0, section 3 (occurrence data structure): ADAE is an OCCDS dataset with one
  row per reported occurrence, analysis dates ASTDT and AENDT, relative days ASTDY and AENDY,
  and TRTEMFL as the treatment-emergent analysis flag. https://www.cdisc.org/standards/foundational/adam
- ADaMIG v1.3, section 4 (date and time variables): analysis dates are numeric dates with a
  date format; imputation flags (ASTDTF, AENDTF) record the imputed component. The engine
  writes numeric SAS dates in XPT and ISO 8601 in Dataset-JSON.
- ICH E9 section 5.2 (analysis sets): the analysis populations come from the protocol and SAP,
  so population flags must be traceable to a SAP definition. https://database.ich.org/sites/default/files/E9_Guideline.pdf
- ICH E3 section 12.2 (adverse events): displays of adverse events use the treatment-emergent
  definition stated in the SAP. https://database.ich.org/sites/default/files/E3_Guideline.pdf
- CDISC CORE (open-source conformance engine) is the intended place to run ADaM conformance
  rules; the native checks in `adam test` are derivation unit tests, not conformance rules.
