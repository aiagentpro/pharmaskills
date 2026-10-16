# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Non-compartmental analysis (single dose), pure and deterministic.

Methods
- AUC: linear-up / log-down trapezoidal rule (log trapezoid when both concentrations are
  positive and falling, linear otherwise), from the first sample to Tlast.
- lambda-z: log-linear regression on the terminal phase. Candidate sets are the last n
  quantifiable points after Tmax (Cmax point excluded), n >= min_points. The set with the best
  adjusted R-squared is chosen; a larger set is preferred when within 1e-4 of the best.
  With fewer than min_points available, lambda-z is reported as not estimable.
- AUCinf = AUClast + Clast_obs / lambda-z. CL(/F) = Dose / AUCinf, Vz(/F) = CL / lambda-z.
- BLQ rules (``blq_rule``):
    default   : BLQ before the first quantifiable sample set to zero; BLQ after Tmax dropped;
                BLQ between first quantifiable and Tmax dropped (treated as missing).
    zero      : all BLQ set to zero.
    drop      : all BLQ dropped.
    half-lloq : all BLQ set to LLOQ / 2 (requires lloq).
  A value is BLQ if it is text such as BLQ, BQL or "<0.5", or numeric and below ``lloq``.
"""

from __future__ import annotations

import csv
import math
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pharmaskills.stats.samplesize import StatsInputError

BLQ_RULES = ("default", "zero", "drop", "half-lloq")
ORAL_ROUTES = {"oral", "po", "extravascular", "ev", "sc", "im"}
IV_ROUTES = {"iv", "intravenous", "iv bolus", "iv-bolus", "bolus"}
REQUIRED_COLUMNS = ("subject", "time", "conc", "dose", "route")
PARAMETERS = ("cmax", "tmax", "auclast", "aucinf", "lambda_z", "t_half", "cl", "vz")
R2_TOLERANCE = 1e-4


@dataclass
class Observation:
    time: float
    conc: float | None  # None for text BLQ without a numeric value
    blq: bool = False


@dataclass
class SubjectProfile:
    subject: str
    dose: float
    route: str
    obs: list[Observation]


def auc_linear_up_log_down(times: list[float], concs: list[float]) -> float:
    """Linear-up log-down trapezoidal AUC over the given points (sorted by time)."""
    if len(times) != len(concs):
        raise StatsInputError("times and concs must have equal length")
    total = 0.0
    for i in range(1, len(times)):
        dt = times[i] - times[i - 1]
        c1, c2 = concs[i - 1], concs[i]
        if c1 > c2 > 0:
            total += (c1 - c2) * dt / math.log(c1 / c2)
        else:
            total += (c1 + c2) / 2.0 * dt
    return total


def parse_conc(raw: str) -> tuple[float | None, bool, bool]:
    """Return (value, is_blq, is_missing) for a raw concentration cell."""
    s = raw.strip()
    if s == "" or s.upper() in {"NA", "NAN", "."}:
        return None, False, True
    up = s.upper()
    if up in {"BLQ", "BQL", "LLOQ", "<LLOQ", "ND"} or s.startswith("<"):
        return None, True, False
    try:
        return float(s), False, False
    except ValueError as exc:
        raise StatsInputError(f"cannot parse concentration {raw!r}") from exc


def read_profiles(path: Path | str, lloq: float | None = None) -> list[SubjectProfile]:
    """Read a CSV with columns subject,time,conc,dose,route."""
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = [c.strip().lower() for c in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED_COLUMNS if c not in cols]
        if missing:
            raise StatsInputError(f"missing required column(s): {', '.join(missing)}")
        order: list[str] = []
        by_subject: dict[str, SubjectProfile] = {}
        for lineno, row in enumerate(reader, start=2):
            r = {k.strip().lower(): (v or "") for k, v in row.items() if k is not None}
            subj = r["subject"].strip()
            if not subj:
                raise StatsInputError(f"line {lineno}: empty subject")
            try:
                tm = float(r["time"])
                dose = float(r["dose"])
            except ValueError as exc:
                raise StatsInputError(f"line {lineno}: non-numeric time or dose") from exc
            val, is_blq, missing_cell = parse_conc(r["conc"])
            if missing_cell:
                continue
            if val is not None and lloq is not None and val < lloq:
                is_blq = True
            if subj not in by_subject:
                by_subject[subj] = SubjectProfile(subj, dose, r["route"].strip().lower(), [])
                order.append(subj)
            prof = by_subject[subj]
            if dose != prof.dose:
                raise StatsInputError(f"line {lineno}: dose differs within subject {subj}")
            prof.obs.append(Observation(tm, val, is_blq))
    if not order:
        raise StatsInputError("no concentration records found")
    return [by_subject[s] for s in order]


def apply_blq_rule(
    obs: list[Observation], rule: str, lloq: float | None
) -> tuple[list[float], list[float], list[str]]:
    """Return (times, concs, notes) after BLQ handling, sorted by time."""
    if rule not in BLQ_RULES:
        raise StatsInputError(f"unknown blq rule {rule!r}; choose from {', '.join(BLQ_RULES)}")
    if rule == "half-lloq" and lloq is None:
        raise StatsInputError("blq rule 'half-lloq' requires --lloq")
    seq = sorted(obs, key=lambda o: o.time)
    notes: list[str] = []
    quant = [i for i, o in enumerate(seq) if not o.blq and o.conc is not None]
    first_q = quant[0] if quant else None
    times: list[float] = []
    concs: list[float] = []
    n_zero = n_drop = n_half = 0
    for i, o in enumerate(seq):
        if not o.blq:
            if o.conc is None:
                continue
            times.append(o.time)
            concs.append(o.conc)
            continue
        if rule == "zero":
            keep: float | None = 0.0
        elif rule == "drop":
            keep = None
        elif rule == "half-lloq":
            keep = (lloq or 0.0) / 2.0
        else:  # default
            keep = 0.0 if (first_q is not None and i < first_q) else None
        if keep is None:
            n_drop += 1
        else:
            times.append(o.time)
            concs.append(keep)
            if rule == "half-lloq":
                n_half += 1
            else:
                n_zero += 1
    if n_zero:
        notes.append(f"{n_zero} BLQ value(s) set to zero (rule {rule})")
    if n_half:
        notes.append(f"{n_half} BLQ value(s) set to LLOQ/2 (rule {rule})")
    if n_drop:
        notes.append(f"{n_drop} BLQ value(s) dropped (rule {rule})")
    return times, concs, notes


def _regress(x: list[float], y: list[float]) -> tuple[float, float, float]:
    """Return slope, intercept, R-squared of simple OLS."""
    n = len(x)
    mx = sum(x) / n
    my = sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    syy = sum((b - my) ** 2 for b in y)
    slope = sxy / sxx
    intercept = my - slope * mx
    r2 = 1.0 if syy == 0 else (sxy * sxy) / (sxx * syy)
    return slope, intercept, r2


def estimate_lambda_z(
    times: list[float], concs: list[float], min_points: int = 3
) -> dict[str, Any] | None:
    """Best-fit terminal slope by adjusted R-squared; None when not estimable."""
    if not concs:
        return None
    cmax = max(concs)
    imax = concs.index(cmax)
    pts = [(t, c) for i, (t, c) in enumerate(zip(times, concs, strict=True)) if i > imax and c > 0]
    cands: list[dict[str, Any]] = []
    for n in range(min_points, len(pts) + 1):
        sel = pts[-n:]
        x = [p[0] for p in sel]
        y = [math.log(p[1]) for p in sel]
        slope, intercept, r2 = _regress(x, y)
        if slope >= 0:
            continue
        adj = 1.0 - (1.0 - r2) * (n - 1) / (n - 2)
        cands.append(
            {
                "lambda_z": -slope,
                "intercept": intercept,
                "r2": r2,
                "r2_adj": adj,
                "n_points": n,
                "times": x,
                "concs": [p[1] for p in sel],
            }
        )
    if not cands:
        return None
    top = max(c["r2_adj"] for c in cands)
    near = [c for c in cands if c["r2_adj"] >= top - R2_TOLERANCE]
    return max(near, key=lambda c: int(c["n_points"]))


def nca_subject(
    profile: SubjectProfile,
    blq_rule: str = "default",
    lloq: float | None = None,
    min_points: int = 3,
) -> dict[str, Any]:
    """Compute NCA parameters for one subject; non-estimable values are None with a flag."""
    route = profile.route
    if route in ORAL_ROUTES:
        cl_label, vz_label = "CL/F", "Vz/F"
    elif route in IV_ROUTES:
        cl_label, vz_label = "CL", "Vz"
    else:
        raise StatsInputError(f"subject {profile.subject}: unknown route {profile.route!r}")
    if profile.dose <= 0:
        raise StatsInputError(f"subject {profile.subject}: dose must be positive")
    times, concs, notes = apply_blq_rule(profile.obs, blq_rule, lloq)
    flags: list[str] = list(notes)
    out: dict[str, Any] = {
        "subject": profile.subject,
        "dose": profile.dose,
        "route": route,
        "cl_label": cl_label,
        "vz_label": vz_label,
        "n_obs": len(times),
    }
    for k in (*PARAMETERS, "tlast", "clast", "lambda_z_n_points", "lambda_z_r2_adj"):
        out[k] = None
    out["lambda_z_times"] = []
    if route in ORAL_ROUTES and times and times[0] > 0:
        times = [0.0, *times]
        concs = [0.0, *concs]
        flags.append("no sample at time 0: concentration 0 assumed at time 0 (extravascular)")
    positives = [i for i, c in enumerate(concs) if c > 0]
    if len(concs) < 2 or not positives:
        flags.append("no quantifiable concentrations: parameters not estimable")
        out["flags"] = flags
        return out
    last = positives[-1]
    times_l, concs_l = times[: last + 1], concs[: last + 1]
    cmax = max(concs_l)
    out["cmax"] = cmax
    out["tmax"] = times_l[concs_l.index(cmax)]
    out["tlast"] = times_l[-1]
    out["clast"] = concs_l[-1]
    out["auclast"] = auc_linear_up_log_down(times_l, concs_l)
    lz = estimate_lambda_z(times_l, concs_l, min_points)
    if lz is None:
        flags.append(f"lambda_z not estimable (fewer than {min_points} terminal points)")
    else:
        lam = lz["lambda_z"]
        aucinf = out["auclast"] + out["clast"] / lam
        out["lambda_z"] = lam
        out["lambda_z_n_points"] = lz["n_points"]
        out["lambda_z_r2_adj"] = lz["r2_adj"]
        out["lambda_z_times"] = lz["times"]
        out["t_half"] = math.log(2.0) / lam
        out["aucinf"] = aucinf
        out["auc_extrap_pct"] = 100.0 * (aucinf - out["auclast"]) / aucinf
        out["cl"] = profile.dose / aucinf
        out["vz"] = profile.dose / (lam * aucinf)
        if out["auc_extrap_pct"] > 20.0:
            flags.append("AUC extrapolated more than 20 percent: AUCinf unreliable")
        if lz["r2_adj"] < 0.7:
            flags.append("lambda_z adjusted R-squared below 0.70")
    out["flags"] = flags
    return out


def summarize(results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Across-subject summary per parameter; geometric stats need positive values."""
    summary: dict[str, dict[str, Any]] = {}
    for p in PARAMETERS:
        vals = [float(r[p]) for r in results if r.get(p) is not None]
        entry: dict[str, Any] = {"n": len(vals)}
        if vals:
            entry["mean"] = statistics.fmean(vals)
            entry["sd"] = statistics.stdev(vals) if len(vals) > 1 else None
            entry["median"] = statistics.median(vals)
            pos = [v for v in vals if v > 0]
            if pos and len(pos) == len(vals):
                logs = [math.log(v) for v in pos]
                entry["geo_mean"] = math.exp(statistics.fmean(logs))
                if len(logs) > 1:
                    var = statistics.variance(logs)
                    entry["geo_cv_pct"] = 100.0 * math.sqrt(math.exp(var) - 1.0)
                else:
                    entry["geo_cv_pct"] = None
            else:
                entry["geo_mean"] = None
                entry["geo_cv_pct"] = None
        summary[p] = entry
    return summary


def run_nca(
    profiles: list[SubjectProfile],
    blq_rule: str = "default",
    lloq: float | None = None,
    min_points: int = 3,
) -> dict[str, Any]:
    """Full NCA report: per-subject results, across-subject summary, methods text."""
    if min_points < 3:
        raise StatsInputError("min_points must be at least 3")
    if lloq is not None and lloq < 0:
        raise StatsInputError("lloq must be non-negative")
    results = [nca_subject(p, blq_rule, lloq, min_points) for p in profiles]
    return {
        "method": {
            "auc": "linear-up log-down trapezoidal",
            "lambda_z": (
                f"best adjusted R-squared over last n >= {min_points} post-Tmax points; "
                "Cmax point excluded; larger set preferred within 1e-4"
            ),
            "aucinf": "AUClast + Clast_observed / lambda_z",
            "blq_rule": blq_rule,
            "blq_rule_text": (
                "default: BLQ before first quantifiable = 0, BLQ after first quantifiable "
                "dropped; zero: all 0; drop: all dropped; half-lloq: LLOQ/2"
            ),
            "lloq": lloq,
        },
        "subjects": results,
        "summary": summarize(results),
    }


def results_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Flat rows for nca_results.csv."""
    rows: list[dict[str, Any]] = []
    for r in report["subjects"]:
        rows.append(
            {
                "subject": r["subject"],
                "route": r["route"],
                "dose": r["dose"],
                "cmax": r["cmax"],
                "tmax": r["tmax"],
                "tlast": r["tlast"],
                "clast": r["clast"],
                "auclast": r["auclast"],
                "aucinf": r["aucinf"],
                "auc_extrap_pct": r.get("auc_extrap_pct"),
                "lambda_z": r["lambda_z"],
                "t_half": r["t_half"],
                "lambda_z_n_points": r["lambda_z_n_points"],
                "lambda_z_r2_adj": r["lambda_z_r2_adj"],
                "lambda_z_times": " ".join(f"{t:g}" for t in r["lambda_z_times"]),
                "cl_label": r["cl_label"],
                "cl": r["cl"],
                "vz_label": r["vz_label"],
                "vz": r["vz"],
                "flags": "; ".join(r["flags"]),
            }
        )
    return rows
