# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills cdash``: map eCRF fields to CDASH variables and controlled terminology."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.banners import banner_text
from pharmaskills.cdash.mapper import CdashError, forms, map_fields, read_fields
from pharmaskills.config import load_settings
from pharmaskills.ct import CTError, load_cached
from pharmaskills.ct.loader import CTPackage, parse_package
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
app = typer.Typer(help="CDASH eCRF mapping.", no_args_is_help=True)


@app.callback()
def _root() -> None:
    """CDASH eCRF mapping."""


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


def _ct(ct_file: Path | None) -> CTPackage | None:
    if ct_file is not None:
        return parse_package(ct_file, version=ct_file.stem)
    try:
        return load_cached(load_settings())
    except CTError:
        return None


@app.command("map")
def map_cmd(
    form: Annotated[str, typer.Option("--form", help=" | ".join(forms()))],
    fields: Annotated[Path, typer.Option("--fields", help="CSV: label[,values] per field.")],
    ct_file: Annotated[
        Path | None, typer.Option("--ct-file", help="CDISC CT package file instead of the cache.")
    ] = None,
    csv_out: Annotated[Path | None, typer.Option("--csv", help="Flat mapping CSV path.")] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Map collected field labels to CDASH variables; flag unknown fields, resolve CT values."""
    try:
        ct = _ct(ct_file)
        report = map_fields(form, read_fields(fields), ct)
    except (CdashError, CTError, OSError) as exc:
        _fail(str(exc), json_out)
        return
    report = {"tool": "cdash map", "banner": banner_text(), **report}
    report_path = out if out is not None else Path("out") / f"cdash_{form.lower()}.json"
    path = write_json_report(report_path, report)
    if csv_out is not None:
        csv_out.parent.mkdir(parents=True, exist_ok=True)
        with csv_out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["field_label", "variable", "core", "codelist", "match", "flag"])
            for r in report["fields"]:
                w.writerow(
                    [
                        r["field_label"],
                        r["variable"] or "",
                        r["core"] or "",
                        r["codelist"] or "",
                        r["match"],
                        r["flag"],
                    ]
                )
    lines = [
        f"{report['form']}: {report['mapped']} of {len(report['fields'])} fields mapped, "
        f"{len(report['unknown_fields'])} unknown, {len(report['unresolved_values'])} "
        "unresolved values" + ("" if ct else " (no CT package: values not resolved)")
    ]
    lines += [f"  unknown: {u}" for u in report["unknown_fields"][:15]]
    if report["missing_highly_recommended"]:
        lines.append(
            "  highly recommended not covered: " + ", ".join(report["missing_highly_recommended"])
        )
    ok = bool(report["passed"])
    emit(Result(ok, "\n".join(lines), report, path, Exit.OK if ok else Exit.VALIDATION), json_out)


@app.command("build-spec")
def build_spec_cmd(
    soa: Annotated[Path, typer.Option("--soa", help="Schedule of activities CSV (wide layout).")],
    fields: Annotated[
        list[str],
        typer.Option("--fields", help="FORM=fields.csv, repeatable (forms AE CM DM VS LB EX)."),
    ],
    ct_file: Annotated[
        Path | None, typer.Option("--ct-file", help="CDISC CT package file instead of the cache.")
    ] = None,
    xlsx: Annotated[Path | None, typer.Option("--xlsx", help="crf_spec.xlsx path.")] = None,
    out: Annotated[Path | None, typer.Option("--out", help="JSON report path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Derive forms per visit from the SoA, map fields to CDASH and CT, write crf_spec.xlsx."""
    from pharmaskills.cdash.spec import build_spec

    try:
        files: dict[str, Path] = {}
        for item in fields:
            if "=" not in item:
                raise CdashError(f"--fields must look like AE=path.csv, got {item!r}")
            form, path = item.split("=", 1)
            files[form.strip().upper()] = Path(path.strip())
        ct = _ct(ct_file)
        xlsx_path = xlsx if xlsx is not None else Path("out") / "crf_spec.xlsx"
        report = build_spec(soa, files, ct, xlsx_path)
    except (CdashError, CTError, OSError) as exc:
        _fail(str(exc), json_out)
        return
    report = {"tool": "cdash build-spec", "banner": banner_text(), **report}
    path = write_json_report(out if out is not None else xlsx_path.with_suffix(".json"), report)
    lines = [
        f"{len(report['forms_by_visit'])} forms across {len(report['visits'])} visits; "
        f"{len(report['unmapped_procedures'])} procedures have no CDASH metadata here",
        f"unknown fields: {len(report['unknown_fields'])}, unresolved CT values: "
        f"{len(report['unresolved_values'])}"
        + ("" if ct else " (no CT package: values not resolved)"),
        f"workbook: {xlsx_path}",
    ]
    lines += [f"  unknown: {u}" for u in report["unknown_fields"][:15]]
    ok = bool(report["passed"])
    emit(Result(ok, "\n".join(lines), report, path, Exit.OK if ok else Exit.VALIDATION), json_out)
