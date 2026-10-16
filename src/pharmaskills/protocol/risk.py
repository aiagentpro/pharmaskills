# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Risk register completeness check for risk-based quality management (ICH E6(R3), E8(R1)).

Register columns (CSV, header row required): ``risk_id``, ``ctq_factor``, ``description``,
``likelihood``, ``impact``, ``detectability``, ``mitigation``; optional ``kri``, ``qtl``,
``primary_endpoint`` (yes or no), ``owner``. Ratings are low, medium, high or an integer 1 to 5.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = (
    "risk_id",
    "ctq_factor",
    "description",
    "likelihood",
    "impact",
    "detectability",
    "mitigation",
)
RATING_COLUMNS = ("likelihood", "impact", "detectability")
_RATING_WORDS = {"low", "medium", "moderate", "high"}
_PLACEHOLDER = re.compile(r"\[DATA NEEDED|\bTBD\b|\bTBC\b|^\W*$", re.I)
_YES = {"yes", "y", "true", "1"}
CITATION = "ICH E6(R3) quality management; ICH E8(R1) section 3 (quality by design)"


class RiskInputError(ValueError):
    """The register file is missing, unreadable or has no header."""


def _valid_rating(value: str) -> bool:
    v = value.strip().lower()
    return v in _RATING_WORDS or (v.isdigit() and 1 <= int(v) <= 5)


def _missing(value: str | None) -> bool:
    return value is None or bool(_PLACEHOLDER.search(value.strip()))


def check_risk_register(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise RiskInputError(f"file not found: {p}")
    try:
        with p.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            fields = [f.strip() for f in (reader.fieldnames or [])]
            rows = [{(k or "").strip(): (v or "") for k, v in r.items()} for r in reader]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise RiskInputError(f"cannot read {p}: {exc}") from exc
    if not fields:
        raise RiskInputError(f"{p} has no header row")
    errors: list[str] = []
    warnings: list[str] = []
    absent = [c for c in REQUIRED_COLUMNS if c not in fields]
    if absent:
        errors.append(f"missing columns: {', '.join(absent)}")
    if not rows:
        errors.append("register is empty: at least one risk is required")
    seen: set[str] = set()
    qtl_rows = 0
    primary_rows = 0
    primary_without_qtl: list[str] = []
    for n, row in enumerate(rows, start=2):
        rid = row.get("risk_id", "").strip() or f"row {n}"
        if rid in seen:
            errors.append(f"{rid}: duplicate risk_id")
        seen.add(rid)
        for col in REQUIRED_COLUMNS:
            if col in fields and _missing(row.get(col)):
                errors.append(f"{rid}: {col} is empty or a placeholder")
        for col in RATING_COLUMNS:
            val = row.get(col, "")
            if col in fields and not _missing(val) and not _valid_rating(val):
                errors.append(f"{rid}: {col} {val.strip()!r} is not low, medium, high or 1 to 5")
        has_qtl = not _missing(row.get("qtl"))
        qtl_rows += int(has_qtl)
        if row.get("primary_endpoint", "").strip().lower() in _YES:
            primary_rows += 1
            if not has_qtl:
                primary_without_qtl.append(rid)
        if _missing(row.get("kri")) and has_qtl:
            warnings.append(f"{rid}: QTL defined without a key risk indicator")
    if rows and primary_rows == 0:
        errors.append(
            "no risk is marked primary_endpoint=yes: QTLs for primary endpoint data cannot be "
            "verified"
        )
    for rid in primary_without_qtl:
        errors.append(f"{rid}: primary endpoint risk has no QTL")
    if rows and qtl_rows == 0:
        errors.append("no quality tolerance limit (qtl) is defined in the register")
    return {
        "document": p.name,
        "risks": len(rows),
        "with_qtl": qtl_rows,
        "primary_endpoint_risks": primary_rows,
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
        "citation": CITATION,
    }
