# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Health economics: ICER with dominance logic, one-way sensitivity, budget impact."""

from __future__ import annotations

import math
from typing import Any

from pharmaskills.stats.samplesize import StatsInputError

Strategy = tuple[str, float, float]  # name, cost, effect


def _quadrant(d_cost: float, d_effect: float) -> str:
    if d_cost <= 0 and d_effect >= 0 and (d_cost < 0 or d_effect > 0):
        return "dominant"
    if d_cost >= 0 and d_effect <= 0 and (d_cost > 0 or d_effect < 0):
        return "dominated"
    if d_cost == 0 and d_effect == 0:
        return "equivalent"
    if d_cost > 0:
        return "northeast"
    return "southwest"


def pairwise_icer(
    cost0: float, effect0: float, cost1: float, effect1: float, wtp: float | None = None
) -> dict[str, Any]:
    """ICER = (C1 - C0) / (E1 - E0) for intervention (1) versus comparator (0)."""
    d_cost, d_effect = cost1 - cost0, effect1 - effect0
    cls = _quadrant(d_cost, d_effect)
    icer: float | None = None
    if d_effect != 0 and cls in ("northeast", "southwest"):
        icer = d_cost / d_effect
    out: dict[str, Any] = {
        "incremental_cost": d_cost,
        "incremental_effect": d_effect,
        "classification": cls,
        "icer": icer,
        "icer_note": (
            "ICER not reported: intervention is dominant, dominated or equivalent"
            if icer is None
            else (
                "south-west quadrant: cheaper and less effective; ICER is the saving per unit "
                "of effect lost, acceptable only if it exceeds the threshold"
                if cls == "southwest"
                else "north-east quadrant: more costly and more effective"
            )
        ),
    }
    if wtp is not None:
        if wtp < 0:
            raise StatsInputError("wtp threshold must be non-negative")
        out["wtp"] = wtp
        out["net_monetary_benefit"] = wtp * d_effect - d_cost
        if cls == "dominant":
            ce: bool | None = True
        elif cls in ("dominated", "equivalent"):
            ce = False
        else:
            assert icer is not None
            ce = icer <= wtp if cls == "northeast" else icer >= wtp
        out["cost_effective_at_wtp"] = ce
    return out


def icer_analysis(strategies: list[Strategy], wtp: float | None = None) -> dict[str, Any]:
    """Two strategies: first = comparator, second = intervention (given order).

    More than two: sort by cost, remove strictly dominated, then remove extendedly dominated
    strategies until ICERs increase along the frontier.
    """
    if len(strategies) < 2:
        raise StatsInputError("at least two strategies are required")
    names = [s[0] for s in strategies]
    if len(set(names)) != len(names):
        raise StatsInputError("strategy names must be unique")
    if len(strategies) == 2:
        (n0, c0, e0), (n1, c1, e1) = strategies
        res = pairwise_icer(c0, e0, c1, e1, wtp)
        res.update({"comparator": n0, "intervention": n1, "n_strategies": 2})
        return res
    ordered = sorted(strategies, key=lambda s: (s[1], -s[2]))
    status: dict[str, str] = {}
    # strict dominance: another strategy at lower or equal cost with higher or equal effect
    frontier: list[Strategy] = []
    for s in ordered:
        if frontier and s[2] <= max(f[2] for f in frontier):
            status[s[0]] = "dominated"
        else:
            frontier.append(s)
    # extended dominance
    changed = True
    while changed and len(frontier) > 2:
        changed = False
        icers = [
            (frontier[i][1] - frontier[i - 1][1]) / (frontier[i][2] - frontier[i - 1][2])
            for i in range(1, len(frontier))
        ]
        for i in range(1, len(icers)):
            if icers[i] < icers[i - 1]:
                status[frontier[i][0]] = "extendedly dominated"
                del frontier[i]
                changed = True
                break
    rows: list[dict[str, Any]] = []
    prev: Strategy | None = None
    for s in ordered:
        row: dict[str, Any] = {"strategy": s[0], "cost": s[1], "effect": s[2]}
        if s[0] in status:
            row["status"] = status[s[0]]
            row["icer_vs_previous"] = None
        else:
            row["status"] = "frontier"
            if prev is None:
                row["icer_vs_previous"] = None
                row["compared_with"] = None
            else:
                row["icer_vs_previous"] = (s[1] - prev[1]) / (s[2] - prev[2])
                row["compared_with"] = prev[0]
                if wtp is not None:
                    row["within_wtp"] = row["icer_vs_previous"] <= wtp
            prev = s
        rows.append(row)
    out: dict[str, Any] = {"n_strategies": len(strategies), "table": rows}
    if wtp is not None:
        within = [r for r in rows if r["status"] == "frontier" and r.get("within_wtp", True)]
        out["wtp"] = wtp
        out["preferred_at_wtp"] = within[-1]["strategy"] if within else None
    return out


def _icer_value(c0: float, e0: float, c1: float, e1: float) -> float | None:
    de = e1 - e0
    if de == 0:
        return None
    return (c1 - c0) / de


def icer_sensitivity(
    cost0: float, effect0: float, cost1: float, effect1: float, vary_pct: float = 20.0
) -> list[dict[str, Any]]:
    """One-way: vary each input by -/+ vary_pct percent; rows sorted by ICER swing."""
    if not (0 < vary_pct < 100):
        raise StatsInputError("vary_pct must be between 0 and 100 (exclusive)")
    f = vary_pct / 100.0
    base = _icer_value(cost0, effect0, cost1, effect1)
    names = ("cost_comparator", "cost_intervention", "effect_comparator", "effect_intervention")
    base_vals = (cost0, cost1, effect0, effect1)
    rows: list[dict[str, Any]] = []
    for i, nm in enumerate(names):
        res: list[float | None] = []
        for mult in (1 - f, 1 + f):
            v = list(base_vals)
            v[i] = v[i] * mult
            res.append(_icer_value(v[0], v[2], v[1], v[3]))
        defined = [r for r in res if r is not None]
        swing = abs(max(defined) - min(defined)) if len(defined) == 2 else math.inf
        rows.append(
            {
                "parameter": nm,
                "low_value": base_vals[i] * (1 - f),
                "high_value": base_vals[i] * (1 + f),
                "icer_at_low": res[0],
                "icer_at_high": res[1],
                "swing": swing,
                "base_icer": base,
            }
        )
    rows.sort(key=lambda r: r["swing"], reverse=True)
    return rows


def _budget_core(
    pop: list[float], uptake: list[float], c_int: float, c_comp: float
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    cum = 0.0
    for i, (p, u) in enumerate(zip(pop, uptake, strict=True), start=1):
        without = p * c_comp
        with_ = p * (u * c_int + (1 - u) * c_comp)
        net = with_ - without
        cum += net
        rows.append(
            {
                "year": i,
                "population": p,
                "uptake": u,
                "patients_on_intervention": p * u,
                "cost_without_intervention": without,
                "cost_with_intervention": with_,
                "net_budget_impact": net,
                "cumulative_net_budget_impact": cum,
            }
        )
    return rows


def budget_impact(
    population: list[float],
    uptake: list[float],
    cost_intervention: float,
    cost_comparator: float,
    vary_pct: float = 20.0,
) -> dict[str, Any]:
    """Budget impact by year: with-intervention mix versus all-comparator scenario."""
    if not population or len(population) != len(uptake):
        raise StatsInputError("population and uptake must have the same non-zero length")
    if any(p < 0 for p in population):
        raise StatsInputError("population values must be non-negative")
    if any(not (0 <= u <= 1) for u in uptake):
        raise StatsInputError("uptake values must be between 0 and 1")
    if cost_intervention < 0 or cost_comparator < 0:
        raise StatsInputError("costs must be non-negative")
    if not (0 < vary_pct < 100):
        raise StatsInputError("vary_pct must be between 0 and 100 (exclusive)")
    rows = _budget_core(population, uptake, cost_intervention, cost_comparator)
    total = rows[-1]["cumulative_net_budget_impact"]
    f = vary_pct / 100.0
    sens: list[dict[str, Any]] = []
    for nm in ("cost_intervention", "cost_comparator", "population", "uptake"):
        vals: list[float] = []
        for mult in (1 - f, 1 + f):
            p, u, ci, cc = list(population), list(uptake), cost_intervention, cost_comparator
            if nm == "cost_intervention":
                ci *= mult
            elif nm == "cost_comparator":
                cc *= mult
            elif nm == "population":
                p = [x * mult for x in p]
            else:
                u = [min(x * mult, 1.0) for x in u]
            vals.append(_budget_core(p, u, ci, cc)[-1]["cumulative_net_budget_impact"])
        sens.append(
            {
                "parameter": nm,
                "cumulative_at_low": vals[0],
                "cumulative_at_high": vals[1],
                "swing": abs(vals[1] - vals[0]),
            }
        )
    sens.sort(key=lambda r: r["swing"], reverse=True)
    return {
        "years": rows,
        "total_net_budget_impact": total,
        "sensitivity": sens,
        "vary_pct": vary_pct,
        "assumptions": [
            "Net impact = population x uptake x (cost intervention - cost comparator) per year.",
            "Comparator scenario: all patients on the comparator; no discounting.",
            "Cost per patient is per year of the horizon and includes all relevant costs "
            "from the payer perspective as supplied.",
            "Uptake is the share of the eligible population on the intervention each year.",
        ],
    }
