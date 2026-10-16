# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic profiling of raw EDC files (pipeline step 1)."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import polars as pl

from pharmaskills.sdtm import dates

CANDIDATE_DATE_FORMATS = [
    "%Y-%m-%d",
    "%d-%b-%Y",
    "%d%b%Y",
    "%d-%B-%Y",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d.%m.%Y",
    "%d-%m-%Y",
    "%b %d, %Y",
    "%d %b %Y",
    "%Y/%m/%d",
    "%Y-%m",
    "%Y",
]
SAMPLE_CAP = 20
_SUBJ_NAME = re.compile(r"(^|_)(subj|subject|patient|pt|usubjid|subjid|subjectid)($|_|id)", re.I)
_VISIT_NAME = re.compile(r"visit|vis_|timepoint|tpt", re.I)
_NUM = re.compile(r"^[+-]?\d+(\.\d+)?$")


def _infer_type(values: list[str]) -> str:
    if not values:
        return "empty"
    if all(_NUM.match(v) for v in values):
        return "integer" if all("." not in v for v in values) else "number"
    return "string"


def detect_date_formats(values: list[str]) -> dict[str, Any]:
    """Count which candidate formats fit each value, including partial dates."""
    counts: Counter[str] = Counter()
    unparsed: list[str] = []
    partial = 0
    for v in values:
        matched = False
        for fmt in CANDIDATE_DATE_FORMATS:
            parts = dates.parse_with_format(v, fmt)
            if parts is not None and dates.to_iso(*parts) is not None:
                counts[fmt] += 1
                matched = True
                y, m, d = parts
                if m is None or d is None:
                    partial += 1
                break
        if not matched:
            # unknown-day or unknown-month textual partials such as UN-MAR-2026, UNK-UNK-2026
            for fmt in ("%d-%b-%Y", "%d-%m-%Y"):
                parts = dates.parse_with_format(v, fmt)
                if parts is not None and dates.to_iso(*parts) is not None:
                    counts[fmt + " (partial)"] += 1
                    partial += 1
                    matched = True
                    break
        if not matched and len(unparsed) < SAMPLE_CAP:
            unparsed.append(v)
    total = len(values)
    fitted = sum(counts.values())
    return {
        "formats": dict(counts.most_common()),
        "partial_dates": partial,
        "unparsed": total - fitted,
        "unparsed_samples": unparsed,
        "looks_like_date": total > 0 and fitted / total >= 0.5,
    }


def profile_frame(name: str, df: pl.DataFrame) -> dict[str, Any]:
    columns: list[dict[str, Any]] = []
    rows = df.height
    for c in df.columns:
        if c.startswith("__"):
            continue
        series = df[c].to_list()
        non_null = [str(v) for v in series if v is not None]
        distinct = sorted(set(non_null))
        entry: dict[str, Any] = {
            "name": c,
            "inferred_type": _infer_type(non_null),
            "null_rate": round(1 - len(non_null) / rows, 4) if rows else 0.0,
            "distinct": len(distinct),
            "samples": distinct[:SAMPLE_CAP],
        }
        if entry["inferred_type"] == "string" and non_null:
            fmt = detect_date_formats(non_null[:5000])
            if fmt["looks_like_date"]:
                entry["inferred_type"] = "date"
                entry["date_formats"] = fmt
        columns.append(entry)
    subject_keys = [
        c["name"]
        for c in columns
        if _SUBJ_NAME.search(c["name"]) and c["null_rate"] < 0.5 and c["distinct"] >= 1
    ]
    visit_keys = [c["name"] for c in columns if _VISIT_NAME.search(c["name"])]
    return {
        "file": name,
        "rows": rows,
        "columns": columns,
        "candidate_subject_keys": subject_keys,
        "candidate_visit_keys": visit_keys,
        "shape": "wide"
        if sum(c["inferred_type"] in ("number", "integer") for c in columns) >= 4
        else "long-or-flat",
    }


def profile_raw(raw: dict[str, pl.DataFrame]) -> dict[str, Any]:
    return {"files": {k: profile_frame(k, v) for k, v in sorted(raw.items())}}
