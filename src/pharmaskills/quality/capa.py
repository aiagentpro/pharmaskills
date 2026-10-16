# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""CAPA and deviation investigation completeness check (ICH Q9(R1), Q10; EU GMP)."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

ROOT_CAUSE_METHODS: dict[str, tuple[str, ...]] = {
    "5 whys": ("5 whys", "five whys", "5-whys", "5why", "5 why"),
    "ishikawa": ("ishikawa", "fishbone", "fish-bone", "cause and effect diagram"),
    "fault tree": ("fault tree", "fault-tree"),
    "fmea": ("fmea", "failure mode and effects", "failure modes and effects"),
}
CAPA_COLUMNS = ("capa_id", "action", "type", "owner", "due_date", "effectiveness_check")
REQUIRED_ROW_FIELDS = ("action", "owner", "due_date", "effectiveness_check")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_PLACEHOLDER = re.compile(r"^\[[A-Z][A-Z _-]*:.*\]$")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class QualityInputError(ValueError):
    """Raised when an input file is unreadable or not in the expected shape."""


@dataclass
class CapaReport:
    methods_found: list[str] = field(default_factory=list)
    product_impact: bool = False
    timeline: bool = False
    capa_rows: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "methods_found": self.methods_found,
            "product_impact_present": self.product_impact,
            "timeline_present": self.timeline,
            "capa_rows": self.capa_rows,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise QualityInputError(f"cannot read {path}: {exc}") from exc


def _sections(text: str) -> list[tuple[str, str]]:
    """Return (heading, body) pairs; text before the first heading has an empty heading."""
    out: list[tuple[str, list[str]]] = [("", [])]
    for line in text.splitlines():
        m = _HEADING.match(line)
        if m:
            out.append((m.group(1), []))
        else:
            out[-1][1].append(line)
    return [(h, "\n".join(b).strip()) for h, b in out]


def find_methods(text: str) -> list[str]:
    low = text.lower()
    return [name for name, keys in ROOT_CAUSE_METHODS.items() if any(k in low for k in keys)]


def _section_present(sections: list[tuple[str, str]], keys: tuple[str, ...]) -> bool:
    return any(h and any(k in h.lower() for k in keys) and body for h, body in sections)


def is_placeholder(value: str) -> bool:
    return bool(_PLACEHOLDER.match(value.strip()))


def _valid_date(value: str) -> bool:
    if not _ISO.match(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def check_investigation(text: str, report: CapaReport) -> None:
    report.methods_found = find_methods(text)
    if not report.methods_found:
        report.errors.append(
            "no documented root-cause method named; use one of: " + ", ".join(ROOT_CAUSE_METHODS)
        )
    sections = _sections(text)
    report.product_impact = _section_present(sections, ("product impact", "impact assessment"))
    if not report.product_impact:
        report.errors.append("product impact assessment section is missing or empty")
    report.timeline = _section_present(sections, ("timeline", "chronology"))
    if not report.timeline:
        report.errors.append("timeline section is missing or empty")


def check_capa_rows(path: Path, report: CapaReport) -> None:
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            header = [h.strip() for h in (reader.fieldnames or [])]
            rows = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in reader]
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        raise QualityInputError(f"cannot read {path}: {exc}") from exc
    missing = [c for c in REQUIRED_ROW_FIELDS if c not in header]
    if missing:
        report.errors.append(f"capa.csv is missing column(s): {', '.join(missing)}")
        return
    report.capa_rows = len(rows)
    if not rows:
        report.errors.append("capa.csv has no CAPA rows")
    for n, row in enumerate(rows, start=2):
        label = row.get("capa_id") or f"row {n}"
        for fld in REQUIRED_ROW_FIELDS:
            if not row.get(fld):
                report.errors.append(f"{label}: {fld} is empty")
        action = row.get("action", "")
        if action and is_placeholder(action):
            report.errors.append(f"{label}: action is only a placeholder")
        due = row.get("due_date", "")
        if due and not (_valid_date(due) or is_placeholder(due)):
            report.errors.append(f"{label}: due_date {due!r} is not YYYY-MM-DD or a placeholder")
        owner = row.get("owner", "")
        if owner and is_placeholder(owner):
            report.warnings.append(f"{label}: owner is a placeholder; assign a named role")
        if due and is_placeholder(due):
            report.warnings.append(f"{label}: due_date is a placeholder; set a date")


def check_capa(investigation: Path, capa_csv: Path) -> CapaReport:
    report = CapaReport()
    check_investigation(_read(investigation), report)
    check_capa_rows(capa_csv, report)
    return report
