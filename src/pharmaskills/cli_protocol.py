# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills protocol``: estimand and schedule-of-activities checks."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.banners import banner_text
from pharmaskills.protocol.estimands import EstimandInputError, check_estimands
from pharmaskills.protocol.risk import RiskInputError, check_risk_register
from pharmaskills.protocol.soa import SoaInputError, check_soa
from pharmaskills.protocol.tlfshells import TlfInputError, check_tlf_shells
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
OutOpt = Annotated[Path | None, typer.Option("--out", help="JSON report path.")]
app = typer.Typer(
    help="Protocol checks: estimands, schedule, risk register, TLF shells.", no_args_is_help=True
)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("check-estimands")
def check_estimands_cmd(
    file: Annotated[Path, typer.Argument(help="Protocol as Markdown, DOCX or YAML.")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Every primary endpoint needs an estimand with the five ICH E9(R1) attributes."""
    try:
        report = check_estimands(file)
    except EstimandInputError as exc:
        _fail(str(exc), json_out)
        return
    report = {"tool": "protocol check-estimands", "banner": banner_text(), **report}
    path = write_json_report(out if out else Path("out") / "estimand_check.json", report)
    lines = [
        f"{report['complete']} of {report['primary_endpoints']} primary endpoints have a "
        "complete estimand"
    ]
    lines += [f"  {i}" for i in report["issues"][:20]]
    ok = bool(report["passed"])
    emit(Result(ok, "\n".join(lines), report, path, Exit.OK if ok else Exit.VALIDATION), json_out)


@app.command("check-soa")
def check_soa_cmd(
    file: Annotated[Path, typer.Argument(help="Schedule of activities CSV (wide layout).")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Visits, windows and procedure rows present; window format; unique visit ids."""
    try:
        report = check_soa(file)
    except SoaInputError as exc:
        _fail(str(exc), json_out)
        return
    report = {"tool": "protocol check-soa", "banner": banner_text(), **report}
    path = write_json_report(out if out else Path("out") / "soa_check.json", report)
    lines = [
        f"{report['visits']} visits, {report['procedures']} procedures: "
        f"{len(report['errors'])} errors, {len(report['warnings'])} warnings"
    ]
    lines += [f"  error: {e}" for e in report["errors"][:20]]
    lines += [f"  warning: {w}" for w in report["warnings"][:10]]
    ok = bool(report["passed"])
    emit(Result(ok, "\n".join(lines), report, path, Exit.OK if ok else Exit.VALIDATION), json_out)


@app.command("check-risk-register")
def check_risk_register_cmd(
    file: Annotated[Path, typer.Argument(help="Risk register CSV.")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Every risk has likelihood, impact, detectability, mitigation; QTLs for primary data."""
    try:
        report = check_risk_register(file)
    except RiskInputError as exc:
        _fail(str(exc), json_out)
        return
    report = {"tool": "protocol check-risk-register", "banner": banner_text(), **report}
    path = write_json_report(out if out else Path("out") / "risk_register_check.json", report)
    lines = [
        f"{report['risks']} risks, {report['with_qtl']} with a QTL: "
        f"{len(report['errors'])} errors, {len(report['warnings'])} warnings"
    ]
    lines += [f"  error: {e}" for e in report["errors"][:20]]
    lines += [f"  warning: {w}" for w in report["warnings"][:10]]
    ok = bool(report["passed"])
    emit(Result(ok, "\n".join(lines), report, path, Exit.OK if ok else Exit.VALIDATION), json_out)


@app.command("check-tlf-shells")
def check_tlf_shells_cmd(
    index: Annotated[Path, typer.Argument(help="TLF index CSV (table_id,title,...).")],
    sap: Annotated[Path, typer.Option("--sap", help="SAP as Markdown, DOCX or text.")],
    shells: Annotated[
        Path | None, typer.Option("--shells", help="Shell document to cross-check (optional).")
    ] = None,
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Numbering unique; every SAP analysis has a shell; AE shells carry SOC and PT."""
    try:
        report = check_tlf_shells(index, sap, shells)
    except TlfInputError as exc:
        _fail(str(exc), json_out)
        return
    report = {"tool": "protocol check-tlf-shells", "banner": banner_text(), **report}
    path = write_json_report(out if out else Path("out") / "tlf_shell_check.json", report)
    lines = [
        f"{report['shells']} shells, {report['sap_analyses']} SAP analyses: "
        f"{len(report['errors'])} errors, {len(report['warnings'])} warnings"
    ]
    lines += [f"  error: {e}" for e in report["errors"][:20]]
    lines += [f"  warning: {w}" for w in report["warnings"][:10]]
    ok = bool(report["passed"])
    emit(Result(ok, "\n".join(lines), report, path, Exit.OK if ok else Exit.VALIDATION), json_out)
