# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Study folder loading, building and writing of SDTM outputs."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import polars as pl

from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm.datasetjson import dataset_json, write_dataset_json
from pharmaskills.sdtm.engine import BuildResult, Dataset, Engine
from pharmaskills.sdtm.metadata import SdtmigMetadata, load_metadata
from pharmaskills.sdtm.readers import load_raw_dir, read_raw_file
from pharmaskills.sdtm.spec import Spec, StudyConfig, load_spec, load_study
from pharmaskills.sdtm.xpt import write_xpt
from pharmaskills.util.paths import resolve_within

STUDY_FILE = "study.yaml"
SPEC_FILE = "spec.yaml"
OUT_DIR = "out"


@dataclass
class StudyFolder:
    root: Path
    study: StudyConfig
    raw: dict[str, pl.DataFrame]
    spec: Spec | None = None
    dictionaries: dict[str, str] = field(default_factory=dict)

    @property
    def out(self) -> Path:
        return self.root / OUT_DIR


def load_study_folder(root: Path | str, spec_path: Path | str | None = None) -> StudyFolder:
    base = Path(root).resolve()
    study_file = base / STUDY_FILE
    if not study_file.is_file():
        raise FileNotFoundError(f"{study_file} not found; run `pharmaskills sdtm init`")
    study = load_study(study_file)
    raw = load_raw_dir(resolve_within(base, study.raw_dir))
    for name, rel in study.dictionaries.items():
        raw[name] = read_raw_file(resolve_within(base, rel))
    spec: Spec | None = None
    sp = Path(spec_path) if spec_path else base / SPEC_FILE
    if spec_path and not sp.is_absolute():
        sp = base / sp if (base / sp).exists() else sp
    if sp.is_file():
        spec = load_spec(sp)
    return StudyFolder(base, study, raw, spec, dict(study.dictionaries))


def build_datasets(
    folder: StudyFolder,
    ct: CTPackage | None,
    spec: Spec | None = None,
    metadata: SdtmigMetadata | None = None,
) -> BuildResult:
    use = spec or folder.spec
    if use is None:
        raise FileNotFoundError("no spec.yaml; run `pharmaskills sdtm propose` or supply --spec")
    return Engine(use, folder.study, folder.raw, ct, metadata).build()


def dataset_keys(ds: Dataset, md: SdtmigMetadata) -> list[str]:
    meta = md.domain("SUPPQUAL" if ds.supp else ds.domain)
    return [k for k in (meta.keys if meta else []) if k in ds.df.columns]


def write_outputs(
    result: BuildResult,
    out_dir: Path,
    studyid: str,
    timestamp: str,
    md: SdtmigMetadata | None = None,
) -> dict[str, list[Path]]:
    """Write XPT v5 and Dataset-JSON for every dataset. Returns the files by kind."""
    md = md or load_metadata()
    xpt_dir, json_dir = out_dir / "xpt", out_dir / "json"
    written: dict[str, list[Path]] = {"xpt": [], "json": []}
    for name, ds in sorted(result.datasets.items()):
        labels = ds.column_labels(md)
        label = ds.label[:40]
        written["xpt"].append(
            write_xpt(ds.df, xpt_dir / f"{name.lower()}.xpt", name, label, labels, timestamp)
        )
        payload = dataset_json(
            ds.df, name, label, studyid, labels, dataset_keys(ds, md), timestamp, result.ct_version
        )
        written["json"].append(write_dataset_json(json_dir / f"{name.lower()}.json", payload))
    return written
