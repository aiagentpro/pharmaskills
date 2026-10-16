# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills trials``: competitive landscape and feasibility from study records."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.banners import banner_text
from pharmaskills.trials.feasibility import (
    build_feasibility,
    load_themes,
    write_comparators_csv,
)
from pharmaskills.trials.landscape import MIN_TRIALS, build_landscape, write_programs_csv
from pharmaskills.trials.studies import StudyInputError, load_many, load_mechanism_map
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
InputOpt = Annotated[
    list[Path],
    typer.Option(
        "--input",
        help="Studies JSON (repeatable): connector output, {'studies': [...]} or raw API v2.",
    ),
]
app = typer.Typer(
    help="Trial landscape and feasibility from ClinicalTrials.gov records.", no_args_is_help=True
)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("landscape")
def landscape_cmd(
    input_json: InputOpt,
    mechanism_map: Annotated[
        Path | None,
        typer.Option("--mechanism-map", help="YAML: intervention keyword to mechanism label."),
    ] = None,
    as_of: Annotated[
        str | None, typer.Option("--as-of", help="Date for upcoming-readout flags, YYYY-MM-DD.")
    ] = None,
    min_trials: Annotated[int, typer.Option("--min-trials", help="Expected minimum.")] = MIN_TRIALS,
    csv_out: Annotated[
        Path | None, typer.Option("--csv", help="programs.csv path (default beside --out).")
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Group trials by sponsor, mechanism, phase and status; separate withdrawn trials."""
    try:
        studies = load_many(input_json)
        mapping = load_mechanism_map(mechanism_map) if mechanism_map else {}
        when = date.fromisoformat(as_of) if as_of else None
    except StudyInputError as exc:
        _fail(str(exc), json_out)
        return
    except ValueError as exc:
        _fail(f"invalid --as-of: {exc}", json_out)
        return
    report = build_landscape(studies, mapping, when, min_trials)
    report_path = out if out is not None else Path("out") / "landscape.json"
    csv_path = csv_out if csv_out is not None else report_path.parent / "programs.csv"
    write_programs_csv(report, csv_path)
    report["programs_csv"] = str(csv_path)
    report = {"tool": "trials landscape", "banner": banner_text(), **report}
    path = write_json_report(report_path, report)
    ok = bool(report["meets_minimum"]) and not report["invalid_nct_ids"]
    top_sp = ", ".join(f"{d['name']} ({d['trials']})" for d in report["by_sponsor"][:5])
    summary = (
        f"{report['total_studies']} trials: {report['active_studies']} active, "
        f"{report['withdrawn_studies']} withdrawn (separated)\n"
        f"phases: " + ", ".join(f"{d['name']} {d['trials']}" for d in report["by_phase"]) + "\n"
        f"top sponsors: {top_sp}\n"
        f"programs: {csv_path}"
    )
    for w in report["warnings"]:
        summary += f"\nwarning: {w}"
    emit(Result(ok, summary, report, path, Exit.OK if ok else Exit.VALIDATION), json_out)


@app.command("feasibility")
def feasibility_cmd(
    input_json: InputOpt,
    themes: Annotated[
        Path | None, typer.Option("--themes", help="YAML: exclusion theme to keyword list.")
    ] = None,
    any_status: Annotated[
        bool, typer.Option("--any-status", help="Do not require COMPLETED status.")
    ] = False,
    csv_out: Annotated[
        Path | None, typer.Option("--csv", help="comparators.csv path (default beside --out).")
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Enrolment per site-month where inputs exist, country footprint, common exclusions."""
    try:
        studies = load_many(input_json)
        theme_map = load_themes(themes)
    except (StudyInputError, OSError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    report = build_feasibility(studies, theme_map, completed_only=not any_status)
    report_path = out if out is not None else Path("out") / "feasibility.json"
    csv_path = csv_out if csv_out is not None else report_path.parent / "comparators.csv"
    write_comparators_csv(report, csv_path)
    report["comparators_csv"] = str(csv_path)
    report = {"tool": "trials feasibility", "banner": banner_text(), **report}
    path = write_json_report(report_path, report)
    rs = report["rate_summary"]
    if report["evaluable_studies"]:
        head = (
            f"enrolment per site-month: median {rs['median']} (IQR {rs['q1']} to {rs['q3']}) "
            f"over {report['evaluable_studies']} of {report['total_studies']} trials"
        )
    else:
        head = f"no trial had all inputs for an enrolment rate ({report['total_studies']} read)"
    summary = head + "\n" + "\n".join(f"note: {n}" for n in report["notes"])
    if report["countries"]:
        summary += "\ncountries: " + ", ".join(
            f"{c['country']} ({c['trials']})" for c in report["countries"][:8]
        )
    summary += f"\ncomparators: {csv_path}"
    ok = report["evaluable_studies"] > 0 and not report["invalid_nct_ids"]
    emit(Result(ok, summary, report, path, Exit.OK if ok else Exit.VALIDATION), json_out)
