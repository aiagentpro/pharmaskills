# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills stats``: sample size, NCA, HED, disproportionality, shelf life, HEOR."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Annotated, Any

import typer

from pharmaskills.banners import banner_text
from pharmaskills.stats import accuracy, disproportionality, hed, heor, nca, samplesize, shelflife
from pharmaskills.stats.samplesize import StatsInputError
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
app = typer.Typer(help="Deterministic statistics calculators.", no_args_is_help=True)


def _out(path: Path | None, default: str) -> Path:
    return path if path is not None else Path("out") / default


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


def _done(tool: str, payload: dict[str, Any], summary: str, out: Path, json_out: bool) -> None:
    payload = {"tool": tool, "banner": banner_text(), **payload}
    path = write_json_report(out, payload)
    emit(Result(ok=True, summary=summary, data=payload, report_path=path), json_out)


def _fmt(v: Any, nd: int = 3) -> str:
    return "n/a" if v is None else f"{v:.{nd}g}" if isinstance(v, float) else str(v)


def _pairs(items: list[str] | None, what: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for it in items or []:
        if "=" not in it:
            raise StatsInputError(f"{what} must look like species=value, got {it!r}")
        k, v = it.split("=", 1)
        try:
            out[k.strip()] = float(v)
        except ValueError as exc:
            raise StatsInputError(f"{what}: non-numeric value in {it!r}") from exc
    return out


def _floats(text: str, what: str) -> list[float]:
    try:
        return [float(x) for x in text.split(",") if x.strip() != ""]
    except ValueError as exc:
        raise StatsInputError(f"{what} must be a comma-separated list of numbers") from exc


@app.command("sample-size")
def sample_size(
    design: Annotated[str, typer.Option("--design", help=" | ".join(samplesize.DESIGNS))],
    delta: Annotated[float | None, typer.Option(help="Mean difference (means designs).")] = None,
    sd: Annotated[float | None, typer.Option(help="Common standard deviation.")] = None,
    p1: Annotated[float | None, typer.Option(help="Proportion, group 1 (new).")] = None,
    p2: Annotated[float | None, typer.Option(help="Proportion, group 2 (control).")] = None,
    hr: Annotated[float | None, typer.Option(help="Hazard ratio (logrank).")] = None,
    event_prob: Annotated[
        float | None, typer.Option("--event-prob", help="Overall event probability (logrank).")
    ] = None,
    margin: Annotated[
        float | None, typer.Option(help="Non-inferiority/equivalence margin.")
    ] = None,
    power: Annotated[float, typer.Option(help="Power, in (0, 1).")] = 0.8,
    alpha: Annotated[float, typer.Option(help="Significance level, in (0, 1).")] = 0.05,
    sides: Annotated[int, typer.Option(help="1 or 2 (superiority designs).")] = 2,
    ratio: Annotated[float, typer.Option(help="Allocation ratio n2/n1.")] = 1.0,
    dropout: Annotated[float, typer.Option(help="Dropout fraction, in [0, 1).")] = 0.0,
    sensitivity: Annotated[bool, typer.Option(help="Include sensitivity table.")] = True,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Sample size with formula, inputs, result and assumptions."""
    cand: dict[str, dict[str, Any]] = {
        "two-means": {"delta": delta, "sd": sd},
        "two-proportions": {"p1": p1, "p2": p2},
        "logrank": {"hazard_ratio": hr, "event_prob": event_prob},
        "noninf-means": {"margin": margin, "sd": sd, "delta": delta},
        "noninf-proportions": {"p1": p1, "p2": p2, "margin": margin},
        "equiv-means": {"margin": margin, "sd": sd, "delta": delta},
        "equiv-proportions": {"p1": p1, "p2": p2, "margin": margin},
    }
    try:
        if design not in cand:
            raise StatsInputError(f"unknown design {design!r}; choose {samplesize.DESIGNS}")
        params = {k: v for k, v in cand[design].items() if v is not None}
        params.update(power=power, alpha=alpha, ratio=ratio, dropout=dropout)
        if design in ("two-means", "two-proportions", "logrank"):
            params["sides"] = sides
        res = samplesize.compute(design, **params)
        table = samplesize.sensitivity_table(design, params) if sensitivity else []
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    payload = {"result": res.to_dict(), "sensitivity": table}
    if res.events is not None and res.n_total == 0:
        head = f"{design}: {res.events} events required"
    else:
        head = (
            f"{design}: n per group {res.n1} / {res.n2} (total {res.n_total}); "
            f"enrolled {res.n_total_enrolled} after dropout"
        )
        if res.events is not None:
            head += f"; events {res.events}"
    summary = f"{head}\nformula: {res.formula}\nassumptions:\n" + "\n".join(
        f"- {a}" for a in res.assumptions
    )
    _done("stats sample-size", payload, summary, _out(out, "sample_size.json"), json_out)


@app.command("nca")
def nca_cmd(
    input_csv: Annotated[Path, typer.Argument(help="CSV: subject,time,conc,dose,route.")],
    blq_rule: Annotated[
        str, typer.Option("--blq-rule", help="default | zero | drop | half-lloq")
    ] = "default",
    lloq: Annotated[
        float | None, typer.Option("--lloq", help="Lower limit of quantification.")
    ] = None,
    min_points: Annotated[int, typer.Option("--min-points", help="Min terminal points.")] = 3,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Non-compartmental analysis; writes nca_results.csv next to the JSON report."""
    try:
        profiles = nca.read_profiles(input_csv, lloq)
        report = nca.run_nca(profiles, blq_rule, lloq, min_points)
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    except OSError as exc:
        _fail(f"cannot read {input_csv}: {exc}", json_out)
        return
    path = _out(out, "nca_report.json")
    csv_path = path.parent / "nca_results.csv"
    rows = nca.results_rows(report)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    report["results_csv"] = str(csv_path)
    n_bad = sum(1 for r in report["subjects"] if r["lambda_z"] is None)
    s = report["summary"]
    lines = [
        f"NCA: {len(rows)} subject(s), BLQ rule {blq_rule}, lambda_z not estimable in {n_bad}",
        f"results csv: {csv_path}",
    ]
    for p in ("cmax", "auclast", "aucinf", "t_half", "cl"):
        e = s[p]
        lines.append(
            f"{p}: n={e['n']} geo-mean={_fmt(e.get('geo_mean'))} "
            f"geo-CV%={_fmt(e.get('geo_cv_pct'))} mean={_fmt(e.get('mean'))} "
            f"SD={_fmt(e.get('sd'))} median={_fmt(e.get('median'))}"
        )
    _done("stats nca", report, "\n".join(lines), path, json_out)


@app.command("hed")
def hed_cmd(
    noael: Annotated[list[str], typer.Option("--noael", help="species=NOAEL mg/kg, repeatable.")],
    weight: Annotated[
        list[str] | None, typer.Option("--weight", help="species=body weight kg, repeatable.")
    ] = None,
    relevant: Annotated[
        list[str] | None, typer.Option("--relevant", help="Relevant species, repeatable.")
    ] = None,
    safety_factor: Annotated[float, typer.Option("--safety-factor")] = 10.0,
    human_weight: Annotated[float, typer.Option("--human-weight", help="kg.")] = 60.0,
    mechanism: Annotated[
        str, typer.Option(help="standard | agonist | immune-activating | novel")
    ] = "standard",
    mabel_dose: Annotated[
        float | None, typer.Option("--mabel-dose", help="MABEL-derived total dose, mg.")
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """HED, most sensitive species and MRSD (FDA 2005); MABEL for high-risk biologics."""
    try:
        res = hed.mrsd(
            _pairs(noael, "--noael"),
            _pairs(weight, "--weight"),
            safety_factor,
            human_weight,
            relevant,
            mechanism,
            mabel_dose,
        )
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    lines = [
        f"Most sensitive species: {res['most_sensitive_species']}, "
        f"HED {res['hed_mg_per_kg']:.3g} mg/kg",
        f"MRSD (SF {res['safety_factor']:g}): {res['mrsd_mg_per_kg']:.3g} mg/kg = "
        f"{res['mrsd_mg']:.3g} mg for {res['human_weight_kg']:g} kg",
        f"Recommended: {res['recommended_starting_dose_mg']:.3g} mg ({res['recommended_basis']})",
        f"Approach: {res['recommendation']['approach']} - {res['recommendation']['reason']}",
    ]
    _done("stats hed", res, "\n".join(lines), _out(out, "hed.json"), json_out)


@app.command("disproportionality")
def disproportionality_cmd(
    a: Annotated[int, typer.Option(help="Event with drug.")],
    b: Annotated[int, typer.Option(help="No event with drug.")],
    c: Annotated[int, typer.Option(help="Event without drug.")],
    d: Annotated[int, typer.Option(help="No event without drug.")],
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """PRR, ROR and IC (BCPNN) from a 2x2 table; statistical flags only, never causality."""
    try:
        res = disproportionality.disproportionality(a, b, c, d)
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    f = res["flags"]
    lines = [
        f"PRR {res['prr']:.3f} (95% CI {res['prr_ci95'][0]:.3f}-{res['prr_ci95'][1]:.3f}), "
        f"chi2 {res['chi2']:.3f}, Yates {res['chi2_yates']:.3f}",
        f"ROR {res['ror']:.3f} (95% CI {res['ror_ci95'][0]:.3f}-{res['ror_ci95'][1]:.3f})",
        f"IC {res['ic']:.3f} (IC025 {res['ic025']:.3f}, IC975 {res['ic975']:.3f})",
        f"Evans criteria met: {f['evans_criteria_met']}; IC025 > 0: {f['ic025_gt_0']}",
        res["continuity_correction_note"],
        res["interpretation"],
        "Limitations: " + " ".join(res["limitations"]),
    ]
    _done(
        "stats disproportionality",
        res,
        "\n".join(lines),
        _out(out, "disproportionality.json"),
        json_out,
    )


@app.command("shelf-life")
def shelf_life_cmd(
    input_csv: Annotated[Path, typer.Argument(help="CSV: batch,time,value.")],
    criterion: Annotated[float, typer.Option(help="Acceptance criterion.")],
    direction: Annotated[str, typer.Option(help="decreasing | increasing")] = "decreasing",
    confidence: Annotated[float, typer.Option(help="One-sided confidence.")] = 0.95,
    pool_alpha: Annotated[float, typer.Option("--pool-alpha", help="Poolability level.")] = 0.25,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """ICH Q1E shelf-life estimate with poolability and extrapolation limits."""
    try:
        data = shelflife.read_stability_csv(input_csv)
        res = shelflife.evaluate(data, criterion, direction, confidence, pool_alpha)
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    except OSError as exc:
        _fail(f"cannot read {input_csv}: {exc}", json_out)
        return
    rec = res["recommended"]
    lines = [
        f"Data period {res['data_period_months']:g} months; {len(res['per_batch'])} batch(es); "
        f"recommended scenario: {rec['scenario']}",
    ]
    for s in res["scenarios"]:
        lines.append(
            f"- {s['scenario']}: crossing {_fmt(s['crossing_months'], 4)} months, "
            f"proposed {_fmt(s['proposed_shelf_life_months'])}"
        )
    if rec.get("flag"):
        lines.append("FLAG: " + rec["flag"])
    _done("stats shelf-life", res, "\n".join(lines), _out(out, "shelf_life.json"), json_out)


@app.command("icer")
def icer_cmd(
    strategy: Annotated[
        list[str], typer.Option("--strategy", help="NAME:COST:EFFECT, repeat; comparator first.")
    ],
    wtp: Annotated[float | None, typer.Option(help="Willingness-to-pay threshold.")] = None,
    vary_pct: Annotated[float, typer.Option("--vary-pct", help="Sensitivity +/- percent.")] = 20.0,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """ICER with dominance logic and a one-way sensitivity (tornado) table."""
    try:
        strategies: list[heor.Strategy] = []
        for s in strategy:
            parts = s.split(":")
            if len(parts) != 3:
                raise StatsInputError(f"--strategy must be NAME:COST:EFFECT, got {s!r}")
            try:
                strategies.append((parts[0], float(parts[1]), float(parts[2])))
            except ValueError as exc:
                raise StatsInputError(f"non-numeric cost or effect in {s!r}") from exc
        res = heor.icer_analysis(strategies, wtp)
        first, last = strategies[0], strategies[-1]
        sens = heor.icer_sensitivity(first[1], first[2], last[1], last[2], vary_pct)
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    res["sensitivity"] = sens
    res["sensitivity_note"] = f"{last[0]} versus {first[0]}, each input varied +/- {vary_pct:g}%"
    if res["n_strategies"] == 2:
        lines = [
            f"{res['intervention']} vs {res['comparator']}: dCost {res['incremental_cost']:.6g}, "
            f"dEffect {res['incremental_effect']:.6g}, {res['classification']}, "
            f"ICER {_fmt(res['icer'], 6)}",
            res["icer_note"],
        ]
        if "cost_effective_at_wtp" in res:
            lines.append(f"cost-effective at WTP {wtp:g}: {res['cost_effective_at_wtp']}")
    else:
        lines = [
            f"{r['strategy']}: cost {r['cost']:g} effect {r['effect']:g} {r['status']} "
            f"ICER {_fmt(r['icer_vs_previous'], 6)}"
            for r in res["table"]
        ]
    lines.append(
        "Tornado (ICER swing): "
        + ", ".join(f"{r['parameter']}={_fmt(r['swing'], 4)}" for r in sens)
    )
    _done("stats icer", res, "\n".join(lines), _out(out, "icer.json"), json_out)


@app.command("budget-impact")
def budget_impact_cmd(
    population: Annotated[str, typer.Option(help="Eligible population per year, comma list.")],
    uptake: Annotated[str, typer.Option(help="Uptake fraction per year, comma list.")],
    cost_intervention: Annotated[float, typer.Option("--cost-intervention")],
    cost_comparator: Annotated[float, typer.Option("--cost-comparator")],
    vary_pct: Annotated[float, typer.Option("--vary-pct", help="Sensitivity +/- percent.")] = 20.0,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Budget impact by year and cumulative, with a tornado-style sensitivity table."""
    try:
        pop = _floats(population, "--population")
        up = _floats(uptake, "--uptake")
        if len(pop) == 1 and len(up) > 1:
            pop = pop * len(up)
        res = heor.budget_impact(pop, up, cost_intervention, cost_comparator, vary_pct)
    except StatsInputError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    lines = [
        f"year {r['year']}: net {r['net_budget_impact']:.6g}, "
        f"cumulative {r['cumulative_net_budget_impact']:.6g}"
        for r in res["years"]
    ]
    lines.append(
        "Tornado (cumulative swing): "
        + ", ".join(f"{r['parameter']}={r['swing']:.6g}" for r in res["sensitivity"])
    )
    _done("stats budget-impact", res, "\n".join(lines), _out(out, "budget_impact.json"), json_out)


@app.command("accuracy")
def accuracy_cmd(
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Recompute the reference suite and report the tool accuracy percentage."""
    cases = accuracy.reference_suite()
    pct = accuracy.accuracy_pct(cases)
    ok = all(c["matched"] for c in cases)
    payload = {"accuracy_pct": pct, "cases": cases}
    path = write_json_report(_out(out, "stats_accuracy.json"), payload)
    summary = f"stats tool accuracy {pct:.1f}% ({sum(c['matched'] for c in cases)}/{len(cases)})"
    emit(
        Result(
            ok=ok,
            summary=summary,
            data=payload,
            report_path=path,
            exit_code=Exit.OK if ok else Exit.ERROR,
        ),
        json_out,
    )
