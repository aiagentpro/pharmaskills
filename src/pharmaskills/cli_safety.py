# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills safety``: minimum criteria, seriousness, expectedness, E2B(R3) build/validate.

Summaries on stdout never include case content values (verbatim terms, narrative); the full
report goes to the ``--out`` file.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic import ValidationError

from pharmaskills.config import load_settings
from pharmaskills.safety import SAFETY_NOTE
from pharmaskills.safety.case import Case
from pharmaskills.safety.criteria import check_minimum_criteria
from pharmaskills.safety.e2b import build_icsr
from pharmaskills.safety.expectedness import assess_expectedness
from pharmaskills.safety.meddra import MeddraError, load_configured
from pharmaskills.safety.schema import validate_e2b
from pharmaskills.safety.seriousness import assess_seriousness
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
CaseArg = Annotated[Path, typer.Argument(help="Path to case.json.")]
OutOpt = Annotated[Path | None, typer.Option("--out", help="Where to write the full report.")]

app = typer.Typer(
    help="Pharmacovigilance: case criteria, seriousness, E2B(R3).", no_args_is_help=True
)


class _CliError(Exception):
    pass


def _load_case(path: Path) -> Case:
    try:
        return Case.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except OSError as exc:
        raise _CliError(f"cannot read case file: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise _CliError(f"case file is not valid JSON: {exc.msg}") from exc
    except ValidationError as exc:
        locs = ", ".join(".".join(str(p) for p in e["loc"]) for e in exc.errors())
        raise _CliError(f"case file does not match the case model (fields: {locs})") from exc


def _fail(msg: str, json_out: bool) -> None:
    emit(Result(ok=False, summary=msg, exit_code=Exit.ERROR), json_out)


def _default_out(case_path: Path, name: str) -> Path:
    return case_path.with_suffix(f".{name}.json")


@app.command("minimum-criteria")
def minimum_criteria(case_file: CaseArg, out: OutOpt = None, json_out: JsonOpt = False) -> None:
    """Check the four ICH E2D minimum criteria; exit 2 when the case is not valid."""
    try:
        case = _load_case(case_file)
    except _CliError as exc:
        _fail(str(exc), json_out)
        return
    res = check_minimum_criteria(case)
    payload = {**res.to_dict(), "safety_note": SAFETY_NOTE}
    path = write_json_report(out or _default_out(case_file, "minimum-criteria"), payload)
    lines = [res.message] + [f"  [{'x' if c.met else ' '}] {c.name}" for c in res.criteria]
    emit(
        Result(
            ok=res.valid,
            summary="\n".join(lines) + f"\n{SAFETY_NOTE}",
            data=payload,
            report_path=path,
            exit_code=Exit.OK if res.valid else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("seriousness")
def seriousness(case_file: CaseArg, out: OutOpt = None, json_out: JsonOpt = False) -> None:
    """Assess ICH E2A seriousness criteria per event and for the case."""
    try:
        case = _load_case(case_file)
    except _CliError as exc:
        _fail(str(exc), json_out)
        return
    res = assess_seriousness(case)
    payload = {**res.to_dict(), "safety_note": SAFETY_NOTE}
    path = write_json_report(out or _default_out(case_file, "seriousness"), payload)
    n_serious = sum(1 for e in res.events if e.serious)
    summary = (
        f"case serious: {res.serious}; criteria: {', '.join(res.case_criteria) or 'none'}\n"
        f"events assessed: {len(res.events)}, serious events: {n_serious}\n"
        f"clock (hint only): {res.regulatory_clock_hint['timeline']}\n{SAFETY_NOTE}"
    )
    emit(Result(ok=True, summary=summary, data=payload, report_path=path), json_out)


@app.command("expectedness")
def expectedness(
    case_file: CaseArg,
    label: Annotated[
        Path | None, typer.Option("--label", help="Label text file or JSON list of reactions.")
    ] = None,
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Classify events as listed, not listed or cannot determine against a label."""
    try:
        case = _load_case(case_file)
        text: str | None = None
        listed: list[str] | None = None
        if label is not None:
            try:
                raw = label.read_text(encoding="utf-8")
            except OSError as exc:
                raise _CliError(f"cannot read label file: {exc}") from exc
            if label.suffix.lower() == ".json":
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise _CliError("label file is not valid JSON") from exc
                if not isinstance(parsed, list) or not all(isinstance(x, str) for x in parsed):
                    raise _CliError("label JSON must be a list of strings")
                listed = parsed
            else:
                text = raw
    except _CliError as exc:
        _fail(str(exc), json_out)
        return
    res = assess_expectedness(case, text, listed)
    payload: dict[str, Any] = {**res.to_dict(), "safety_note": SAFETY_NOTE}
    path = write_json_report(out or _default_out(case_file, "expectedness"), payload)
    counts: dict[str, int] = {}
    for e in res.events:
        counts[e.status] = counts.get(e.status, 0) + 1
    summary = (
        "label supplied: "
        + str(res.label_supplied)
        + "\n"
        + "\n".join(f"  {k}: {v}" for k, v in sorted(counts.items()))
        + f"\n{SAFETY_NOTE}"
    )
    emit(Result(ok=True, summary=summary, data=payload, report_path=path), json_out)


@app.command("build-e2b")
def build_e2b(
    case_file: CaseArg,
    out: Annotated[Path, typer.Option("--out", help="Output ICSR XML path.")],
    message_date: Annotated[
        str | None,
        typer.Option("--message-date", help="ISO datetime for creationTime (default: now, UTC)."),
    ] = None,
    sender_id: Annotated[str, typer.Option("--sender-id")] = "SENDER-UNSPECIFIED",
    receiver_id: Annotated[str, typer.Option("--receiver-id")] = "RECEIVER-UNSPECIFIED",
    json_out: JsonOpt = False,
) -> None:
    """Build an ICH E2B(R3) ICSR; exit 2 if the case or the built file fails validation."""
    try:
        case = _load_case(case_file)
        stamp = message_date or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
        dictionary = load_configured(load_settings())
        xml = build_icsr(
            case, stamp, sender_id=sender_id, receiver_id=receiver_id, dictionary=dictionary
        )
    except (_CliError, MeddraError, ValueError, OSError) as exc:
        _fail(str(exc), json_out)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(xml)
    criteria = check_minimum_criteria(case)
    report = validate_e2b(xml)
    payload = {
        "output": str(out),
        "minimum_criteria": criteria.to_dict(),
        "validation": report.to_dict(),
        "meddra_configured": dictionary is not None,
        "safety_note": SAFETY_NOTE,
    }
    rpath = write_json_report(out.with_suffix(out.suffix + ".report.json"), payload)
    ok = criteria.valid and report.passed
    summary = (
        f"wrote {out}\nminimum criteria: {criteria.message}\n"
        f"structural validation: {'passed' if report.passed else 'FAILED'} "
        f"({report.errors} errors, {report.warnings} warnings)\n"
        "Verify against the ICH E2B(R3) Implementation Guide before any submission.\n"
        f"{SAFETY_NOTE}"
    )
    emit(
        Result(
            ok=ok,
            summary=summary,
            data=payload,
            report_path=rpath,
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("validate-e2b")
def validate_e2b_cmd(
    icsr: Annotated[Path, typer.Argument(help="ICSR XML file.")],
    xsd: Annotated[Path | None, typer.Option("--xsd", help="User-supplied ICH XSD.")] = None,
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Validate an ICSR; exit 2 on any error (report written)."""
    if not icsr.is_file():
        _fail(f"file not found: {icsr}", json_out)
        return
    report = validate_e2b(icsr, xsd)
    payload = {**report.to_dict(), "safety_note": SAFETY_NOTE}
    path = write_json_report(out or icsr.with_suffix(".validation.json"), payload)
    ran = [i.rule for i in report.issues if i.severity == "info"]
    summary = (
        f"{'passed' if report.passed else 'FAILED'}: {report.errors} errors, "
        f"{report.warnings} warnings; ran: {', '.join(ran)}\n"
        + "\n".join(f"  {i.rule}: {i.message}" for i in report.issues if i.severity != "info")[
            :3000
        ]
    )
    emit(
        Result(
            ok=report.passed,
            summary=summary,
            data=payload,
            report_path=path,
            exit_code=Exit.OK if report.passed else Exit.VALIDATION,
        ),
        json_out,
    )
