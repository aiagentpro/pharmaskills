# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Screening log checks: every record has a PMID, a decision (include or exclude) and a reason."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pharmaskills.lit.prisma import LitInputError

REQUIRED_COLUMNS = ("pmid", "decision", "reason")
DECISIONS = {"include", "exclude"}
_PMID = re.compile(r"^\d{1,9}$")


@dataclass
class ScreeningReport:
    ok: bool
    records: int = 0
    included: int = 0
    excluded: int = 0
    errors: list[str] = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "records": self.records,
            "included": self.included,
            "excluded": self.excluded,
            "errors": self.errors,
            "message": self.message,
        }


def check_screening_log(path: Path) -> ScreeningReport:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise LitInputError(f"cannot read {path}: {exc}") from exc
    rows = list(csv.DictReader(text.splitlines()))
    reader = csv.reader(text.splitlines())
    header = [h.strip().lower() for h in next(reader, [])]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        return ScreeningReport(
            ok=False,
            errors=[f"missing required column(s): {', '.join(missing)}"],
            message="screening log header is incomplete",
        )
    errors: list[str] = []
    seen: set[str] = set()
    inc = exc_n = 0
    for i, raw in enumerate(rows, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        pmid = row.get("pmid", "")
        if not _PMID.match(pmid):
            errors.append(f"line {i}: PMID {pmid!r} is missing or not numeric")
        elif pmid in seen:
            errors.append(f"line {i}: duplicate PMID {pmid}")
        else:
            seen.add(pmid)
        decision = row.get("decision", "").lower()
        if decision not in DECISIONS:
            errors.append(
                f"line {i}: decision {row.get('decision', '')!r} must be include or exclude"
            )
        elif decision == "include":
            inc += 1
        else:
            exc_n += 1
        if not row.get("reason"):
            errors.append(f"line {i}: reason is empty")
    if not rows:
        message = "no records in the screening log (header only)"
    else:
        message = f"{len(rows)} record(s) checked"
    return ScreeningReport(
        ok=not errors,
        records=len(rows),
        included=inc,
        excluded=exc_n,
        errors=errors,
        message=message,
    )
