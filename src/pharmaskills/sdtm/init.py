# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Draft ``study.yaml`` from a protocol DOCX (structured tables) and the raw files (step 0)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import polars as pl
import yaml

from pharmaskills.sdtm.readers import load_raw_dir
from pharmaskills.sdtm.spec import StudyConfig

_ARM_COL = re.compile(r"(arm|trt_?grp|treatment|armcd)", re.I)
_TITLE = re.compile(r"^protocol\s+([A-Za-z0-9._-]+)\s*:\s*(.+)$", re.I)


def _tables(docx_path: Path) -> list[list[list[str]]]:
    from docx import Document

    doc = Document(str(docx_path))
    return [[[c.text.strip() for c in row.cells] for row in t.rows] for t in doc.tables]


def _title(docx_path: Path) -> tuple[str, str]:
    from docx import Document

    for p in Document(str(docx_path)).paragraphs:
        m = _TITLE.match(p.text.strip())
        if m:
            return m.group(1), m.group(2).strip()
    return "", ""


def draft_study(
    root: Path, protocol: Path | None = None, studyid: str | None = None
) -> tuple[dict[str, Any], list[str]]:
    """Return (study dict, items the user must confirm)."""
    confirm: list[str] = []
    data: dict[str, Any] = {
        "studyid": studyid or root.name.upper(),
        "raw_dir": "raw",
        "dictionaries": {},
        "arms": [],
        "visits": [],
        "epochs": [],
        "trial_summary": [],
    }
    if protocol is not None and protocol.exists():
        pid, title = _title(protocol)
        if pid and not studyid:
            data["studyid"] = pid
        if title:
            data["title"] = title
        for table in _tables(protocol):
            header = [h.lower() for h in table[0]] if table else []
            body = table[1:]
            if header[:2] == ["arm code", "arm name"]:
                data["arms"] = [{"armcd": r[0], "arm": r[1]} for r in body if r[0]]
            elif header[:3] == ["epoch", "start day", "end day"]:
                data["epochs"] = [
                    {
                        "name": r[0],
                        "start_day": int(r[1]) if r[1] else None,
                        "end_day": int(r[2]) if r[2] else None,
                    }
                    for r in body
                    if r[0]
                ]
            elif header[:3] == ["parameter code", "parameter", "value"]:
                data["trial_summary"] = [
                    {"tsparmcd": r[0], "tsparm": r[1], "tsval": r[2]} for r in body if r[0]
                ]
            elif header[:2] == ["visit", "visit number"]:
                data["visits"] = [
                    {
                        "name": r[0].upper(),
                        "visitnum": float(r[1]),
                        "day": int(r[2]) if r[2].lstrip("-").isdigit() else None,
                    }
                    for r in body
                    if r[0]
                ]
    else:
        confirm.append("no protocol supplied: arms, epochs, visits and TS are empty")
    raw_dir = root / "raw"
    if raw_dir.is_dir() and not data["arms"]:
        raw = load_raw_dir(raw_dir)
        for name, df in raw.items():
            col = next(
                (c for c in df.columns if _ARM_COL.search(c) and not c.startswith("__")), None
            )
            if col and "rand" in name.lower():
                arms = sorted({str(v) for v in df[col].to_list() if v is not None})
                data["arms"] = [{"armcd": f"ARM{i}", "arm": a} for i, a in enumerate(arms, 1)]
                confirm.append(f"arms inferred from {name}.{col}; set ARMCD values")
    dict_dir = root / "dictionaries"
    if dict_dir.is_dir():
        for p in sorted(dict_dir.glob("*.csv")):
            data["dictionaries"][p.stem] = f"dictionaries/{p.name}"
    if not data["epochs"]:
        confirm.append("epochs not found: add them to study.yaml for EPOCH derivation")
    if not data["trial_summary"]:
        confirm.append("trial summary not found: TS cannot be built without it")
    confirm.append("confirm STUDYID, reference start rule and visit windows")
    return data, confirm


def write_study_yaml(root: Path, data: dict[str, Any]) -> Path:
    StudyConfig.model_validate(data)
    path = root / "study.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False, width=100, allow_unicode=True))
    return path


def raw_frames(root: Path) -> dict[str, pl.DataFrame]:
    return load_raw_dir(root / "raw")
