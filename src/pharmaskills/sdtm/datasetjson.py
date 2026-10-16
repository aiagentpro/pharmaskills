# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""CDISC Dataset-JSON v1.1 writer (deterministic: fixed creation time, stable key order)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from pharmaskills._meta import NAME, VERSION

DATASET_JSON_VERSION = "1.1.0"


def _data_type(df: pl.DataFrame, col: str) -> str:
    dtype = df.schema[col]
    if not dtype.is_numeric():
        return "string"
    values = [v for v in df[col].to_list() if v is not None]
    if all(float(v) == int(v) for v in values):
        return "integer"
    return "float"


def dataset_json(
    df: pl.DataFrame,
    name: str,
    label: str,
    studyid: str,
    column_labels: dict[str, str],
    keys: list[str],
    stamp: str = "2000-01-01T00:00:00",
    ct_version: str = "",
) -> dict[str, Any]:
    columns: list[dict[str, Any]] = []
    types = {c: _data_type(df, c) for c in df.columns}
    for c in df.columns:
        entry: dict[str, Any] = {
            "itemOID": f"IT.{name}.{c}",
            "name": c,
            "label": column_labels.get(c, c)[:40],
            "dataType": types[c],
        }
        if types[c] == "string":
            longest = max((len(str(v)) for v in df[c].to_list() if v is not None), default=1)
            entry["length"] = max(1, min(200, longest))
        if c in keys:
            entry["keySequence"] = keys.index(c) + 1
        columns.append(entry)
    rows: list[list[Any]] = []
    for row in df.iter_rows():
        rows.append(
            [
                None if v is None else (int(v) if types[c] == "integer" else v)
                for c, v in zip(df.columns, row, strict=True)
            ]
        )
    return {
        "datasetJSONCreationDateTime": stamp,
        "datasetJSONVersion": DATASET_JSON_VERSION,
        "fileOID": f"{NAME}.{studyid}.{name}",
        "originator": NAME,
        "sourceSystem": {"name": NAME, "version": VERSION},
        "studyOID": studyid,
        "metaDataVersionOID": f"MDV.{studyid}.SDTMIG.3.4"
        + (f".CT.{ct_version}" if ct_version else ""),
        "itemGroupOID": f"IG.{name}",
        "records": df.height,
        "name": name,
        "label": label[:40],
        "columns": columns,
        "rows": rows,
    }


def write_dataset_json(path: Path | str, payload: dict[str, Any]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=1, ensure_ascii=True) + "\n", encoding="ascii")
    return p
