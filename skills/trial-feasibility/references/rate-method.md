# Enrolment rate method

Written for this project.

**Definition.** For a completed trial with start date `s`, completion date `c`, enrolment `n`
and listed sites `k`: months `m = (c - s) / 30.4375`, rate `r = n / k / m`, in participants per
site per month. A partial date `YYYY-MM` is read as the first day (start) or last day
(completion) of the month.

**Inclusion rule.** A trial enters the rate only when status is `COMPLETED` and start date,
completion date, enrolment count (above 0), site count (above 0) and `c > s` all exist.
Otherwise it is listed with the reasons, for example `site count missing`. Nothing is imputed.

**Why it is a lower bound.** The registry gives the study completion date, which includes
follow-up and close-out, not the end of enrolment. Real enrolment speed during recruitment is
higher than `r`. Do not use `r` to compute a recruitment end date without stating this.

**Interpretation limits.**
- Single-site and very long trials distort the range; report the median and quartiles.
- Site counts are registry locations, which may include sites that never enrolled.
- Rates ignore screen failure, run-in, seasonality and country mix.
- Enrolment may be an anticipated number for trials without actual counts.

**Exclusion themes.** The tool counts trials whose exclusion section mentions a keyword group
(for example pregnancy, malignancy, renal impairment). The keyword table is authored for this
project and can be replaced with `--themes`. Counting a theme says the topic is mentioned, not
that the criteria are identical.
