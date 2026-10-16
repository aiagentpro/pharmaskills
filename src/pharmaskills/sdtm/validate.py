# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Validation orchestration: read built XPT files and run CORE or the native checks."""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl

from pharmaskills.config import Settings
from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm import core, native_rules
from pharmaskills.sdtm.engine import Dataset
from pharmaskills.sdtm.metadata import SdtmigMetadata, load_metadata
from pharmaskills.validators import ValidationReport

INTEGER_SUFFIXES = ("SEQ", "DY")


def read_xpt_dataset(path: Path, md: SdtmigMetadata) -> Dataset:
    import pyreadstat

    pdf, meta = pyreadstat.read_xport(str(path))
    name = path.stem.upper()
    data: dict[str, list[object]] = {}
    for c in pdf.columns:
        values = pdf[c].tolist()
        if pdf[c].dtype.kind in ("f", "i"):
            data[c] = [None if v != v else v for v in values]
        else:
            data[c] = [None if v is None or v == "" else v for v in values]
    df = pl.DataFrame(data, strict=False)
    supp = name.startswith("SUPP")
    domain = name[4:] if supp else name
    meta_dom = md.domain("SUPPQUAL" if supp else domain)
    casts = []
    for c in df.columns:
        if df.schema[c] in (pl.Float64, pl.Float32, pl.Int64):
            if c.endswith(INTEGER_SUFFIXES) or c == "AGE":
                casts.append(pl.col(c).round(0).cast(pl.Int64, strict=False))
            else:
                casts.append(pl.col(c).cast(pl.Float64))
    if casts:
        df = df.with_columns(casts)
    label = str(getattr(meta, "file_label", "") or (meta_dom.label if meta_dom else ""))
    return Dataset(name, label, df, meta_dom, domain, supp=supp)


def load_xpt_datasets(xpt_dir: Path, md: SdtmigMetadata | None = None) -> dict[str, Dataset]:
    md = md or load_metadata()
    out: dict[str, Dataset] = {}
    for p in sorted(Path(xpt_dir).glob("*.xpt")):
        ds = read_xpt_dataset(p, md)
        out[ds.name] = ds
    return out


def validate_datasets(
    datasets: dict[str, Dataset],
    settings: Settings,
    ct: CTPackage | None,
    xpt_dir: Path | None = None,
    engine: str = "auto",
    work_dir: Path | None = None,
    metadata: SdtmigMetadata | None = None,
    justified: dict[str, dict[str, str]] | None = None,
) -> ValidationReport:
    """Run CORE when configured (``engine`` auto or core), otherwise the native checks."""
    want_core = engine in ("auto", "core")
    if want_core and xpt_dir is not None and core.find_executable(settings.core):
        try:
            report = core.run_core(settings.core, xpt_dir, ct_package="", work_dir=work_dir)
            report.notes.append("Validated with CDISC CORE.")
            return report
        except core.CoreUnavailable as exc:
            if engine == "core":
                raise
            fallback = native_rules.validate_native(datasets, ct, metadata, justified)
            fallback.notes += [native_rules.NOTE, f"CORE did not run: {exc}"]
            return fallback
    if engine == "core":
        raise core.CoreUnavailable(
            "engine 'core' requested but no CORE executable is configured "
            "(set PHARMASKILLS_CORE_PATH)"
        )
    report = native_rules.validate_native(datasets, ct, metadata, justified)
    report.notes.append(native_rules.NOTE)
    if want_core and core.core_library_version():
        report.notes.append(
            "The cdisc-rules-engine library is installed but ships no rules or cache; "
            "configure PHARMASKILLS_CORE_PATH to run CORE."
        )
    return report


def write_validation_report(report: ValidationReport, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n")
    return path


def summarise(report: ValidationReport, limit: int = 12) -> str:
    lines = [
        f"engine: {report.engine} {report.engine_version}".strip(),
        f"errors: {report.errors}  warnings: {report.warnings}",
    ]
    for issue in sorted(report.issues, key=lambda i: (i.severity != "error", i.rule))[:limit]:
        lines.append(
            f"  {issue.severity:7s} {issue.rule} {issue.domain}.{issue.variable} "
            f"x{issue.count}: {issue.message}"
        )
    if len(report.issues) > limit:
        lines.append(f"  ... {len(report.issues) - limit} more in the report file")
    lines.extend(report.notes)
    return "\n".join(lines)
