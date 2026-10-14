"""Structure checking of a document against a standard's section list."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pharmaskills.docs.reader import extract_headings
from pharmaskills.standards import Section, Standard

_NUM_PREFIX = re.compile(r"^(?:section\s+|module\s+)?([0-9]+(?:\.[0-9A-Za-z]+)*)[\s.:)-]", re.I)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def heading_number(heading: str) -> str | None:
    m = _NUM_PREFIX.match(heading.strip() + " ")
    return m.group(1) if m else None


def section_present(headings: list[str], section: Section) -> bool:
    """A section is present if a heading carries its number, or matches its title."""
    title = _norm(section.title)
    for h in headings:
        num = heading_number(h)
        if num is not None and num.lower() == section.id.lower():
            return True
        if title and (_norm(h) == title or _norm(h).endswith(title)):
            return True
    return False


@dataclass
class StructureReport:
    standard: str
    present: list[str] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)
    out_of_order: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.missing_required

    def to_dict(self) -> dict[str, Any]:
        return {
            "standard": self.standard,
            "passed": self.passed,
            "present": self.present,
            "missing_required": self.missing_required,
            "missing_optional": self.missing_optional,
            "out_of_order": self.out_of_order,
        }


def check_headings(headings: list[str], standard: Standard) -> StructureReport:
    report = StructureReport(standard=standard.id)
    positions: list[tuple[int, str]] = []
    for sec in standard.sections:
        idx = next(
            (
                i
                for i, h in enumerate(headings)
                if (heading_number(h) or "").lower() == sec.id.lower()
                or _norm(h) == _norm(sec.title)
                or _norm(h).endswith(_norm(sec.title))
            ),
            None,
        )
        if idx is not None:
            report.present.append(sec.id)
            positions.append((idx, sec.id))
        elif sec.required:
            report.missing_required.append(sec.id)
        else:
            report.missing_optional.append(sec.id)
    last = -1
    for idx, sid in positions:
        if idx < last:
            report.out_of_order.append(sid)
        last = max(last, idx)
    return report


def check_document(path: Path | str, standard: Standard) -> StructureReport:
    return check_headings(extract_headings(path), standard)
