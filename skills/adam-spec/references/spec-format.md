# Spec and expected-values formats

## `adam_spec.yaml` (validated by `pharmaskills adam build`; unknown keys are errors)

```yaml
study: PSK-001
arms: {PBO: {trt: Placebo, n: 1}, ACT: {trt: Active 10 mg, n: 2}}
not_randomised_armcds: [SCRNFAIL, NOTASSGN, NOTTRT]
safety_min_dose: 0.0
age_bands: [{label: "<45", n: 1, high: 44}, {label: ">=45", n: 2, low: 45}]
ae: {followup_days: 30, partial_start: conservative, partial_end: latest,
     missing_start_is_emergent: true, severity: {MILD: 1, MODERATE: 2, SEVERE: 3}}
```

## `expected_values.yaml` (read by `pharmaskills adam test --expected`)

```yaml
adsl:
  subjects:                       # per subject, any ADSL variable; dates as ISO strings
    PSK-001-101-001: {SAFFL: Y, TRT01A: Active 10 mg, TRTSDT: "2025-02-15"}
  counts: {SAFFL: {Y: 120, N: 18}}
adae:
  records:                        # per USUBJID and AESEQ, any ADAE variable
    - {USUBJID: PSK-001-101-007, AESEQ: 1, TRTEMFL: null}
  counts: {TRTEMFL: {Y: 161}}
```

Exit codes: 0 all checks passed, 1 input or spec error, 2 at least one check failed (the report
JSON lists every check with its detail).
