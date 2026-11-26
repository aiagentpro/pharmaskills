# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills sdtm``: init, profile, propose, review, build, validate, repair, document, run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.config import load_settings
from pharmaskills.ct import CTError, CTPackage, load_cached, parse_package
from pharmaskills.sdtm import review as review_mod
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.models import ModelNotConfigured, make_client
from pharmaskills.sdtm.pipeline import build_datasets, load_study_folder, write_outputs
from pharmaskills.sdtm.profile import profile_raw
from pharmaskills.sdtm.spec import save_spec
from pharmaskills.sdtm.validate import (
    load_xpt_datasets,
    summarise,
    validate_datasets,
    write_validation_report,
)
from pharmaskills.sdtm.validate_spec import raw_columns_of, validate_spec
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
StudyArg = Annotated[Path, typer.Argument(help="Study folder (study.yaml and raw/).")]
CtFileOpt = Annotated[
    Path | None, typer.Option("--ct-file", help="CDISC CT package file instead of the cache.")
]
SpecOpt = Annotated[Path | None, typer.Option("--spec", help="Mapping spec (default spec.yaml).")]

app = typer.Typer(help="SDTM mapper.", no_args_is_help=True)


def _ct(ct_file: Path | None) -> CTPackage | None:
    if ct_file is not None:
        return parse_package(ct_file, version=ct_file.stem)
    try:
        return load_cached(load_settings())
    except CTError:
        return None


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


@app.command("init")
def sdtm_init(
    study: StudyArg,
    protocol: Annotated[Path | None, typer.Option("--protocol", help="Protocol DOCX.")] = None,
    studyid: Annotated[str | None, typer.Option("--studyid")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Draft study.yaml from the protocol and raw files; the user must confirm it."""
    from pharmaskills.sdtm.init import draft_study, write_study_yaml

    data, confirm = draft_study(study.resolve(), protocol, studyid)
    path = write_study_yaml(study.resolve(), data)
    emit(
        Result(
            ok=True,
            summary=f"wrote {path}\nPlease confirm:\n- " + "\n- ".join(confirm),
            data={"path": str(path), "confirm": confirm, "study": data},
        ),
        json_out,
    )


@app.command("profile")
def sdtm_profile(
    study: StudyArg,
    out: Annotated[Path | None, typer.Option("--out")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Profile every raw file (types, null rates, value samples, date formats)."""
    try:
        folder = load_study_folder(study)
    except (FileNotFoundError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    prof = profile_raw(folder.raw)
    path = write_json_report(out or folder.out / "profile.json", prof)
    lines = [
        f"{f}: {p['rows']} rows, {len(p['columns'])} columns, subject keys "
        f"{p['candidate_subject_keys']}"
        for f, p in prof["files"].items()
    ]
    emit(Result(ok=True, summary="\n".join(lines), data=prof, report_path=path), json_out)


@app.command("propose")
def sdtm_propose(
    study: StudyArg,
    ct_file: CtFileOpt = None,
    no_model: Annotated[bool, typer.Option("--no-model", help="Skeleton only.")] = False,
    out: Annotated[Path | None, typer.Option("--out", help="Spec output path.")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Propose a mapping spec (deterministic skeleton, refined by the configured model)."""
    from pharmaskills.sdtm.propose import propose_spec

    settings = load_settings()
    try:
        folder = load_study_folder(study)
    except (FileNotFoundError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    client = None
    if not no_model:
        try:
            client = make_client(settings.model)
        except ModelNotConfigured:
            client = None
    res = propose_spec(folder.study, folder.raw, _ct(ct_file), client)
    path = out or folder.root / "spec.yaml"
    save_spec(res.spec, path)
    summary = (
        f"wrote {path}\n"
        + "\n".join(res.notes)
        + f"\nspec validation: {len(res.report.errors)} errors, "
        f"{len(res.report.issues) - len(res.report.errors)} warnings"
    )
    emit(
        Result(
            ok=res.report.ok,
            summary=summary,
            data={
                "spec_path": str(path),
                "classification": {k: v.to_dict() for k, v in res.classification.items()},
                "validation": res.report.to_dict(),
                "notes": res.notes,
            },
            exit_code=Exit.OK if res.report.ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("validate-spec")
def sdtm_validate_spec(
    study: StudyArg, spec: SpecOpt = None, ct_file: CtFileOpt = None, json_out: JsonOpt = False
) -> None:
    """Validate the mapping spec against SDTMIG, CT and the raw columns."""
    try:
        folder = load_study_folder(study, spec)
    except (FileNotFoundError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    if folder.spec is None:
        _fail("no spec.yaml found; run `sdtm propose`", json_out)
        return
    rep = validate_spec(folder.spec, raw_columns_of(folder.raw), _ct(ct_file))
    lines = [f"{i.severity} {i.code} {i.domain}.{i.variable}: {i.message}" for i in rep.issues[:40]]
    emit(
        Result(
            ok=rep.ok,
            summary="spec ok" if rep.ok and not lines else "\n".join(lines),
            data=rep.to_dict(),
            exit_code=Exit.OK if rep.ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("review")
def sdtm_review(
    study: StudyArg,
    apply: Annotated[Path | None, typer.Option("--apply", help="Decisions xlsx to apply.")] = None,
    auto_approve_above: Annotated[float | None, typer.Option("--auto-approve-above")] = None,
    spec: SpecOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Write the review queue, or apply reviewer decisions (or auto-approval) to the spec."""
    settings = load_settings()
    try:
        folder = load_study_folder(study, spec)
    except (FileNotFoundError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    if folder.spec is None:
        _fail("no spec.yaml found; run `sdtm propose`", json_out)
        return
    new = folder.spec
    spec_path = spec or folder.root / "spec.yaml"
    if apply is not None:
        try:
            new = review_mod.apply_decisions(new, review_mod.read_review_decisions(apply))
        except ValueError as exc:
            _fail(str(exc), json_out, Exit.VALIDATION)
            return
    if auto_approve_above is not None:
        new = review_mod.auto_approve(new, auto_approve_above)
    if new is not folder.spec:
        save_spec(new, spec_path)
    queue = review_mod.build_review_queue(new, settings.sdtm.review_threshold)
    qpath = review_mod.write_review_queue_xlsx(queue, folder.out / "review_queue.xlsx")
    unapproved = review_mod.unapproved_rows(new)
    lines = [f"{r.domain}.{r.variable}: {r.reason}" for r in queue[:30]]
    emit(
        Result(
            ok=True,
            summary=f"{len(queue)} rows need review, {len(unapproved)} unapproved\n"
            + "\n".join(lines),
            data={"queue": len(queue), "unapproved": len(unapproved), "queue_path": str(qpath)},
            report_path=str(qpath),
        ),
        json_out,
    )


@app.command("build")
def sdtm_build(
    study: StudyArg, spec: SpecOpt = None, ct_file: CtFileOpt = None, json_out: JsonOpt = False
) -> None:
    """Deterministically execute the spec and write XPT v5 and Dataset-JSON."""
    try:
        folder = load_study_folder(study, spec)
        result = build_datasets(folder, _ct(ct_file))
    except (FileNotFoundError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    written = write_outputs(
        result, folder.out / "sdtm", folder.study.studyid, folder.study.timestamp
    )
    counts = {n: d.df.height for n, d in sorted(result.datasets.items())}
    errors = [i.to_dict() for i in result.errors]
    emit(
        Result(
            ok=result.ok,
            summary=f"built {len(counts)} datasets: {counts}\n"
            + (f"{len(errors)} build errors" if errors else "no build errors"),
            data={
                "datasets": counts,
                "issues": [i.to_dict() for i in result.issues],
                "files": {k: [str(p) for p in v] for k, v in written.items()},
            },
            exit_code=Exit.OK if result.ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("validate")
def sdtm_validate(
    study: StudyArg,
    engine: Annotated[str, typer.Option("--engine", help="auto, core or native.")] = "auto",
    ct_file: CtFileOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Validate built datasets with CDISC CORE (when configured) or the native checks."""
    from pharmaskills.sdtm.core import CoreUnavailable

    settings = load_settings()
    xpt = study.resolve() / "out" / "sdtm" / "xpt"
    if not xpt.is_dir():
        _fail(f"{xpt} not found; run `sdtm build` first", json_out)
        return
    md = load_metadata()
    try:
        datasets = load_xpt_datasets(xpt, md)
        folder = load_study_folder(study)
        justified = (
            {d: dict(s.omit) for d, s in folder.spec.domains.items() if s.omit}
            if folder.spec
            else None
        )
        report = validate_datasets(
            datasets,
            settings,
            _ct(ct_file),
            xpt,
            engine,
            study.resolve() / "out" / "core",
            md,
            justified,
        )
    except CoreUnavailable as exc:
        _fail(str(exc), json_out)
        return
    path = write_validation_report(report, study.resolve() / "out" / "validation_report.json")
    emit(
        Result(
            ok=report.passed,
            summary=summarise(report),
            data=report.to_dict(),
            report_path=str(path),
            exit_code=Exit.OK if report.passed else Exit.VALIDATION,
        ),
        json_out,
    )


def _run(
    study: Path,
    spec: Path | None,
    ct_file: Path | None,
    auto: float | None,
    max_iter: int | None,
    engine: str,
    no_model: bool,
    json_out: bool,
) -> None:
    from pharmaskills.sdtm.core import CoreUnavailable
    from pharmaskills.sdtm.run import run_study

    settings = load_settings()
    client = None
    if not no_model:
        try:
            client = make_client(settings.model)
        except ModelNotConfigured:
            client = None
    try:
        s = run_study(study, settings, _ct(ct_file), spec, client, auto, max_iter, engine)
    except (FileNotFoundError, ValueError, CoreUnavailable) as exc:
        _fail(str(exc), json_out)
        return
    summary = (
        f"{s.study}: {'OK' if s.ok else 'ISSUES'} in {s.seconds}s\n"
        f"datasets: {s.datasets}\n"
        f"validation: {s.validation_engine} errors={s.validation_errors} "
        f"warnings={s.validation_warnings}; build errors={s.build_errors}\n"
        f"review queue: {s.review_queue} rows; unapproved mappings: {s.unapproved}\n"
        f"outputs under {s.out_dir}"
    )
    emit(
        Result(
            ok=s.ok,
            summary=summary,
            data=json.loads(json.dumps(s.to_dict(), default=str)),
            report_path=s.files.get("manifest"),
            exit_code=Exit.OK if s.ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("repair")
def sdtm_repair(
    study: StudyArg,
    max_iter: Annotated[int, typer.Option("--max-iter")] = 5,
    spec: SpecOpt = None,
    ct_file: CtFileOpt = None,
    no_model: Annotated[bool, typer.Option("--no-model")] = False,
    json_out: JsonOpt = False,
) -> None:
    """Run the bounded build, validate and repair loop (spec changes only)."""
    _run(study, spec, ct_file, None, max_iter, "auto", no_model, json_out)


@app.command("document")
def sdtm_document(
    study: StudyArg, spec: SpecOpt = None, ct_file: CtFileOpt = None, json_out: JsonOpt = False
) -> None:
    """Write Define-XML, the cSDRG draft and the traceability matrix."""
    _run(study, spec, ct_file, None, 0, "auto", True, json_out)


@app.command("run")
def sdtm_run(
    study: StudyArg,
    spec: SpecOpt = None,
    ct_file: CtFileOpt = None,
    auto_approve_above: Annotated[float | None, typer.Option("--auto-approve-above")] = None,
    max_iter: Annotated[int | None, typer.Option("--max-iter")] = None,
    engine: Annotated[str, typer.Option("--engine", help="auto, core or native.")] = "auto",
    no_model: Annotated[bool, typer.Option("--no-model")] = False,
    json_out: JsonOpt = False,
) -> None:
    """Run every step end to end."""
    _run(study, spec, ct_file, auto_approve_above, max_iter, engine, no_model, json_out)


@app.command("explain")
def sdtm_explain(
    variable: Annotated[str, typer.Argument(help="DOMAIN.VARIABLE, for example AE.AESEV.")],
    json_out: JsonOpt = False,
) -> None:
    """Show the SDTMIG definition, core status and codelist of a variable."""
    md = load_metadata()
    dom, _, var = variable.partition(".")
    meta = md.domain(dom.upper())
    vm = meta.var(var.upper()) if meta else None
    if meta is None or vm is None:
        _fail(f"{variable} is not defined in SDTMIG {md.version}", json_out, Exit.VALIDATION)
        return
    emit(
        Result(
            ok=True,
            summary=f"{dom.upper()}.{vm.name}: {vm.label} ({vm.type}, {vm.core}"
            + (f", codelist {vm.codelist}" if vm.codelist else "")
            + f")\nclass: {meta.class_}; structure: {meta.structure}",
            data={"domain": dom.upper(), **vm.model_dump(), "class": meta.class_},
        ),
        json_out,
    )
