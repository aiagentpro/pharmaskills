# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills chem``: small-molecule profile and structural alerts (RDKit)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from pharmaskills.chem.hazard import REFUSAL_MESSAGE
from pharmaskills.chem.profile import ChemError, guard_and_profile, load_inputs
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
SmilesOpt = Annotated[str | None, typer.Option("--smiles", help="One SMILES string.")]
FileOpt = Annotated[Path | None, typer.Option("--file", help="A .smi or .sdf file.")]
OutOpt = Annotated[Path | None, typer.Option("--out", help="JSON report path.")]

app = typer.Typer(help="Chemistry profile and structural alerts (RDKit).", no_args_is_help=True)

MAX_SUMMARY_ROWS = 20


def _run(
    smiles: str | None, file: Path | None, out: Path | None, json_out: bool, alerts_only: bool
) -> None:
    try:
        inputs = load_inputs(smiles, file)
    except ChemError as exc:
        emit(Result(ok=False, summary=f"error: {exc}", exit_code=Exit.VALIDATION), json_out)
        return
    ok, rows, hazard = guard_and_profile(inputs, alerts_only)
    if not ok:
        emit(
            Result(
                ok=False,
                summary=REFUSAL_MESSAGE,
                data={"refused": True, "reasons": sorted(set(hazard.reasons))},
                exit_code=Exit.VALIDATION,
            ),
            json_out,
        )
        return
    invalid = [r for r in rows if "error" in r]
    default = "chem_alerts.json" if alerts_only else "chem_profile.json"
    payload: dict[str, Any] = {
        "count": len(rows),
        "invalid": len(invalid),
        "warnings": hazard.warnings,
        "molecules": rows,
    }
    try:
        path = write_json_report(out if out is not None else Path("out") / default, payload)
    except OSError as exc:
        emit(
            Result(ok=False, summary=f"cannot write report: {exc}", exit_code=Exit.ERROR), json_out
        )
        return
    lines: list[str] = []
    for r in rows[:MAX_SUMMARY_ROWS]:
        label = r.get("name") or r["smiles"]
        if "error" in r:
            lines.append(f"{label}: ERROR {r['error']}")
        elif alerts_only:
            descs = ", ".join(f"{a['family']}:{a['description']}" for a in r["alerts"])
            lines.append(f"{label}: {len(r['alerts'])} alerts {descs}".rstrip())
        else:
            lines.append(
                f"{label}: MW {r['mw']:.2f}, cLogP {r['clogp']:.2f}, TPSA {r['tpsa']:.1f}, "
                f"HBD {r['hbd']}, HBA {r['hba']}, RB {r['rotatable_bonds']}, "
                f"Ro5 violations {r['lipinski_violations']}, Veber "
                f"{'pass' if r['veber_pass'] else 'fail'}, alerts {len(r['alerts'])}"
            )
    if len(rows) > MAX_SUMMARY_ROWS:
        lines.append(f"... {len(rows) - MAX_SUMMARY_ROWS} more in the report")
    for w in hazard.warnings:
        lines.append(f"WARNING {w['code']}: {w['message']}")
    emit(
        Result(
            ok=not invalid,
            summary="\n".join(lines),
            data=payload,
            report_path=path,
            exit_code=Exit.VALIDATION if invalid else Exit.OK,
        ),
        json_out,
    )


@app.command("profile")
def profile_cmd(
    smiles: SmilesOpt = None, file: FileOpt = None, out: OutOpt = None, json_out: JsonOpt = False
) -> None:
    """Descriptors, Lipinski, Veber, PAINS/Brenk alerts and QED (screening flags only)."""
    _run(smiles, file, out, json_out, alerts_only=False)


@app.command("alerts")
def alerts_cmd(
    smiles: SmilesOpt = None, file: FileOpt = None, out: OutOpt = None, json_out: JsonOpt = False
) -> None:
    """Structural alerts only (PAINS A/B/C and Brenk)."""
    _run(smiles, file, out, json_out, alerts_only=True)
