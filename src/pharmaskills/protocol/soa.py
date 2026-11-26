# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Check a schedule of activities CSV: visits, windows and procedure rows.

Layout (wide): the first column is ``item``; every other column is a visit. Three metadata rows
are required: ``visit_name``, ``nominal_day`` and ``window``. Every other row is a procedure and
holds ``X`` (or any mark) in the visits where it is done.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

META_ROWS = ("visit_name", "nominal_day", "window")
_WINDOW = re.compile(
    r"""^(?:
        (?:\+/-|\+-|±)\s*\d+(?:\.\d+)?\s*(?:d|day|days|h|hr|hours|w|wk|weeks)?     # +/-3 d
      | [+-]?\d+\s*(?:to|-)\s*[+-]?\d+\s*(?:d|day|days|h|hr|hours|w|wk|weeks)?      # -28 to -1 d
      | [+-]\d+\s*(?:d|day|days|h|hr|hours|w|wk|weeks)?                             # +7 d
      | n/?a|none|0\s*(?:d|day|days)?                                               # anchor visit
    )$""",
    re.I | re.X,
)


class SoaInputError(ValueError):
    """The SoA file cannot be read."""


def valid_window(text: str) -> bool:
    return bool(_WINDOW.match(text.strip()))


def check_soa(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    try:
        with p.open(newline="", encoding="utf-8") as fh:
            rows = [r for r in csv.reader(fh) if any(c.strip() for c in r)]
    except OSError as exc:
        raise SoaInputError(f"cannot read {p}: {exc}") from exc
    errors: list[str] = []
    warnings: list[str] = []
    if len(rows) < 2 or len(rows[0]) < 2:
        raise SoaInputError("SoA needs a header row of visit ids and at least one data row")
    header = [c.strip() for c in rows[0]]
    if header[0].lower() != "item":
        errors.append(f"first header cell is {header[0]!r}; expected 'item'")
    visit_ids = header[1:]
    seen: set[str] = set()
    for v in visit_ids:
        if not v:
            errors.append("a visit column has an empty visit id")
        elif v in seen:
            errors.append(f"duplicate visit id {v!r}")
        seen.add(v)
    meta: dict[str, list[str]] = {}
    procedures: list[tuple[str, list[str]]] = []
    for r in rows[1:]:
        cells = [c.strip() for c in r] + [""] * (len(header) - len(r))
        key = cells[0].lower().replace(" ", "_")
        if key in META_ROWS:
            meta[key] = cells[1:]
        else:
            procedures.append((cells[0], cells[1:]))
    for m in META_ROWS:
        if m not in meta:
            errors.append(f"required row {m!r} is missing")
    windows = meta.get("window", [])
    for vid, w in zip(visit_ids, windows, strict=False):
        if not w:
            errors.append(f"visit {vid}: window is empty")
        elif not valid_window(w):
            errors.append(f"visit {vid}: window {w!r} is not a recognised format")
    days = meta.get("nominal_day", [])
    parsed: list[int] = []
    for vid, d in zip(visit_ids, days, strict=False):
        try:
            parsed.append(int(d))
        except ValueError:
            errors.append(f"visit {vid}: nominal_day {d!r} is not an integer")
    if parsed and parsed != sorted(parsed):
        warnings.append("nominal_day values are not in ascending order")
    if not procedures:
        errors.append("no procedure rows found")
    for name, marks in procedures:
        if not name:
            errors.append("a procedure row has no name")
        elif not any(marks):
            warnings.append(f"procedure {name!r} is not scheduled at any visit")
    for i, vid in enumerate(visit_ids):
        if procedures and not any(marks[i] for _, marks in procedures if i < len(marks)):
            warnings.append(f"visit {vid} has no procedures")
    return {
        "file": p.name,
        "visits": len(visit_ids),
        "visit_ids": visit_ids,
        "procedures": len(procedures),
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
    }
