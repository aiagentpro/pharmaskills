# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills define``: build, validate, render Define-XML 2.1."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from lxml import etree

from pharmaskills.config import load_settings
from pharmaskills.ct import CTError, CTPackage, load_cached, parse_package
from pharmaskills.define.builder import build_define
from pharmaskills.define.render import render_html
from pharmaskills.define.validator import validate_define
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.pipeline import build_datasets, load_study_folder
from pharmaskills.util.output import Exit, Result, emit, write_json_report
from pharmaskills.util.xmlsafe import UnsafeXmlError

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

app = typer.Typer(help="Define-XML 2.1: build, validate, render.", no_args_is_help=True)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("build")
def define_build(
    study_dir: Annotated[Path, typer.Argument(help="Study folder (study.yaml, raw/).")],
    spec: Annotated[Path | None, typer.Option("--spec", help="Mapping spec YAML.")] = None,
    out: Annotated[Path | None, typer.Option("--out", help="Output directory.")] = None,
    ct_file: Annotated[
        Path | None, typer.Option("--ct-file", help="CT package file instead of the cache.")
    ] = None,
    json_out: JsonOpt = False,
) -> None:
    """Build define.xml and define.html for a study."""
    try:
        folder = load_study_folder(study_dir, spec_path=spec)
        ct: CTPackage | None
        if ct_file is not None:
            ct = parse_package(ct_file)
        else:
            try:
                ct = load_cached(load_settings())
            except CTError:
                ct = None
        result = build_datasets(folder, ct)
        if folder.spec is None:
            raise FileNotFoundError("no spec available")
        md = load_metadata()
        xml = build_define(
            result.datasets, folder.spec, folder.study, ct, md, ct.version if ct else ""
        )
        html = render_html(xml)
        report = validate_define(xml, result.datasets)
        dest = out or (folder.root / "out" / "define")
        dest.mkdir(parents=True, exist_ok=True)
        xml_path, html_path = dest / "define.xml", dest / "define.html"
        xml_path.write_bytes(xml)
        html_path.write_text(html, encoding="utf-8")
    except (OSError, ValueError, KeyError, RuntimeError, etree.LxmlError) as exc:
        _fail(f"define build failed: {exc}", json_out)
        return
    report_path = write_json_report(dest / "define.validation.json", report.to_dict())
    data = {
        "xml": str(xml_path),
        "html": str(html_path),
        "datasets": sorted(result.datasets),
        "ct": ct.version if ct else None,
        "engine_errors": len(result.errors),
        "validation": {"passed": report.passed, "errors": report.errors},
    }
    emit(
        Result(
            ok=report.passed,
            summary=f"wrote {xml_path} and {html_path}; {len(result.datasets)} datasets, "
            f"validation {'passed' if report.passed else f'failed ({report.errors} errors)'}",
            data=data,
            report_path=report_path,
            exit_code=Exit.OK if report.passed else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("validate")
def define_validate(
    file: Annotated[Path, typer.Argument(help="define.xml to validate.")],
    xsd: Annotated[Path | None, typer.Option("--xsd", help="Official Define-XML XSD.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Structurally validate a Define-XML file; exit 2 on failure."""
    if not file.is_file():
        _fail(f"file not found: {file}", json_out)
        return
    report = validate_define(file, None, xsd)
    path = write_json_report(file.with_suffix(".validation.json"), report.to_dict())
    shown = [i for i in report.issues if i.severity != "info"][:20]
    summary = (
        "define.xml is valid"
        if report.passed
        else f"{report.errors} errors:\n" + "\n".join(f"{i.rule}: {i.message}" for i in shown)
    )
    emit(
        Result(
            ok=report.passed,
            summary=summary,
            data=report.to_dict(),
            report_path=path,
            exit_code=Exit.OK if report.passed else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("render")
def define_render(
    file: Annotated[Path, typer.Argument(help="define.xml to render.")],
    out: Annotated[Path | None, typer.Option("--out", help="HTML output file.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Render a Define-XML file to a self-contained HTML page."""
    try:
        html = render_html(file)
    except (OSError, ValueError, UnsafeXmlError, etree.LxmlError) as exc:
        _fail(f"render failed: {exc}", json_out)
        return
    dest = out or file.with_suffix(".html")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html, encoding="utf-8")
    except OSError as exc:
        _fail(f"cannot write {dest}: {exc}", json_out)
        return
    emit(
        Result(ok=True, summary=f"wrote {dest}", data={"html": str(dest), "bytes": len(html)}),
        json_out,
    )
