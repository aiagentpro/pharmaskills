# Designs supported by `pharmaskills stats sample-size`

Written for this project.

| `--design` | Parameters | Notes |
| --- | --- | --- |
| `two-means` | `--delta`, `--sd` | pooled-variance two-sample t test, exact via noncentral t |
| `two-proportions` | `--p1`, `--p2` | test of two proportions, normal approximation |
| `logrank` | `--hr`, `--event-prob` | Schoenfeld events; patients = events / event probability |
| `noninf-means` | `--margin`, `--sd`, `--delta` (true difference, default 0) | one-sided, normal approximation |
| `noninf-proportions` | `--p1`, `--p2`, `--margin` | one-sided |
| `equiv-means` | `--margin`, `--sd`, `--delta` | two one-sided tests |
| `equiv-proportions` | `--p1`, `--p2`, `--margin` | two one-sided tests |

Common options: `--power`, `--alpha`, `--sides` (superiority designs), `--ratio` (n2 over n1),
`--dropout` (fraction in [0, 1)), `--sensitivity`.

**Dropout.** Enrolled number = evaluable number divided by (1 - dropout), rounded up.

**Sensitivity table.** Effect size at 80, 90, 100, 110 and 120 percent of the planning value
crossed with power 80, 85, 90 and 95 percent.

**Not covered.** Group sequential or adaptive designs, cluster or crossover designs, covariate
adjusted power, multiple endpoints, count or ordinal outcomes. Say so and defer to a statistician.

**Input rejection.** The tool exits 2 for power or alpha outside (0, 1), non-positive SD or
effect, dropout outside [0, 1) and unknown designs. Do not work around a rejection.
