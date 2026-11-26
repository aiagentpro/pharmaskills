# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Reference suite: recompute fixed reference cases to publish a tool accuracy percentage."""

from __future__ import annotations

import math
from typing import Any

from pharmaskills.stats import disproportionality as disp
from pharmaskills.stats import hed, heor, nca, samplesize, shelflife


def _case(name: str, expected: float, got: float, tol: float, source: str) -> dict[str, Any]:
    return {
        "name": name,
        "expected": expected,
        "got": got,
        "tolerance": tol,
        "matched": math.isfinite(got) and abs(got - expected) <= tol,
        "source": source,
    }


def _nca_reference() -> nca.SubjectProfile:
    # C(t) = 100 exp(-0.1 t) after an IV bolus of 100: AUCinf = 100 / 0.1 = 1000 exactly, and
    # the log-down trapezoid is exact for mono-exponential data.
    times = [0.0, 1.0, 2.0, 4.0, 8.0, 12.0, 24.0]
    obs = [nca.Observation(t, 100.0 * math.exp(-0.1 * t)) for t in times]
    return nca.SubjectProfile("REF", 100.0, "iv", obs)


def reference_suite() -> list[dict[str, Any]]:
    """Recompute reference cases; each entry has name, expected, got, matched."""
    cases: list[dict[str, Any]] = []
    ss = samplesize.two_means(delta=0.5, sd=1.0, power=0.9, alpha=0.05)
    cases.append(
        _case(
            "sample size: two means, delta 0.5 SD, power 90%, alpha 0.05 two-sided (per arm)",
            86.0,
            float(ss.n1),
            0.0,
            "noncentral t power calculation; agrees with G*Power and R power.t.test (n = 85.03 "
            "-> 86)",
        )
    )
    h = hed.mrsd({"rat": 50.0})
    cases.append(
        _case(
            "HED: rat NOAEL 50 mg/kg (mg/kg)",
            8.1,
            round(h["hed_mg_per_kg"], 1),
            0.05,
            "FDA 2005 guidance: 50 x 6 / 37 = 8.1 mg/kg",
        )
    )
    d = disp.disproportionality(10, 90, 20, 880)
    cases.append(
        _case(
            "PRR: 2x2 table a=10 b=90 c=20 d=880",
            4.5,
            d["prr"],
            1e-9,
            "hand calculation (10/100) / (20/900)",
        )
    )
    res = nca.nca_subject(_nca_reference())
    cases.append(
        _case(
            "NCA: AUCinf of 100 exp(-0.1 t), IV bolus",
            1000.0,
            float(res["aucinf"]),
            1e-6 * 1000.0,
            "analytic integral 100 / 0.1",
        )
    )
    cases.append(
        _case(
            "NCA: clearance of the same profile (dose 100)",
            0.1,
            float(res["cl"]),
            1e-9,
            "dose / AUCinf = 100 / 1000",
        )
    )
    ic = heor.pairwise_icer(10000.0, 4.0, 30000.0, 5.0)
    cases.append(
        _case(
            "ICER: dC 20000, dE 1.0",
            20000.0,
            float(ic["icer"]),
            1e-9,
            "(30000 - 10000) / (5 - 4)",
        )
    )
    data = {"R1": ([0.0, 3.0, 6.0, 9.0, 12.0], [100.0 - 0.5 * t for t in (0, 3, 6, 9, 12)])}
    sl = shelflife.evaluate(data, criterion=90.0, direction="decreasing")
    cases.append(
        _case(
            "shelf life: noise-free line 100 - 0.5 t, criterion 90 (months)",
            20.0,
            float(sl["recommended"]["crossing_months"]),
            1e-3,
            "analytic: 100 - 0.5 t = 90 at t = 20",
        )
    )
    return cases


def accuracy_pct(cases: list[dict[str, Any]] | None = None) -> float:
    cs = cases if cases is not None else reference_suite()
    return 100.0 * sum(1 for c in cs if c["matched"]) / len(cs)
