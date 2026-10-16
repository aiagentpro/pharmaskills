# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Shelf-life estimation following ICH Q1E (stability data evaluation).

Steps: per-batch regression, ANCOVA poolability tests at the 0.25 level (equality of slopes
first, then of intercepts given a common slope), then the one-sided confidence bound of the
mean regression line and the time at which it meets the acceptance criterion.

Extrapolation limit applied (ICH Q1E, section 2.4.1 summary): at most twice the period
covered by real-time data and not more than 12 months beyond it. Whether any extrapolation
is acceptable also depends on accelerated data and mechanism, which this tool cannot judge.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import f as f_dist
from scipy.stats import t as t_dist

from pharmaskills.stats.samplesize import StatsInputError, check_open_unit

POOL_ALPHA = 0.25
DIRECTIONS = ("decreasing", "increasing")


def read_stability_csv(path: Path | str) -> dict[str, tuple[list[float], list[float]]]:
    """Read batch,time,value into {batch: (times, values)} preserving batch order."""
    out: dict[str, tuple[list[float], list[float]]] = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = [c.strip().lower() for c in (reader.fieldnames or [])]
        missing = [c for c in ("batch", "time", "value") if c not in cols]
        if missing:
            raise StatsInputError(f"missing required column(s): {', '.join(missing)}")
        for lineno, row in enumerate(reader, start=2):
            r = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
            try:
                tm, val = float(r["time"]), float(r["value"])
            except ValueError as exc:
                raise StatsInputError(f"line {lineno}: non-numeric time or value") from exc
            ts, vs = out.setdefault(r["batch"], ([], []))
            ts.append(tm)
            vs.append(val)
    if not out:
        raise StatsInputError("no stability records found")
    return out


class _Model:
    """OLS fit with the pieces needed for bounds."""

    def __init__(self, X: np.ndarray, y: np.ndarray) -> None:
        self.X = X
        n, p = X.shape
        self.beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ self.beta
        self.sse = float(resid @ resid)
        self.df = n - int(np.linalg.matrix_rank(X))
        self.mse = self.sse / self.df if self.df > 0 else float("nan")
        self.xtx_inv = np.linalg.pinv(X.T @ X)

    def bound(
        self, x_fn: Callable[[float], np.ndarray], t: float, conf: float, lower: bool
    ) -> float:
        x = x_fn(t)
        fit = float(x @ self.beta)
        se = math.sqrt(max(self.mse * float(x @ self.xtx_inv @ x), 0.0))
        q = float(t_dist.ppf(conf, self.df))
        return fit - q * se if lower else fit + q * se


def _crossing(
    bound: Callable[[float], float], criterion: float, lower: bool, horizon: float
) -> float | None:
    """First t >= 0 where the bound meets the criterion, or None within the horizon."""

    def violated(v: float) -> bool:
        return v <= criterion if lower else v >= criterion

    if violated(bound(0.0)):
        return 0.0
    step = max(horizon / 4000.0, 0.01)
    prev = 0.0
    t = step
    while t <= horizon + 1e-9:
        if violated(bound(t)):
            lo, hi = prev, t
            for _ in range(80):
                mid = (lo + hi) / 2.0
                if violated(bound(mid)):
                    hi = mid
                else:
                    lo = mid
            return hi
        prev = t
        t += step
    return None


def _scenario(
    name: str,
    description: str,
    model: _Model,
    lines: dict[str, Callable[[float], np.ndarray]],
    criterion: float,
    lower: bool,
    conf: float,
    horizon: float,
    t_obs: float,
) -> dict[str, Any]:
    per: dict[str, float | None] = {}
    for label, fn in lines.items():

        def bound_fn(t: float, fn: Callable[[float], np.ndarray] = fn) -> float:
            return model.bound(fn, t, conf, lower)

        per[label] = _crossing(bound_fn, criterion, lower, horizon)
    finite = [v for v in per.values() if v is not None]
    limit = min(2.0 * t_obs, t_obs + 12.0)
    if not finite:
        est: float | None = None
        status = "no crossing within search horizon"
    else:
        est = min(finite)
        status = "within_data" if est <= t_obs else "extrapolated"
    out: dict[str, Any] = {
        "scenario": name,
        "description": description,
        "residual_df": model.df,
        "residual_mse": model.mse,
        "crossing_by_line_months": per,
        "crossing_months": est,
        "status": status,
        "extrapolation_limit_months": limit,
    }
    if est is not None:
        out["beyond_extrapolation_limit"] = est > limit
        out["proposed_shelf_life_months"] = math.floor(min(est, limit) * 10 + 1e-9) / 10
        if est > limit:
            out["flag"] = (
                f"Crossing at {est:.1f} months lies beyond the ICH Q1E extrapolation limit of "
                f"{limit:.1f} months (min of 2x and +12 months over {t_obs:g} months of "
                "real-time data); the proposed shelf life is capped at the limit."
            )
        elif est > t_obs:
            out["flag"] = (
                f"Crossing at {est:.1f} months extrapolates beyond the {t_obs:g} months of "
                "data; allowed only if Q1E conditions (no significant change on accelerated, "
                "little variability, supporting mechanism) are justified."
            )
    else:
        out["proposed_shelf_life_months"] = limit
        out["flag"] = (
            "Bound does not reach the criterion within the search horizon; the proposal is "
            "the ICH Q1E extrapolation limit, valid only if the Q1E conditions for "
            "extrapolation (little change and variability, supporting data) are justified."
        )
    return out


def evaluate(
    data: dict[str, tuple[list[float], list[float]]],
    criterion: float,
    direction: str = "decreasing",
    confidence: float = 0.95,
    pool_alpha: float = POOL_ALPHA,
) -> dict[str, Any]:
    """ICH Q1E evaluation. ``direction`` is the direction of expected change."""
    if direction not in DIRECTIONS:
        raise StatsInputError(f"direction must be one of {DIRECTIONS}, got {direction!r}")
    check_open_unit("confidence", confidence)
    check_open_unit("pool_alpha", pool_alpha)
    batches = list(data)
    b = len(batches)
    t_all = np.array([t for k in batches for t in data[k][0]], dtype=float)
    y_all = np.array([v for k in batches for v in data[k][1]], dtype=float)
    lab = [i for i, k in enumerate(batches) for _ in data[k][0]]
    n = len(y_all)
    if n <= 2 * b:
        raise StatsInputError(
            f"need more than 2 observations per batch on average (n={n}, batches={b})"
        )
    for k in batches:
        if len(set(data[k][0])) < 2:
            raise StatsInputError(f"batch {k}: needs at least two distinct time points")
    lower = direction == "decreasing"
    t_obs = float(t_all.max())
    horizon = max(4.0 * t_obs, 36.0)

    def dummies() -> np.ndarray:
        d = np.zeros((n, b))
        for r, i in enumerate(lab):
            d[r, i] = 1.0
        return d

    D = dummies()
    X_sep = np.hstack([D, D * t_all[:, None]])
    X_cs = np.hstack([D, t_all[:, None]])
    X_c = np.column_stack([np.ones(n), t_all])
    m_sep, m_cs, m_c = _Model(X_sep, y_all), _Model(X_cs, y_all), _Model(X_c, y_all)

    per_batch = []
    for i, k in enumerate(batches):
        ts, vs = np.array(data[k][0]), np.array(data[k][1])
        slope, icpt = np.polyfit(ts, vs, 1)
        pred = icpt + slope * ts
        ss_tot = float(((vs - vs.mean()) ** 2).sum())
        r2 = 1.0 - float(((vs - pred) ** 2).sum()) / ss_tot if ss_tot > 0 else 1.0
        per_batch.append(
            {
                "batch": k,
                "n": len(vs),
                "intercept": float(icpt),
                "slope_per_month": float(slope),
                "r2": r2,
                "max_time": float(ts.max()),
            }
        )
        del i
    pooled_slope = float(m_c.beta[1])
    pooled_icpt = float(m_c.beta[0])

    poolability: dict[str, Any] = {"alpha": pool_alpha}
    if b > 1:
        f_slope = ((m_cs.sse - m_sep.sse) / (b - 1)) / m_sep.mse
        p_slope = float(f_dist.sf(f_slope, b - 1, m_sep.df))
        f_int = ((m_c.sse - m_cs.sse) / (b - 1)) / m_cs.mse
        p_int = float(f_dist.sf(f_int, b - 1, m_cs.df))
        poolability.update(
            {
                "slopes": {
                    "F": f_slope,
                    "df": [b - 1, m_sep.df],
                    "p": p_slope,
                    "poolable": p_slope > pool_alpha,
                },
                "intercepts": {
                    "F": f_int,
                    "df": [b - 1, m_cs.df],
                    "p": p_int,
                    "poolable": p_int > pool_alpha,
                },
            }
        )
        if p_slope <= pool_alpha:
            chosen = "separate_batches"
        elif p_int <= pool_alpha:
            chosen = "common_slope"
        else:
            chosen = "pooled"
    else:
        chosen = "pooled"
        poolability["note"] = "single batch: poolability not applicable"
    poolability["recommended_scenario"] = chosen

    def line_sep(i: int) -> Callable[[float], np.ndarray]:
        def f(t: float) -> np.ndarray:
            x = np.zeros(2 * b)
            x[i], x[b + i] = 1.0, t
            return x

        return f

    def line_cs(i: int) -> Callable[[float], np.ndarray]:
        def f(t: float) -> np.ndarray:
            x = np.zeros(b + 1)
            x[i], x[b] = 1.0, t
            return x

        return f

    def line_c(t: float) -> np.ndarray:
        return np.array([1.0, t])

    args = (criterion, lower, confidence, horizon, t_obs)
    scenarios = [
        _scenario(
            "pooled",
            "single common regression line (common slope and intercept)",
            m_c,
            {"all batches": line_c},
            *args,
        ),
        _scenario(
            "common_slope",
            "common slope, separate intercepts; worst batch governs",
            m_cs,
            {k: line_cs(i) for i, k in enumerate(batches)},
            *args,
        ),
        _scenario(
            "separate_batches",
            "separate line per batch; worst batch governs",
            m_sep,
            {k: line_sep(i) for i, k in enumerate(batches)},
            *args,
        ),
    ]
    if b == 1:
        scenarios = scenarios[:1]
    rec = next(s for s in scenarios if s["scenario"] == chosen)
    return {
        "criterion": criterion,
        "direction": direction,
        "confidence_one_sided": confidence,
        "bound_used": "lower" if lower else "upper",
        "data_period_months": t_obs,
        "extrapolation_rule": "at most 2x the real-time data period and at most +12 months",
        "per_batch": per_batch,
        "pooled_fit": {
            "intercept": pooled_icpt,
            "slope_per_month": pooled_slope,
            "residual_mse": m_c.mse,
            "df": m_c.df,
        },
        "poolability": poolability,
        "scenarios": scenarios,
        "recommended": rec,
        "assumptions": [
            "Linear change with time, normally distributed residuals, constant variance.",
            "Shelf life = first time the one-sided confidence bound of the mean line meets "
            "the acceptance criterion (ICH Q1E).",
            f"Poolability tested by ANCOVA at the {pool_alpha} level: slopes first, then "
            "intercepts given a common slope.",
            "Search horizon for the crossing: max(4 x data period, 36 months).",
            "Data are assumed free of out-of-trend or out-of-specification results; "
            "transformations (e.g. log) are not applied.",
        ],
    }
