# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Disproportionality statistics for spontaneous reports (2x2 table).

Table: a = event with drug, b = no event with drug, c = event without drug,
d = no event without drug.

- PRR = [a / (a + b)] / [c / (c + d)] (Evans 2001), chi-square with and without Yates.
- ROR = ad / bc, 95 percent CI from ln(ROR) +/- 1.96 sqrt(1/a + 1/b + 1/c + 1/d).
- IC = log2[(a + 0.5) / (E + 0.5)], E = (a + b)(a + c) / N (Bate 1998, BCPNN); 95 percent
  credibility limits with the Noren 2006 approximation:
  lower = IC - 3.3 (a + 0.5)^-1/2 - 2 (a + 0.5)^-3/2,
  upper = IC + 2.4 (a + 0.5)^-1/2 - 0.5 (a + 0.5)^-3/2.
- Zero cells: 0.5 added to every cell (flagged in the output).
Flags are statistical screening signals only and never evidence of causality.
"""

from __future__ import annotations

import math
from typing import Any

from pharmaskills.stats.samplesize import StatsInputError

Z975 = 1.959963984540054

LIMITATIONS = [
    "Spontaneous reports are subject to under-reporting and reporting bias (stimulated "
    "reporting, notoriety, media attention).",
    "There is no denominator of exposed patients: incidence and risk cannot be estimated.",
    "Counts may include duplicate reports and unverified or incomplete cases.",
    "Confounding by indication, co-medication and age or sex is not controlled.",
    "Disproportionality measures association in the database only, not causality.",
]


def disproportionality(a: float, b: float, c: float, d: float) -> dict[str, Any]:
    """Compute PRR, ROR and IC with the screening flags."""
    cells = {"a": a, "b": b, "c": c, "d": d}
    for name, v in cells.items():
        if v < 0 or math.isnan(v) or math.isinf(v):
            raise StatsInputError(f"cell {name} must be a non-negative number, got {v}")
        if float(v) != int(v):
            raise StatsInputError(f"cell {name} must be a whole count, got {v}")
    if a + b + c + d <= 0:
        raise StatsInputError("table is empty")
    corrected = any(v == 0 for v in (a, b, c, d))
    if corrected:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    n = a + b + c + d
    prr = (a / (a + b)) / (c / (c + d))
    se_prr = math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
    margins = (a + b) * (c + d) * (a + c) * (b + d)
    chi2 = n * (a * d - b * c) ** 2 / margins
    chi2_yates = n * max(abs(a * d - b * c) - n / 2.0, 0.0) ** 2 / margins
    ror = (a * d) / (b * c)
    se_ror = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    expected = (a + b) * (a + c) / n
    ic = math.log2((a + 0.5) / (expected + 0.5))
    r = (a + 0.5) ** -0.5
    ic_lo = ic - 3.3 * r - 2.0 * r**3
    ic_hi = ic + 2.4 * r - 0.5 * r**3
    evans = prr >= 2.0 and chi2 >= 4.0 and a >= 3
    return {
        "table": {"a": a, "b": b, "c": c, "d": d, "N": n},
        "input_table": cells,
        "continuity_correction_applied": corrected,
        "continuity_correction_note": (
            "A zero cell was present: 0.5 was added to every cell before computing."
            if corrected
            else "No zero cell: no correction applied."
        ),
        "prr": prr,
        "prr_ci95": [
            math.exp(math.log(prr) - Z975 * se_prr),
            math.exp(math.log(prr) + Z975 * se_prr),
        ],
        "chi2": chi2,
        "chi2_yates": chi2_yates,
        "ror": ror,
        "ror_ci95": [
            math.exp(math.log(ror) - Z975 * se_ror),
            math.exp(math.log(ror) + Z975 * se_ror),
        ],
        "expected_count": expected,
        "ic": ic,
        "ic025": ic_lo,
        "ic975": ic_hi,
        "flags": {
            "evans_criteria_met": evans,
            "evans_criteria": "PRR >= 2 and chi-square >= 4 and a >= 3 (uncorrected chi-square)",
            "ic025_gt_0": ic_lo > 0,
            "ror_ci_lower_gt_1": (math.exp(math.log(ror) - Z975 * se_ror) > 1.0),
        },
        "interpretation": (
            "Statistical screening flags only. A flag is a hypothesis for clinical "
            "review, never evidence of causality."
        ),
        "limitations": list(LIMITATIONS),
    }
