# FAERS limitations (written for this project)

- Source: FDA Adverse Event Reporting System via openFDA, https://open.fda.gov/apis/drug/event/
  (openFDA states that reports are not verified and do not prove causation).
- Spontaneous reports are unverified, can be duplicated, and are incomplete or inaccurate in
  places. Under-reporting is substantial and varies by drug, event, time and country.
- No denominator: the number of exposed patients is unknown, so incidence, prevalence and risk
  cannot be calculated. Comparing counts between drugs says nothing about relative safety.
- Reporting is affected by notoriety, litigation, media and label changes.
- The disproportionality background (all other drugs) differs by period and by therapeutic
  area; confounding by indication and co-medication is not controlled.
- Report the data-last-updated date; results change with every quarterly refresh.
