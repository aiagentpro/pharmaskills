# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills reg``: ind-checklist and ctd-map."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.history import safe_write_text
from pharmaskills.reg.ctd import CAVEAT, describe, list_content_types, resolve
from pharmaskills.reg.ind import build_checklist, collect_documents, gaps_csv, load_facts
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

app = typer.Typer(
    help="Regulatory submission helpers: IND checklist, CTD mapping.", no_args_is_help=True
)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("ind-checklist")
def ind_checklist(
    docs: Annotated[Path, typer.Option("--docs", help="Folder or file of available documents.")],
    facts: Annotated[
        Path | None, typer.Option("--facts", help="facts.yaml with program and form fields.")
    ] = None,
    out: Annotated[Path, typer.Option("--out", help="Full JSON report path.")] = Path(
        "ind-checklist.json"
    ),
    gaps: Annotated[
        Path | None, typer.Option("--gaps", help="Gap list CSV (default next to --out).")
    ] = None,
    json_out: JsonOpt = False,
) -> None:
    """Map documents to 21 CFR 312.23(a) items, forms, eCTD placement and gaps."""
    if not docs.exists():
        _fail(f"documents path not found: {docs}", json_out)
        return
    try:
        fx = load_facts(facts)
    except (OSError, ValueError) as exc:
        _fail(f"cannot read facts: {exc}", json_out)
        return
    except Exception as exc:  # noqa: BLE001 - YAML syntax errors
        _fail(f"cannot parse facts: {exc}", json_out)
        return
    checklist = build_checklist(collect_documents(docs), fx)
    gaps_path = gaps if gaps is not None else out.with_suffix(".gaps.csv")
    safe_write_text(gaps_path, gaps_csv(checklist))
    checklist["gaps_csv"] = str(gaps_path)
    path = write_json_report(out, checklist)
    n_gaps = len(checklist["gaps"])
    lines = [f"{len(checklist['items']) - n_gaps}/{len(checklist['items'])} IND items found"]
    if checklist["investigators_brochure_missing"]:
        lines.append("CRITICAL: investigator's brochure not found")
    lines += [f"  missing: {g['title']} ({g['citation']})" for g in checklist["gaps"]]
    lines.append(f"gap list: {gaps_path}")
    if checklist["non_us"]:
        lines.append(checklist["non_us_note"])
    lines.append("eCTD placement is a guide; verify against the FDA eCTD Module 1 specification.")
    ok = n_gaps == 0
    emit(
        Result(ok, "\n".join(lines), checklist, path, Exit.OK if ok else Exit.VALIDATION), json_out
    )


@app.command("ctd-map")
def ctd_map(
    content_type: Annotated[
        str | None, typer.Option("--content-type", help="Content type, e.g. 'csr'.")
    ] = None,
    list_all: Annotated[bool, typer.Option("--list", help="List known content types.")] = False,
    out: Annotated[Path | None, typer.Option("--out", help="Write the JSON report here.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Map a content type to its ICH M4 module and section number."""
    if list_all:
        rows = list_content_types()
        path = write_json_report(out, {"content_types": rows, "caveat": CAVEAT}) if out else None
        summary = "\n".join(f"{r['section']:9s} {r['content_type']}  ({r['label']})" for r in rows)
        emit(Result(True, summary, {"content_types": rows, "caveat": CAVEAT}, path), json_out)
        return
    if not content_type:
        _fail("give --content-type X or --list", json_out)
        return
    hits = resolve(content_type)
    if not hits:
        _fail(
            f"unknown content type {content_type!r}; run 'reg ctd-map --list'",
            json_out,
            Exit.VALIDATION,
        )
        return
    rows = [describe(h) for h in hits]
    data = {"query": content_type, "matches": rows, "caveat": CAVEAT}
    path = write_json_report(out, data) if out else None
    summary = (
        "\n".join(
            f"{r['module']} section {r['section']}: {r['section_title']} ({r['label']})"
            for r in rows
        )
        + f"\n{CAVEAT}"
    )
    emit(Result(True, summary, data, path), json_out)


@app.command("required-studies")
def required_studies_cmd(
    modality: Annotated[
        str, typer.Option("--modality", help="small-molecule, biologic or oncology.")
    ],
    stage: Annotated[
        str, typer.Option("--stage", help="first-in-human, phase2, phase3 or marketing.")
    ],
    duration_weeks: Annotated[
        float | None,
        typer.Option("--duration-weeks", help="Planned clinical dosing duration in weeks."),
    ] = None,
    out: Annotated[Path | None, typer.Option("--out", help="Write the JSON report here.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Required nonclinical studies for a modality and stage (ICH M3(R2) and companions)."""
    from pharmaskills.reg.required import RequiredStudiesError, required_studies

    try:
        report = required_studies(modality, stage, duration_weeks)
    except RequiredStudiesError as exc:
        _fail(str(exc), json_out, Exit.VALIDATION)
        return
    path = write_json_report(out, {"tool": "reg required-studies", **report}) if out else None
    lines = [f"{modality} {stage}: {len(report['studies'])} studies due on or before this stage"]
    for row in report["studies"]:
        flag = " [UNCERTAIN]" if row["uncertain"] else ""
        lines.append(f"  {row['due_by']:15s} {row['study']} ({row['citation']}){flag}")
    rd = report["repeat_dose"]
    if rd:
        lines.append(
            f"repeat-dose: rodent {rd['rodent_weeks']:g} wk, non-rodent {rd['nonrodent_weeks']:g}"
            f" wk ({rd['species']})"
        )
    lines.append(report["caveat"])
    emit(Result(True, "\n".join(lines), report, path), json_out)
