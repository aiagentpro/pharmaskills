# Schedule of activities CSV layout

Written for this project; checked by `pharmaskills protocol check-soa`.

```text
item,SCR,BL,W4
visit_name,Screening,Baseline,Week 4
nominal_day,-28,1,29
window,-28 to -1 d,n/a,+/-3 d
Informed consent,X,,
Vital signs,X,X,X
```

- First column header is `item`; every other header is a unique visit id.
- Three metadata rows are required: `visit_name`, `nominal_day` (integer days from baseline day
  1) and `window`. Every other row is a procedure; any mark (for example `X`) means done.
- Window formats: `+/-3 d`, `+/-2 days`, `-28 to -1 d`, `-3 to +3 d`, `+7 d`, `n/a` (anchor
  visit). Always state the unit in the protocol text.
- Errors: missing metadata row, duplicate or empty visit id, empty or unrecognised window,
  non-integer nominal day, no procedure rows. Warnings: nominal days out of order, a
  procedure never scheduled, a visit with no procedures.
- ICH M11 section 1.3 shows the same table; keep both in sync.
