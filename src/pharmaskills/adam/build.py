# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Build ADSL and ADAE from SDTM XPT datasets: datasets, spec workbook, code and report."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import polars as pl
from openpyxl import Workbook
from openpyxl.styles import Font

from pharmaskills.adam import derive
from pharmaskills.adam.spec import AdamSpec, dump_spec
from pharmaskills.sdtm.datasetjson import dataset_json, write_dataset_json
from pharmaskills.sdtm.validate import load_xpt_datasets
from pharmaskills.sdtm.xpt import write_xpt

REQUIRED_SDTM = ("DM", "EX", "AE")
SUPPORTED = ("ADSL", "ADAE")
_FIXED = datetime(2025, 10, 1)
# openpyxl stamps dcterms:modified with the current time on every save, overriding the workbook
# properties, so the value is pinned again in the saved package.
_MODIFIED_RE = re.compile(rb"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)")
XPT_SUBDIRS = ("out/sdtm/xpt", "gold/sdtm", "sdtm/xpt", "sdtm")


class AdamInputError(ValueError):
    """SDTM input is missing or unusable."""


@dataclass
class SdtmFrames:
    dm: pl.DataFrame
    ex: pl.DataFrame
    ae: pl.DataFrame
    source: Path
    files: list[Path] = field(default_factory=list)


def find_sdtm_dir(path: Path) -> Path:
    """Accept a folder of XPT files or a study folder that contains one."""
    p = Path(path)
    if not p.is_dir():
        raise AdamInputError(f"not a folder: {p}")
    if any(p.glob("*.xpt")):
        return p
    for sub in XPT_SUBDIRS:
        cand = p / sub
        if cand.is_dir() and any(cand.glob("*.xpt")):
            return cand
    raise AdamInputError(f"no SDTM .xpt files found in {p} or its usual subfolders")


def load_sdtm(path: Path) -> SdtmFrames:
    src = find_sdtm_dir(path)
    datasets = load_xpt_datasets(src)
    missing = [d for d in REQUIRED_SDTM if d not in datasets]
    if missing:
        raise AdamInputError(f"required SDTM datasets missing in {src}: {', '.join(missing)}")
    files = [src / f"{d.lower()}.xpt" for d in REQUIRED_SDTM if (src / f"{d.lower()}.xpt").exists()]
    return SdtmFrames(datasets["DM"].df, datasets["EX"].df, datasets["AE"].df, src, files)


def derive_all(frames: SdtmFrames, spec: AdamSpec) -> dict[str, pl.DataFrame]:
    adsl = derive.derive_adsl(frames.dm, frames.ex, spec)
    adae = derive.derive_adae(frames.ae, adsl, spec)
    return {"ADSL": adsl, "ADAE": adae}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def spec_workbook_bytes(spec: AdamSpec) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Variables"
    header = ["Dataset", "Variable", "Label", "Type", "Source", "Derivation"]
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for ds in SUPPORTED:
        for v in derive.VARIABLES[ds]:
            ws.append([v.dataset, v.name, v.label, v.type, v.source, v.derivation])
    for col, width in zip("ABCDEF", (9, 12, 40, 7, 22, 80), strict=True):
        ws.column_dimensions[col].width = width
    p = wb.create_sheet("Parameters")
    p.append(["Key", "Value"])
    for c in p[1]:
        c.font = Font(bold=True)
    for line in dump_spec(spec).splitlines():
        p.append(["spec", line])
    wb.properties.created = wb.properties.modified = _FIXED
    wb.properties.creator = wb.properties.lastModifiedBy = "PharmaSkills"
    buf = io.BytesIO()
    wb.save(buf)
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    out = io.BytesIO()
    stamp = (_FIXED.year, _FIXED.month, _FIXED.day, 0, 0, 0)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in sorted(src.infolist(), key=lambda i: i.filename):
            zi = zipfile.ZipInfo(info.filename, date_time=stamp)
            zi.compress_type = zipfile.ZIP_DEFLATED
            data = src.read(info.filename)
            if info.filename == "docProps/core.xml":
                fixed = _FIXED.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
                data = _MODIFIED_RE.sub(rb"\g<1>" + fixed + rb"\g<2>", data)
            dst.writestr(zi, data)
    return out.getvalue()


_PROGRAM = '''"""{ds} derivation program, generated from adam_spec.yaml by `adam build`.

Derivations (see adam_spec.xlsx for the full variable list):
{rules}

The derivation logic lives in the tested library module; this program only wires the inputs.
Usage: python {file} SDTM_XPT_DIR adam_spec.yaml OUT_DIR
"""

import sys
from pathlib import Path

from {pkg}.adam.build import derive_all, load_sdtm, write_outputs
from {pkg}.adam.spec import load_spec

if __name__ == "__main__":
    sdtm_dir, spec_file, out_dir = (Path(a) for a in sys.argv[1:4])
    spec = load_spec(spec_file)
    frames = load_sdtm(sdtm_dir)
    write_outputs(derive_all(frames, spec), Path(out_dir), spec, frames)
'''


def program_text(dataset: str) -> str:
    rules = "\n".join(
        f"  {v.name}: {v.derivation}" for v in derive.VARIABLES[dataset] if v.derivation != "Copy"
    )
    pkg = __name__.split(".")[0]
    return _PROGRAM.format(ds=dataset, rules=rules, file=f"{dataset.lower()}.py", pkg=pkg)


def write_outputs(
    frames_out: dict[str, pl.DataFrame],
    out_dir: Path,
    spec: AdamSpec,
    sdtm: SdtmFrames,
    emit_code: bool = True,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    counts: dict[str, int] = {}
    for ds in SUPPORTED:
        df = frames_out[ds]
        labels = derive.LABELS[ds]
        low = ds.lower()
        xpt = write_xpt(
            derive.to_xpt_frame(df), out_dir / f"{low}.xpt", ds, derive.DATASET_LABELS[ds], labels
        )
        keys = ["STUDYID", "USUBJID"] + (["AESEQ"] if ds == "ADAE" else [])
        payload = dataset_json(
            derive.to_json_frame(df), ds, derive.DATASET_LABELS[ds], spec.study, labels, keys
        )
        js = write_dataset_json(out_dir / f"{low}.json", payload)
        files[f"{low}.xpt"] = sha256_file(xpt)
        files[f"{low}.json"] = sha256_file(js)
        counts[ds] = df.height
    xlsx = out_dir / "adam_spec.xlsx"
    xlsx.write_bytes(spec_workbook_bytes(spec))
    files["adam_spec.xlsx"] = sha256_file(xlsx)
    if emit_code:
        for ds in SUPPORTED:
            prog = out_dir / f"{ds.lower()}.py"
            prog.write_text(program_text(ds), encoding="utf-8")
            files[prog.name] = sha256_file(prog)
    adsl, adae = frames_out["ADSL"], frames_out["ADAE"]
    report: dict[str, Any] = {
        "tool": "adam build",
        "study": spec.study,
        "scope": "ADSL and ADAE only (v1); other ADaM datasets are out of scope",
        "records": counts,
        "saffl_y": int((adsl["SAFFL"] == "Y").sum()),
        "ittfl_y": int((adsl["ITTFL"] == "Y").sum()),
        "trtemfl_y": int((adae["TRTEMFL"] == "Y").sum()),
        "adae_partial_start": int(adae["ASTDTF"].is_not_null().sum()),
        "adae_missing_start": int(adae["ASTDT"].is_null().sum()),
        "inputs_sha256": {f.name: sha256_file(f) for f in sdtm.files},
        "outputs_sha256": dict(sorted(files.items())),
    }
    from pharmaskills.util.output import write_json_report

    write_json_report(out_dir / "adam_build_report.json", report)
    return report
