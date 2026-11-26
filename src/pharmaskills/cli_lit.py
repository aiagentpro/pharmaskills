# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills lit``: PRISMA count reconciliation and screening log checks."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from pharmaskills.banners import banner_text
from pharmaskills.lit.prisma import LitInputError, check_prisma, load_prisma
from pharmaskills.lit.screening import check_screening_log
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
OutOpt = Annotated[Path | None, typer.Option("--out", help="JSON report path.")]
app = typer.Typer(help="Literature review checks.", no_args_is_help=True)


def _finish(tool: str, payload: dict[str, Any], summary: str, out: Path, json_out: bool) -> None:
    ok = bool(payload["ok"])
    full = {"tool": tool, "banner": banner_text(), **payload}
    path = write_json_report(out, full)
    emit(
        Result(
            ok=ok,
            summary=summary,
            data=full,
            report_path=path,
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("check-prisma")
def check_prisma_cmd(
    prisma: Annotated[Path, typer.Argument(help="prisma.json with PRISMA 2020 flow counts.")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Verify PRISMA flow counts reconcile; exit 2 with a report when they do not."""
    try:
        report = check_prisma(load_prisma(prisma))
    except LitInputError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    lines = [f"PRISMA check: {'PASS' if report.ok else 'FAIL'} - {report.message}"]
    lines += [f"- {e}" for e in report.errors]
    _finish(
        "lit check-prisma",
        report.to_dict(),
        "\n".join(lines),
        out if out is not None else Path("out") / "prisma_check.json",
        json_out,
    )


@app.command("check-screening-log")
def check_screening_log_cmd(
    log: Annotated[Path, typer.Argument(help="screening_log.csv (pmid, decision, reason).")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Every record needs a PMID, a decision (include or exclude) and a reason."""
    try:
        report = check_screening_log(log)
    except LitInputError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    lines = [
        f"Screening log: {'PASS' if report.ok else 'FAIL'} - {report.message} "
        f"({report.included} included, {report.excluded} excluded)"
    ]
    lines += [f"- {e}" for e in report.errors[:30]]
    _finish(
        "lit check-screening-log",
        report.to_dict(),
        "\n".join(lines),
        out if out is not None else Path("out") / "screening_check.json",
        json_out,
    )
