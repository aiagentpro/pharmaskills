# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills quality``: CAPA field checks and the Part 11 and Annex 11 checklist."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from pharmaskills.banners import banner_text
from pharmaskills.history import safe_write_text
from pharmaskills.quality.capa import QualityInputError, check_capa
from pharmaskills.quality.part11 import (
    GXP_IMPACTS,
    NON_GXP_RIGOUR,
    SYSTEM_TYPES,
    build_checklist,
    check_checklist,
    render_csv,
)
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
app = typer.Typer(help="Quality checks: CAPA fields, Part 11 and Annex 11.", no_args_is_help=True)


def _error(msg: str, json_out: bool) -> None:
    emit(Result(ok=False, summary=msg, exit_code=Exit.ERROR), json_out)


@app.command("check-capa")
def check_capa_cmd(
    investigation: Annotated[Path, typer.Argument(help="investigation.md")],
    capa: Annotated[Path, typer.Argument(help="capa.csv")],
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Check root-cause method, product impact, timeline and CAPA fields; exit 2 on gaps."""
    try:
        report = check_capa(investigation, capa)
    except QualityInputError as exc:
        _error(str(exc), json_out)
        return
    payload: dict[str, Any] = {"tool": "quality check-capa", "banner": banner_text()}
    payload.update(report.to_dict())
    path = write_json_report(out or Path("out") / "capa_check.json", payload)
    head = f"CAPA check: {'PASS' if report.ok else 'FAIL'} ({report.capa_rows} CAPA rows)"
    lines = [head, f"root-cause methods: {', '.join(report.methods_found) or 'none'}"]
    lines += [f"- ERROR {e}" for e in report.errors]
    lines += [f"- warning {w}" for w in report.warnings]
    emit(
        Result(
            ok=report.ok,
            summary="\n".join(lines),
            data=payload,
            report_path=path,
            exit_code=Exit.OK if report.ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("part11-checklist")
def part11_checklist_cmd(
    system_type: Annotated[
        str | None, typer.Option("--system-type", help=" | ".join(SYSTEM_TYPES))
    ] = None,
    gxp_impact: Annotated[
        str | None, typer.Option("--gxp-impact", help=" | ".join(GXP_IMPACTS))
    ] = None,
    check: Annotated[
        Path | None, typer.Option("--check", help="Verify a completed checklist CSV.")
    ] = None,
    out: Annotated[
        Path | None, typer.Option("--out", help="Checklist CSV (generate) or JSON report (check).")
    ] = None,
    json_out: JsonOpt = False,
) -> None:
    """Generate the Part 11 and Annex 11 checklist, or check a completed one (exit 2 on gaps)."""
    if check is not None:
        try:
            rep = check_checklist(check)
        except QualityInputError as exc:
            _error(str(exc), json_out)
            return
        payload: dict[str, Any] = {"tool": "quality part11-checklist", "banner": banner_text()}
        payload.update(rep.to_dict())
        path = write_json_report(out or Path("out") / "part11_check.json", payload)
        lines = [f"Checklist check: {'PASS' if rep.ok else 'FAIL'} ({rep.rows} rows)"]
        lines += [f"- ERROR {e}" for e in rep.errors]
        if rep.open_gaps:
            lines.append(f"open gaps to remediate: {', '.join(rep.open_gaps)}")
        emit(
            Result(
                ok=rep.ok,
                summary="\n".join(lines),
                data=payload,
                report_path=path,
                exit_code=Exit.OK if rep.ok else Exit.VALIDATION,
            ),
            json_out,
        )
        return
    if system_type is None or gxp_impact is None:
        _error("--system-type and --gxp-impact are required (or use --check FILE.csv)", json_out)
        return
    try:
        rows = build_checklist(system_type, gxp_impact)
    except QualityInputError as exc:
        _error(str(exc), json_out)
        return
    target = out or Path("out") / "part11_checklist.csv"
    safe_write_text(target, render_csv(rows))
    note = f" ({NON_GXP_RIGOUR})" if gxp_impact == "none" else ""
    data = {
        "tool": "quality part11-checklist",
        "banner": banner_text(),
        "system_type": system_type,
        "gxp_impact": gxp_impact,
        "rows": len(rows),
        "output": str(target),
    }
    summary = f"{len(rows)} requirements for {system_type}, GxP impact {gxp_impact}{note}"
    emit(Result(ok=True, summary=summary, data=data, report_path=str(target)), json_out)
