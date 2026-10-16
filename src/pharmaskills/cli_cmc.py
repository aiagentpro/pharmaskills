# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills cmc``: impurity thresholds, residual solvents, elemental impurities, stability."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.cmc.elemental import ElementalError, elemental_limits
from pharmaskills.cmc.solvents import SolventError, solvent_limit
from pharmaskills.cmc.stability import StabilityError, stability_conditions
from pharmaskills.cmc.thresholds import ThresholdError, impurity_thresholds
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
DoseOpt = Annotated[float, typer.Option("--dose-g-per-day", help="Maximum daily dose in g/day.")]

app = typer.Typer(help="CMC reference calculations (ICH Q1A, Q3A-Q3D).", no_args_is_help=True)


def _out(path: Path | None, default: str) -> Path:
    return path if path is not None else Path("out") / default


def _invalid(msg: str, json_out: bool) -> None:
    emit(Result(ok=False, summary=f"error: {msg}", exit_code=Exit.VALIDATION), json_out)


def _done(summary: str, data: dict[str, object], out: Path, json_out: bool) -> None:
    try:
        path = write_json_report(out, data)
    except OSError as exc:
        emit(
            Result(ok=False, summary=f"cannot write report: {exc}", exit_code=Exit.ERROR), json_out
        )
        return
    emit(Result(ok=True, summary=summary, data=data, report_path=path), json_out)


@app.command("impurity-thresholds")
def impurity_thresholds_cmd(
    dose_g_per_day: DoseOpt,
    kind: Annotated[str, typer.Option("--kind", help="substance (Q3A) or product (Q3B).")] = (
        "substance"
    ),
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """ICH Q3A(R2)/Q3B(R2) reporting, identification and qualification thresholds."""
    try:
        res = impurity_thresholds(dose_g_per_day, kind)
    except ThresholdError as exc:
        _invalid(str(exc), json_out)
        return
    lines = [f"{res.guideline.split(' Attachment')[0]}: {kind}, {dose_g_per_day:g} g/day"]
    for t in (res.reporting, res.identification, res.qualification):
        tdi = f" (or {t.tdi_ug:g} ug TDI, whichever is lower)" if t.tdi_ug is not None else ""
        lines.append(
            f"{t.name}: {t.percent:g} %{tdi}; effective {t.effective_percent:.4g} % "
            f"= {t.effective_tdi_ug:.4g} ug/day [{t.applies}]"
        )
    _done("\n".join(lines), res.to_dict(), _out(out, "cmc_impurity_thresholds.json"), json_out)


@app.command("solvent-limits")
def solvent_limits_cmd(
    solvent: Annotated[str, typer.Option("--solvent", help="Solvent name, e.g. toluene.")],
    dose_g_per_day: Annotated[
        float | None, typer.Option("--dose-g-per-day", help="Daily dose for option 2.")
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """ICH Q3C(R8) residual solvent class, PDE and concentration limits."""
    try:
        res = solvent_limit(solvent, dose_g_per_day)
    except SolventError as exc:
        _invalid(str(exc), json_out)
        return
    lines = [f"{res.name}: class {res.solvent_class}{' (AVOID)' if res.avoid else ''}"]
    if res.pde_mg_per_day is not None:
        lines.append(f"PDE {res.pde_mg_per_day:g} mg/day")
    lines.append(f"option 1 (10 g/day): {res.option1_ppm:g} ppm")
    if res.option2_ppm is not None:
        lines.append(f"option 2 ({dose_g_per_day:g} g/day): {res.option2_ppm:.6g} ppm")
    lines.append(res.note)
    _done("\n".join(lines), res.to_dict(), _out(out, "cmc_solvent_limits.json"), json_out)


@app.command("elemental")
def elemental_cmd(
    dose_g_per_day: DoseOpt,
    route: Annotated[str, typer.Option("--route", help="oral, parenteral or inhalation.")] = "oral",
    elements: Annotated[
        list[str] | None, typer.Option("--elements", help="Element symbols (repeatable).")
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """ICH Q3D(R2) PDEs and concentration limits implied by the daily dose."""
    try:
        rows = elemental_limits(route, dose_g_per_day, elements)
    except ElementalError as exc:
        _invalid(str(exc), json_out)
        return
    lines = [f"ICH Q3D(R2) {route}, {dose_g_per_day:g} g/day (ug/day; ug/g)"]
    lines += [f"{r.symbol} (class {r.cls}): {r.pde_ug_per_day:g}; {r.concentration_ug_per_g:.4g}"
              for r in rows]  # fmt: skip
    lines.append(
        "Risk assessment: class 1 and 2A always; 2B if intentionally added; class 3 oral only "
        "if added, class 3 parenteral/inhalation always."
    )
    data: dict[str, object] = {
        "route": route,
        "dose_g_per_day": dose_g_per_day,
        "guideline": "ICH Q3D(R2) Table A.2.1",
        "elements": [r.to_dict() for r in rows],
    }
    _done("\n".join(lines), data, _out(out, "cmc_elemental.json"), json_out)


@app.command("stability-conditions")
def stability_cmd(
    zone: Annotated[str, typer.Option("--zone", help="I, II, III, IVa or IVb.")],
    pack: Annotated[
        str, typer.Option("--pack", help="permeable, impermeable, refrigerated or frozen.")
    ] = "impermeable",
    storage: Annotated[
        str, typer.Option("--storage", help="general, refrigerator or freezer.")
    ] = "general",
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """ICH Q1A(R2) storage conditions and minimum time points."""
    try:
        plan = stability_conditions(zone, pack, storage)
    except StabilityError as exc:
        _invalid(str(exc), json_out)
        return
    lines = [f"ICH Q1A(R2) zone {zone}, pack {pack}, storage {plan.storage}"]
    for c in (plan.long_term, plan.intermediate, plan.accelerated):
        if c is not None:
            pts = ", ".join(str(m) for m in c.time_points_months)
            extra = ", then annually" if c.label == "long-term" else ""
            lines.append(
                f"{c.label}: {c.text()}; min {c.minimum_months} months; "
                f"months {pts}{extra} [{c.required}]"
            )
    lines.append(plan.minimum_data_at_submission)
    lines.append(plan.photostability)
    lines += plan.notes
    _done("\n".join(lines), plan.to_dict(), _out(out, "cmc_stability.json"), json_out)
