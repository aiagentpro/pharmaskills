# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills send validate DIR``: SEND conformance via CDISC CORE or native checks."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.config import load_settings
from pharmaskills.sdtm.core import CoreUnavailable
from pharmaskills.sdtm.validate import summarise, write_validation_report
from pharmaskills.send.validate import validate_send_dir
from pharmaskills.util.output import Exit, Result, emit

app = typer.Typer(help="SEND dataset validation.", no_args_is_help=True)


@app.callback()
def _main() -> None:
    """SEND dataset validation."""


@app.command("validate")
def validate(
    folder: Annotated[Path, typer.Argument(help="Folder of SEND XPT v5 datasets.")],
    report: Annotated[Path, typer.Option("--report", help="Full JSON report path.")] = Path(
        "send-validation.json"
    ),
    json_out: Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")] = False,
) -> None:
    """Validate SEND datasets; exit 2 when errors are found (report written)."""
    try:
        result = validate_send_dir(folder, load_settings())
    except (FileNotFoundError, CoreUnavailable, OSError) as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    path = write_validation_report(result, report)
    emit(
        Result(
            ok=result.passed,
            summary=summarise(result),
            data=result.to_dict(),
            report_path=str(path),
            exit_code=Exit.OK if result.passed else Exit.VALIDATION,
        ),
        json_out,
    )
