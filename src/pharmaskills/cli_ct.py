# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills ct``: sync, lookup, codelist, validate-values."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.config import load_settings
from pharmaskills.ct import CTError, list_cached_versions, load_cached, sync
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
VersionOpt = Annotated[str | None, typer.Option("--version", help="CT release date YYYY-MM-DD.")]

app = typer.Typer(help="CDISC controlled terminology.", no_args_is_help=True)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("sync")
def ct_sync(version: VersionOpt = None, json_out: JsonOpt = False) -> None:
    """Download a CT package from NCI EVS into the local cache."""
    settings = load_settings()
    try:
        dest = sync(settings, version)
    except CTError as exc:
        _fail(str(exc), json_out)
        return
    emit(
        Result(
            ok=True,
            summary=f"CT cached at {dest}",
            data={
                "path": str(dest),
                "version": dest.name,
                "cached": list_cached_versions(settings),
            },
        ),
        json_out,
    )


@app.command("lookup")
def ct_lookup(
    term: Annotated[str, typer.Argument(help="Value or synonym to resolve.")],
    codelist: Annotated[str | None, typer.Option("--codelist", help="C-code or name.")] = None,
    version: VersionOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Resolve a term to its CDISC submission value and codelist."""
    try:
        pkg = load_cached(load_settings(), version)
    except CTError as exc:
        _fail(str(exc), json_out)
        return
    hits = pkg.lookup(term, codelist)
    data = {"version": pkg.version, "hits": [h.__dict__ for h in hits]}
    summary = (
        "\n".join(
            f"{h.submission_value}  ({h.codelist_submission} {h.codelist_code}, {h.match})"
            for h in hits[:20]
        )
        or f"no match for {term!r}"
    )
    emit(
        Result(
            ok=bool(hits),
            summary=summary,
            data=data,
            exit_code=Exit.OK if hits else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("codelist")
def ct_codelist(
    codelist: Annotated[str, typer.Argument(help="C-code or submission name, e.g. C66769.")],
    version: VersionOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Show a codelist and its terms."""
    try:
        pkg = load_cached(load_settings(), version)
    except CTError as exc:
        _fail(str(exc), json_out)
        return
    cl = pkg.codelist(codelist)
    if cl is None:
        _fail(f"codelist {codelist!r} not found in CT {pkg.version}", json_out, Exit.VALIDATION)
        return
    emit(
        Result(
            ok=True,
            summary=f"{cl.code} {cl.name} (extensible={cl.extensible}), {len(cl.terms)} terms:\n"
            + ", ".join(cl.values()[:40]),
            data={
                "code": cl.code,
                "name": cl.name,
                "submission_value": cl.submission_value,
                "extensible": cl.extensible,
                "terms": [
                    {"code": t.code, "value": t.submission_value, "synonyms": list(t.synonyms)}
                    for t in cl.terms.values()
                ],
                "version": pkg.version,
            },
        ),
        json_out,
    )


@app.command("validate-values")
def ct_validate_values(
    codelist: Annotated[str, typer.Argument(help="Codelist C-code or name.")],
    values: Annotated[list[str] | None, typer.Argument(help="Values to check.")] = None,
    file: Annotated[
        Path | None, typer.Option("--file", help="CSV file to read values from.")
    ] = None,
    column: Annotated[str | None, typer.Option("--column", help="Column in --file.")] = None,
    report: Annotated[Path | None, typer.Option("--report", help="Write JSON report.")] = None,
    version: VersionOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Check values against a codelist; exit 2 if any are not valid submission values."""
    checked = list(values or [])
    if file is not None:
        if not column:
            _fail("--column is required with --file", json_out)
            return
        with file.open(newline="", encoding="utf-8") as fh:
            checked += [r[column] for r in csv.DictReader(fh) if r.get(column) not in (None, "")]
    try:
        pkg = load_cached(load_settings(), version)
        result = pkg.validate_values(codelist, checked)
    except CTError as exc:
        _fail(str(exc), json_out)
        return
    path = write_json_report(report, result) if report else None
    summary = "all values valid" if result["ok"] else f"invalid values: {result['invalid']}"
    emit(
        Result(
            ok=result["ok"],
            summary=summary,
            data=result,
            report_path=path,
            exit_code=Exit.OK if result["ok"] else Exit.VALIDATION,
        ),
        json_out,
    )
