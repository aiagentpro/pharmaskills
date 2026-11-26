# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""End-to-end orchestration of the SDTM pipeline for one study folder."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from pharmaskills.config import Settings
from pharmaskills.ct.loader import CTPackage
from pharmaskills.define import build_define, render_html, validate_define
from pharmaskills.history import safe_write_bytes, safe_write_text
from pharmaskills.manifest import RunManifest
from pharmaskills.sdtm import csdrg as csdrg_mod
from pharmaskills.sdtm import review as review_mod
from pharmaskills.sdtm import trace as trace_mod
from pharmaskills.sdtm.engine import BuildResult
from pharmaskills.sdtm.metadata import SdtmigMetadata, load_metadata
from pharmaskills.sdtm.models import ModelClient
from pharmaskills.sdtm.pipeline import (
    StudyFolder,
    build_datasets,
    load_study_folder,
    write_outputs,
)
from pharmaskills.sdtm.profile import profile_raw
from pharmaskills.sdtm.propose import propose_spec
from pharmaskills.sdtm.repair import (
    HeuristicRepairer,
    Issue,
    LLMRepairer,
    RepairOutcome,
    repair_loop,
)
from pharmaskills.sdtm.spec import Spec, load_spec, save_spec
from pharmaskills.sdtm.validate import (
    validate_datasets,
    write_validation_report,
)
from pharmaskills.sdtm.validate_spec import SpecReport, raw_columns_of, validate_spec
from pharmaskills.validators import ValidationReport


@dataclass
class RunSummary:
    ok: bool
    study: str
    out_dir: Path
    spec_path: Path
    datasets: dict[str, int] = field(default_factory=dict)
    build_errors: int = 0
    validation_engine: str = ""
    validation_errors: int = 0
    validation_warnings: int = 0
    unapproved: int = 0
    review_queue: int = 0
    repair: dict[str, Any] = field(default_factory=dict)
    seconds: float = 0.0
    notes: list[str] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = self.__dict__.copy()
        d["out_dir"] = str(self.out_dir)
        d["spec_path"] = str(self.spec_path)
        return d


def _issues(build: BuildResult, validation: ValidationReport) -> list[Issue]:
    out: list[Issue] = []
    for b in build.issues:
        out.append(
            {
                "rule": b.code,
                "domain": b.domain,
                "variable": b.variable,
                "severity": b.severity,
                "count": b.count,
                "message": b.message,
            }
        )
    for v in validation.issues:
        out.append(
            {
                "rule": v.rule,
                "domain": v.domain,
                "variable": v.variable,
                "severity": v.severity,
                "count": v.count,
                "message": v.message,
            }
        )
    return out


def _justified(spec: Spec) -> dict[str, dict[str, str]]:
    return {d: dict(s.omit) for d, s in spec.domains.items() if s.omit}


def run_study(
    root: Path | str,
    settings: Settings,
    ct: CTPackage | None,
    spec_path: Path | str | None = None,
    client: ModelClient | None = None,
    auto_approve_above: float | None = None,
    max_iter: int | None = None,
    engine: str = "auto",
    metadata: SdtmigMetadata | None = None,
    on: date | None = None,
) -> RunSummary:
    t0 = time.time()
    md = metadata or load_metadata()
    folder: StudyFolder = load_study_folder(root, spec_path)
    out = folder.out
    out.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []
    threshold = settings.sdtm.review_threshold
    manifest = RunManifest(command="sdtm run", model=client.name if client else "")
    manifest.versions = {
        "sdtmig": md.version,
        "ct": ct.version if ct else "none",
        "ct_sha256": ct.sha256 if ct else "",
    }
    for p in sorted((folder.root / folder.study.raw_dir).glob("*")):
        if p.is_file():
            manifest.add_input(p)

    # --- spec (propose when absent) ------------------------------------------------------
    spec = folder.spec
    spec_file = Path(spec_path) if spec_path else folder.root / "spec.yaml"
    if spec is None:
        proposal = propose_spec(folder.study, folder.raw, ct, client, md)
        spec = proposal.spec
        notes += proposal.notes
        save_spec(spec, folder.root / "spec.yaml")
        spec_file = folder.root / "spec.yaml"
        (out / "profile.json").write_text(
            json.dumps(profile_raw(folder.raw), indent=2, sort_keys=True) + "\n"
        )
    raw_cols = raw_columns_of(folder.raw)
    report: SpecReport = validate_spec(spec, raw_cols, ct, md)
    if not report.ok:
        (out / "spec_validation.json").write_text(json.dumps(report.to_dict(), indent=2) + "\n")
        return RunSummary(
            False,
            folder.study.studyid,
            out,
            spec_file,
            notes=notes + [f"spec validation failed: {len(report.errors)} errors"],
            seconds=time.time() - t0,
        )

    # --- review gate ---------------------------------------------------------------------
    queue = review_mod.build_review_queue(spec, threshold)
    if auto_approve_above is not None:
        spec = review_mod.auto_approve(spec, auto_approve_above)
        queue = review_mod.build_review_queue(spec, threshold)
    queue_path = out / "review_queue.xlsx"
    review_mod.write_review_queue_xlsx(queue, queue_path)

    # --- build, validate, repair -----------------------------------------------------------
    xpt_stamp = folder.study.timestamp
    holder: dict[str, Any] = {}

    def evaluate(s: Spec) -> tuple[list[Issue], int]:
        res = build_datasets(folder, ct, s, md)
        val = validate_datasets(res.datasets, settings, ct, None, "native", None, md, _justified(s))
        holder["result"], holder["validation"] = res, val
        issues = _issues(res, val)
        return issues, sum(i["count"] for i in issues if i["severity"] == "error")

    iterations = max_iter if max_iter is not None else settings.sdtm.repair_max_iter
    outcome: RepairOutcome | None = None
    if iterations > 0:
        proposer: Any = LLMRepairer(client, ct) if client else HeuristicRepairer(ct)
        outcome = repair_loop(
            spec, evaluate, proposer, lambda s: validate_spec(s, raw_cols, ct, md), iterations
        )
        spec = outcome.spec
        evaluate(spec)  # leave holder at the final spec
    else:
        evaluate(spec)
    result: BuildResult = holder["result"]
    save_spec(spec, folder.root / "spec.yaml" if spec_path is None else spec_file)

    written = write_outputs(result, out / "sdtm", folder.study.studyid, xpt_stamp, md)
    validation = validate_datasets(
        result.datasets,
        settings,
        ct,
        out / "sdtm" / "xpt",
        engine,
        out / "core",
        md,
        _justified(spec),
    )
    vpath = write_validation_report(validation, out / "validation_report.json")

    # --- documentation -------------------------------------------------------------------
    define_xml = build_define(result.datasets, spec, folder.study, ct, md, ct.version if ct else "")
    dpath = out / "define"
    safe_write_bytes(dpath / "define.xml", define_xml)
    safe_write_text(dpath / "define.html", render_html(define_xml))
    define_report = validate_define(define_xml, result.datasets)

    trace = trace_mod.build_traceability(result)
    trace_mod.write_traceability(trace, out / "traceability.csv")
    trace_problems = trace_mod.verify_traceability(result)

    unapproved = review_mod.unapproved_rows(spec)
    dict_licensed = {name: False for name in folder.dictionaries}
    text = csdrg_mod.build_csdrg(
        folder.study,
        spec,
        result,
        validation,
        md,
        ct.version if ct else "none",
        unapproved,
        dict_licensed,
        validation.notes[0] if validation.notes else "",
        on,
    )
    csdrg_mod.write_csdrg(text, out / "csdrg.md", out / "csdrg.docx")

    # --- manifest --------------------------------------------------------------------------
    for kind in written.values():
        for p in kind:
            manifest.add_output(p)
    for p in (dpath / "define.xml", vpath, out / "traceability.csv", out / "csdrg.md"):
        manifest.add_output(p)
    manifest.versions["validation_engine"] = f"{validation.engine} {validation.engine_version}"
    manifest.add_check("spec validation", report.ok)
    manifest.add_check("build without errors", result.ok, f"{len(result.errors)} error issue(s)")
    manifest.add_check(
        "conformance",
        validation.passed,
        f"{validation.errors} errors, {validation.warnings} warnings",
    )
    manifest.add_check("define-xml structural", define_report.passed)
    manifest.add_check("traceability", not trace_problems, "; ".join(trace_problems[:3]))
    manifest.notes += notes
    mpath = manifest.write(out)
    ok = result.ok and validation.passed and define_report.passed and not trace_problems
    return RunSummary(
        ok=ok,
        study=folder.study.studyid,
        out_dir=out,
        spec_path=folder.root / "spec.yaml" if spec_path is None else spec_file,
        datasets={n: d.df.height for n, d in sorted(result.datasets.items())},
        build_errors=len(result.errors),
        validation_engine=f"{validation.engine} {validation.engine_version}".strip(),
        validation_errors=validation.errors,
        validation_warnings=validation.warnings,
        unapproved=len(unapproved),
        review_queue=len(queue),
        repair={
            "iterations": [i.to_dict() for i in outcome.iterations] if outcome else [],
            "converged": outcome.converged if outcome else None,
            "stopped": outcome.stopped_reason if outcome else "repair disabled",
        },
        seconds=round(time.time() - t0, 2),
        notes=notes + validation.notes,
        files={
            "manifest": str(mpath),
            "validation_report": str(vpath),
            "define": str(dpath / "define.xml"),
            "csdrg": str(out / "csdrg.md"),
            "traceability": str(out / "traceability.csv"),
            "review_queue": str(queue_path),
        },
    )


__all__ = ["RunSummary", "run_study", "load_spec"]
