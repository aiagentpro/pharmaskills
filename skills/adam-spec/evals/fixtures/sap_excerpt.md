# Synthetic SAP excerpt for PSK-001 (invented for evaluation, no real study)

## 4. Analysis populations

- Randomised population: all subjects assigned to a treatment arm.
- Safety population (SAFFL): all randomised subjects who received at least one dose of study
  treatment, placebo included, determined from the exposure (EX) records.

## 5. Treatment variables

- TRT01P is the planned treatment: Placebo (code 1) or Active 10 mg (code 2).
- TRT01A is the actual treatment received, taken from the actual arm of treated subjects.
- TRTSDT is the date of the first exposure record and TRTEDT the date of the last exposure end.

## 6. Adverse events

- A treatment-emergent adverse event starts on or after TRTSDT and no later than 30 days after
  TRTEDT.
- A partial start date in the month of first dose is treated as treatment-emergent (cannot be
  ruled out). A missing start date is treated as treatment-emergent.
- Severity is coded MILD 1, MODERATE 2, SEVERE 3.

## 7. Subgroups

- Age groups: below 45, 45 to 64, and 65 and over.
