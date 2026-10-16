# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills adam``: build ADSL and ADAE from SDTM and test the derivations (v1 scope)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.adam.build import (
    AdamInputError,
    derive_all,
    load_sdtm,
    write_outputs,
)
from pharmaskills.adam.spec import SpecError, load_spec
from pharmaskills.adam.testing import load_expected, run_checks
from pharmaskills.banners import banner_text
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
SpecOpt = Annotated[Path, typer.Option("--spec", help="ADaM spec YAML (adam_spec.yaml).")]

app = typer.Typer(
    help="ADaM v1: derive ADSL and ADAE from SDTM and unit-test the derivations. "
    "Other ADaM datasets are out of scope.",
    no_args_is_help=True,
)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("build")
def build(
    study: Annotated[Path, typer.Argument(help="Study folder or folder of SDTM XPT files.")],
    spec: SpecOpt,
    out: Annotated[Path, typer.Option("--out", help="Output directory.")] = Path("out/adam"),
    no_code: Annotated[bool, typer.Option("--no-code", help="Skip adsl.py and adae.py.")] = False,
    json_out: JsonOpt = False,
) -> None:
    """Derive ADSL and ADAE (XPT, Dataset-JSON), the spec workbook and derivation programs."""
    try:
        sp = load_spec(spec)
        frames = load_sdtm(study)
        report = write_outputs(derive_all(frames, sp), out, sp, frames, emit_code=not no_code)
    except (SpecError, AdamInputError, OSError) as exc:
        _fail(str(exc), json_out)
        return
    report["banner"] = banner_text()
    path = str(out / "adam_build_report.json")
    summary = (
        f"ADSL {report['records']['ADSL']} subjects (SAFFL=Y {report['saffl_y']}), "
        f"ADAE {report['records']['ADAE']} records (TRTEMFL=Y {report['trtemfl_y']}); "
        f"wrote {out}"
    )
    emit(Result(True, summary, report, path), json_out)


@app.command("test")
def test_cmd(
    study: Annotated[Path, typer.Argument(help="Study folder or folder of SDTM XPT files.")],
    spec: SpecOpt,
    expected: Annotated[
        Path | None, typer.Option("--expected", help="Expected-values YAML.")
    ] = None,
    out: Annotated[Path, typer.Option("--out", help="Test report JSON.")] = Path(
        "out/adam/adam_test_report.json"
    ),
    json_out: JsonOpt = False,
) -> None:
    """Run derivation unit checks; exit 2 when any check fails."""
    try:
        sp = load_spec(spec)
        frames = load_sdtm(study)
        exp = load_expected(expected) if expected else None
        results = run_checks(derive_all(frames, sp), frames.dm, frames.ex, frames.ae, sp, exp)
    except (SpecError, AdamInputError, OSError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    failed = [r for r in results if not r.passed]
    data = {
        "tool": "adam test",
        "passed": not failed,
        "checks": [r.to_dict() for r in results],
        "banner": banner_text(),
    }
    path = write_json_report(out, data)
    lines = [f"{len(results) - len(failed)}/{len(results)} derivation checks passed"]
    lines += [f"  FAIL {r.name}: {r.detail}" for r in failed[:15]]
    emit(
        Result(
            not failed, "\n".join(lines), data, path, Exit.OK if not failed else Exit.VALIDATION
        ),
        json_out,
    )
