# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Sample size calculators (pure, deterministic).

Two-sample t (exact noncentral-t search), two proportions (normal approximation),
log-rank (Schoenfeld 1981), non-inferiority and equivalence (normal approximation),
dropout inflation, allocation ratio and a sensitivity table.

Allocation ratio ``ratio`` is n2 / n1 (group 2 is the control for proportions designs).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from scipy.stats import nct, norm, t


class StatsInputError(ValueError):
    """Invalid user input (maps to CLI exit code 2)."""


DESIGNS = (
    "two-means",
    "two-proportions",
    "logrank",
    "noninf-means",
    "noninf-proportions",
    "equiv-means",
    "equiv-proportions",
)


def _z(p: float) -> float:
    return float(norm.ppf(p))


def check_open_unit(name: str, value: float) -> None:
    if not (0.0 < value < 1.0):
        raise StatsInputError(f"{name} must be strictly between 0 and 1, got {value}")


def check_positive(name: str, value: float) -> None:
    if not (value > 0.0) or math.isinf(value) or math.isnan(value):
        raise StatsInputError(f"{name} must be a positive finite number, got {value}")


def _check_common(power: float, alpha: float, ratio: float, dropout: float, sides: int) -> None:
    check_open_unit("power", power)
    check_open_unit("alpha", alpha)
    check_positive("ratio", ratio)
    if not (0.0 <= dropout < 1.0):
        raise StatsInputError(f"dropout must be in [0, 1), got {dropout}")
    if sides not in (1, 2):
        raise StatsInputError(f"sides must be 1 or 2, got {sides}")


@dataclass
class SampleSizeResult:
    """Result with formula, inputs and assumptions for the report."""

    design: str
    formula: str
    inputs: dict[str, Any]
    n1: int
    n2: int
    n_total: int
    n1_enrolled: int
    n2_enrolled: int
    n_total_enrolled: int
    events: int | None = None
    achieved_power: float | None = None
    assumptions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "design": self.design,
            "formula": self.formula,
            "inputs": self.inputs,
            "n_group1": self.n1,
            "n_group2": self.n2,
            "n_total": self.n_total,
            "n_group1_enrolled": self.n1_enrolled,
            "n_group2_enrolled": self.n2_enrolled,
            "n_total_enrolled": self.n_total_enrolled,
            "events": self.events,
            "achieved_power": self.achieved_power,
            "assumptions": list(self.assumptions),
        }


def inflate_for_dropout(n: int, dropout: float) -> int:
    """Enrolled number needed so that n completers remain: ceil(n / (1 - dropout))."""
    if not (0.0 <= dropout < 1.0):
        raise StatsInputError(f"dropout must be in [0, 1), got {dropout}")
    return math.ceil(n / (1.0 - dropout) - 1e-9)


def _finish(
    design: str,
    formula: str,
    inputs: dict[str, Any],
    n1: int,
    n2: int,
    dropout: float,
    assumptions: list[str],
    events: int | None = None,
    achieved_power: float | None = None,
) -> SampleSizeResult:
    e1 = inflate_for_dropout(n1, dropout)
    e2 = inflate_for_dropout(n2, dropout)
    assumptions = [*assumptions]
    if dropout > 0:
        assumptions.append(
            f"Dropout {dropout:.1%} applied per group: n_enrolled = ceil(n / (1 - dropout))."
        )
    else:
        assumptions.append("No dropout inflation applied.")
    return SampleSizeResult(
        design=design,
        formula=formula,
        inputs=inputs,
        n1=n1,
        n2=n2,
        n_total=n1 + n2,
        n1_enrolled=e1,
        n2_enrolled=e2,
        n_total_enrolled=e1 + e2,
        events=events,
        achieved_power=achieved_power,
        assumptions=assumptions,
    )


def power_two_means_t(
    n1: int, n2: int, delta: float, sd: float, alpha: float = 0.05, sides: int = 2
) -> float:
    """Exact power of the pooled two-sample t test (noncentral t)."""
    df = n1 + n2 - 2
    ncp = delta / (sd * math.sqrt(1.0 / n1 + 1.0 / n2))
    if sides == 2:
        tc = float(t.ppf(1 - alpha / 2, df))
        return float(1 - nct.cdf(tc, df, ncp) + nct.cdf(-tc, df, ncp))
    tc = float(t.ppf(1 - alpha, df))
    return float(1 - nct.cdf(tc, df, ncp))


def two_means(
    delta: float,
    sd: float,
    power: float = 0.8,
    alpha: float = 0.05,
    sides: int = 2,
    ratio: float = 1.0,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Two independent means, pooled t test, smallest n1 with exact power >= target."""
    _check_common(power, alpha, ratio, dropout, sides)
    check_positive("sd", sd)
    if delta == 0:
        raise StatsInputError("delta (difference in means) must be non-zero")
    d = abs(delta)
    a = alpha / sides
    n_norm = (_z(1 - a) + _z(power)) ** 2 * sd**2 * (1 + 1 / ratio) / d**2
    n1 = max(2, math.floor(n_norm))
    while True:
        n2 = max(2, math.ceil(ratio * n1 - 1e-9))
        pw = power_two_means_t(n1, n2, d, sd, alpha, sides)
        if pw >= power:
            break
        n1 += 1
    return _finish(
        "two-means",
        "Smallest n1 such that power of the pooled two-sample t test (noncentral t, "
        "df = n1 + n2 - 2, ncp = delta / (sd * sqrt(1/n1 + 1/n2))) >= target; "
        "starting value n1 = (z_{1-alpha/sides} + z_{power})^2 sd^2 (1 + 1/k) / delta^2",
        {
            "delta": delta,
            "sd": sd,
            "power": power,
            "alpha": alpha,
            "sides": sides,
            "ratio": ratio,
            "dropout": dropout,
        },
        n1,
        n2,
        dropout,
        [
            "Equal variances in both groups, common SD as supplied.",
            "Normally distributed outcome; pooled-variance t test.",
            f"{sides}-sided test at alpha = {alpha}; allocation ratio n2/n1 = {ratio}.",
            f"Normal-approximation starting value {n_norm:.2f} per group 1.",
        ],
        achieved_power=pw,
    )


def _prop_n(p1: float, p2: float, ratio: float, za: float, zb: float, gap: float) -> int:
    pbar = (p1 + ratio * p2) / (1 + ratio)
    num = (
        za * math.sqrt((1 + 1 / ratio) * pbar * (1 - pbar))
        + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / ratio)
    ) ** 2
    return math.ceil(num / gap**2 - 1e-9)


def two_proportions(
    p1: float,
    p2: float,
    power: float = 0.8,
    alpha: float = 0.05,
    sides: int = 2,
    ratio: float = 1.0,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Two proportions, normal approximation without continuity correction."""
    _check_common(power, alpha, ratio, dropout, sides)
    check_open_unit("p1", p1)
    check_open_unit("p2", p2)
    if p1 == p2:
        raise StatsInputError("p1 and p2 must differ")
    n1 = _prop_n(p1, p2, ratio, _z(1 - alpha / sides), _z(power), p1 - p2)
    n2 = math.ceil(ratio * n1 - 1e-9)
    return _finish(
        "two-proportions",
        "n1 = [z_{1-a} sqrt((1 + 1/k) pbar (1 - pbar)) + z_{power} sqrt(p1 q1 + p2 q2 / k)]^2 "
        "/ (p1 - p2)^2, pbar = (p1 + k p2) / (1 + k), a = alpha / sides",
        {
            "p1": p1,
            "p2": p2,
            "power": power,
            "alpha": alpha,
            "sides": sides,
            "ratio": ratio,
            "dropout": dropout,
        },
        n1,
        n2,
        dropout,
        [
            "Large-sample normal approximation, no continuity correction.",
            "Pooled variance under H0, unpooled under H1.",
            f"{sides}-sided test at alpha = {alpha}; allocation ratio n2/n1 = {ratio}.",
        ],
    )


def logrank(
    hazard_ratio: float,
    power: float = 0.8,
    alpha: float = 0.05,
    sides: int = 2,
    ratio: float = 1.0,
    event_prob: float | None = None,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Schoenfeld events: d = (z_a + z_b)^2 (1 + k)^2 / (k (ln HR)^2); N = d / P(event)."""
    _check_common(power, alpha, ratio, dropout, sides)
    check_positive("hazard_ratio", hazard_ratio)
    if hazard_ratio == 1.0:
        raise StatsInputError("hazard_ratio must differ from 1")
    if event_prob is not None:
        check_open_unit("event_prob", event_prob)
    za = _z(1 - alpha / sides)
    zb = _z(power)
    d = math.ceil((za + zb) ** 2 * (1 + ratio) ** 2 / (ratio * math.log(hazard_ratio) ** 2) - 1e-9)
    assumptions = [
        "Proportional hazards over follow-up.",
        "Schoenfeld approximation; events (not patients) drive power.",
        f"{sides}-sided test at alpha = {alpha}; allocation ratio n2/n1 = {ratio}.",
    ]
    inputs = {
        "hazard_ratio": hazard_ratio,
        "power": power,
        "alpha": alpha,
        "sides": sides,
        "ratio": ratio,
        "event_prob": event_prob,
        "dropout": dropout,
    }
    formula = (
        "d = (z_{1-a} + z_{power})^2 (1 + k)^2 / (k (ln HR)^2); "
        "N = d / P(event) when an overall event probability is supplied"
    )
    if event_prob is None:
        assumptions.append("No event probability supplied: total N not computed.")
        return _finish("logrank", formula, inputs, 0, 0, dropout, assumptions, events=d)
    n_total = math.ceil(d / event_prob - 1e-9)
    n1 = math.ceil(n_total / (1 + ratio) - 1e-9)
    n2 = math.ceil(ratio * n1 - 1e-9)
    assumptions.append(f"Overall probability of an event by end of follow-up = {event_prob}.")
    return _finish("logrank", formula, inputs, n1, n2, dropout, assumptions, events=d)


def noninf_means(
    margin: float,
    sd: float,
    delta: float = 0.0,
    power: float = 0.8,
    alpha: float = 0.025,
    ratio: float = 1.0,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Non-inferiority, means: n1 = (z_a + z_b)^2 sd^2 (1 + 1/k) / (delta + margin)^2."""
    _check_common(power, alpha, ratio, dropout, 1)
    check_positive("margin", margin)
    check_positive("sd", sd)
    if delta + margin <= 0:
        raise StatsInputError("true difference must be greater than -margin (delta + margin > 0)")
    n1 = math.ceil(
        (_z(1 - alpha) + _z(power)) ** 2 * sd**2 * (1 + 1 / ratio) / (delta + margin) ** 2 - 1e-9
    )
    n2 = math.ceil(ratio * n1 - 1e-9)
    return _finish(
        "noninf-means",
        "n1 = (z_{1-alpha} + z_{power})^2 sd^2 (1 + 1/k) / (delta + margin)^2",
        {
            "margin": margin,
            "sd": sd,
            "delta": delta,
            "power": power,
            "alpha": alpha,
            "ratio": ratio,
            "dropout": dropout,
        },
        n1,
        n2,
        dropout,
        [
            "H0: mu_new - mu_control <= -margin (higher is better); delta = true difference.",
            "alpha is the ONE-sided level as supplied (0.025 matches a 2-sided 0.05 convention).",
            "Normal approximation, common SD.",
        ],
    )


def equiv_means(
    margin: float,
    sd: float,
    delta: float = 0.0,
    power: float = 0.8,
    alpha: float = 0.05,
    ratio: float = 1.0,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Equivalence (TOST), means: n1 = (z_a + z_{b/2})^2 sd^2 (1 + 1/k) / (margin - |delta|)^2."""
    _check_common(power, alpha, ratio, dropout, 1)
    check_positive("margin", margin)
    check_positive("sd", sd)
    if abs(delta) >= margin:
        raise StatsInputError("|delta| must be smaller than the equivalence margin")
    beta = 1 - power
    n1 = math.ceil(
        (_z(1 - alpha) + _z(1 - beta / 2)) ** 2
        * sd**2
        * (1 + 1 / ratio)
        / (margin - abs(delta)) ** 2
        - 1e-9
    )
    n2 = math.ceil(ratio * n1 - 1e-9)
    return _finish(
        "equiv-means",
        "n1 = (z_{1-alpha} + z_{1-beta/2})^2 sd^2 (1 + 1/k) / (margin - |delta|)^2 (TOST)",
        {
            "margin": margin,
            "sd": sd,
            "delta": delta,
            "power": power,
            "alpha": alpha,
            "ratio": ratio,
            "dropout": dropout,
        },
        n1,
        n2,
        dropout,
        [
            "Two one-sided tests, each at the one-sided alpha supplied.",
            "Normal approximation, common SD, symmetric margin.",
        ],
    )


def noninf_proportions(
    p1: float,
    p2: float,
    margin: float,
    power: float = 0.8,
    alpha: float = 0.025,
    ratio: float = 1.0,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Non-inferiority, proportions (p1 new, p2 control, higher is better)."""
    _check_common(power, alpha, ratio, dropout, 1)
    check_open_unit("p1", p1)
    check_open_unit("p2", p2)
    check_positive("margin", margin)
    gap = p1 - p2 + margin
    if gap <= 0:
        raise StatsInputError("p1 - p2 + margin must be positive")
    num = (_z(1 - alpha) + _z(power)) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2) / ratio)
    n1 = math.ceil(num / gap**2 - 1e-9)
    n2 = math.ceil(ratio * n1 - 1e-9)
    return _finish(
        "noninf-proportions",
        "n1 = (z_{1-alpha} + z_{power})^2 (p1 q1 + p2 q2 / k) / (p1 - p2 + margin)^2",
        {
            "p1": p1,
            "p2": p2,
            "margin": margin,
            "power": power,
            "alpha": alpha,
            "ratio": ratio,
            "dropout": dropout,
        },
        n1,
        n2,
        dropout,
        [
            "H0: p_new - p_control <= -margin; alpha is the ONE-sided level as supplied.",
            "Unpooled-variance normal approximation (Chow, Shao, Wang).",
        ],
    )


def equiv_proportions(
    p1: float,
    p2: float,
    margin: float,
    power: float = 0.8,
    alpha: float = 0.05,
    ratio: float = 1.0,
    dropout: float = 0.0,
) -> SampleSizeResult:
    """Equivalence (TOST), proportions."""
    _check_common(power, alpha, ratio, dropout, 1)
    check_open_unit("p1", p1)
    check_open_unit("p2", p2)
    check_positive("margin", margin)
    gap = margin - abs(p1 - p2)
    if gap <= 0:
        raise StatsInputError("|p1 - p2| must be smaller than the equivalence margin")
    beta = 1 - power
    num = (_z(1 - alpha) + _z(1 - beta / 2)) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2) / ratio)
    n1 = math.ceil(num / gap**2 - 1e-9)
    n2 = math.ceil(ratio * n1 - 1e-9)
    return _finish(
        "equiv-proportions",
        "n1 = (z_{1-alpha} + z_{1-beta/2})^2 (p1 q1 + p2 q2 / k) / (margin - |p1 - p2|)^2",
        {
            "p1": p1,
            "p2": p2,
            "margin": margin,
            "power": power,
            "alpha": alpha,
            "ratio": ratio,
            "dropout": dropout,
        },
        n1,
        n2,
        dropout,
        [
            "Two one-sided tests, each at the one-sided alpha supplied.",
            "Unpooled-variance normal approximation, symmetric margin.",
        ],
    )


_DISPATCH: dict[str, Callable[..., SampleSizeResult]] = {
    "two-means": two_means,
    "two-proportions": two_proportions,
    "logrank": logrank,
    "noninf-means": noninf_means,
    "noninf-proportions": noninf_proportions,
    "equiv-means": equiv_means,
    "equiv-proportions": equiv_proportions,
}


def compute(design: str, **params: Any) -> SampleSizeResult:
    """Dispatch by design name; unknown names raise StatsInputError."""
    fn = _DISPATCH.get(design)
    if fn is None:
        raise StatsInputError(f"unknown design {design!r}; choose from {', '.join(DESIGNS)}")
    try:
        return fn(**params)
    except TypeError as exc:
        raise StatsInputError(f"missing or unexpected parameter for {design}: {exc}") from exc


def _scale_effect(design: str, params: dict[str, Any], scale: float) -> dict[str, Any]:
    out = dict(params)
    if design == "two-means":
        out["delta"] = params["delta"] * scale
    elif design == "two-proportions":
        out["p1"] = params["p2"] + (params["p1"] - params["p2"]) * scale
    elif design == "logrank":
        out["hazard_ratio"] = math.exp(math.log(params["hazard_ratio"]) * scale)
    elif design.startswith("noninf"):
        out["margin"] = params["margin"] * scale
    else:
        out["margin"] = params["margin"] * scale
    return out


def sensitivity_table(
    design: str,
    params: dict[str, Any],
    scales: tuple[float, ...] = (0.8, 0.9, 1.0, 1.1, 1.2),
    powers: tuple[float, ...] = (0.8, 0.85, 0.9, 0.95),
) -> list[dict[str, Any]]:
    """Vary the effect size (scaled by ``scales``) and power; infeasible cells carry an error."""
    rows: list[dict[str, Any]] = []
    for scale in scales:
        for pw in powers:
            p = _scale_effect(design, params, scale)
            p["power"] = pw
            row: dict[str, Any] = {"effect_scale": scale, "power": pw}
            try:
                res = compute(design, **p)
                row["n_group1"] = res.n1
                row["n_total"] = res.n_total
                row["events"] = res.events
            except StatsInputError as exc:
                row["error"] = str(exc)
            rows.append(row)
    return rows
