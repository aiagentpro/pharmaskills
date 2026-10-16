# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic detection of personal identifiers in documents and data files.

Only the TYPE, the file and the line of each finding are reported, never the matched value.
Patterns are deliberately conservative: a pattern that needs a cue word (DOB, MRN, Name:) only
fires next to that cue, and number patterns are validated (NHS checksum, SSN area rules) before
being reported.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pharmaskills.docs.reader import read_text

RECOMMENDATION = (
    "Personal identifiers were detected. De-identify or pseudonymise the content (remove or "
    "replace names, contact details, addresses, dates of birth and record numbers) before "
    "sharing or using it with any external service."
)

_DATE = (
    r"(?:\d{1,4}[-/. ]\d{1,2}[-/. ]\d{1,4}|\d{1,2}[ -](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|"
    r"Nov|Dec)[a-z]*[ -,]*\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
    r"\.? \d{1,2},? \d{4})"
)
_STREET = (
    r"(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd|Way|Court|Ct|Place|Pl|"
    r"Close|Crescent|Terrace)"
)
_NOT_NAMES = {
    "placebo", "study", "drug", "investigator", "sponsor", "patient", "subject", "participant",
    "treatment", "active", "control", "site", "the", "of", "and", "protocol", "report", "table",
    "number", "unknown", "not", "none", "yes", "no",
}  # fmt: skip

PATTERNS: dict[str, re.Pattern[str]] = {
    "ssn": re.compile(r"(?<![\d-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\d-])"),
    "nhs_number": re.compile(r"(?<![\d-])\d{3}[ -]\d{3}[ -]\d{4}(?![\d-])|(?<!\d)\d{10}(?!\d)"),
    "phone": re.compile(
        r"(?<![\d-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)\s?\d{3}[ .-]\d{4}|\d{3}[ .-]\d{3}[ .-]\d{4}"
        r"|0\d{2,4} \d{3,4} \d{3,4})(?![\d-])|\+\d{1,3}[ .-]\d{2,4}(?:[ .-]\d{2,4}){2,3}"
    ),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    "street_address": re.compile(rf"\b\d{{1,5}}\s+(?:[A-Z][a-z]+\s+){{1,3}}{_STREET}\b\.?"),
    "date_of_birth": re.compile(
        rf"(?:\bDOB|\bD\.O\.B\.?|date of birth|birth ?date|\bborn(?: on)?)\W{{0,4}}{_DATE}", re.I
    ),
    "mrn": re.compile(
        r"\b(?:MRN|medical record (?:number|no\.?)|hospital (?:number|no\.?)|"
        r"patient (?:id|number))\s*[:#]?\s*(?=[A-Z0-9-]*\d)[A-Z0-9-]{5,}",
        re.I,
    ),
    "name_cue": re.compile(
        r"\b(?:Patient|Participant|Subject|Name|Full name|Patient name)\s*:\s*"
        r"[A-Z][a-z]{1,}(?:[ '-][A-Z][a-z]{1,})+"
        r"|\b(?:Mr|Mrs|Ms|Miss|Dr)\.?\s+[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?"
    ),
}
SCANNED_SUFFIXES = {
    ".docx", ".md", ".markdown", ".txt", ".csv", ".json", ".yaml", ".yml", ".xml", ".html", ".tsv",
    ".rtf", "",
}  # fmt: skip


def _nhs_valid(digits: str) -> bool:
    d = [int(c) for c in digits]
    if len(d) != 10:
        return False
    total = sum(v * w for v, w in zip(d[:9], range(10, 1, -1), strict=True))
    check = 11 - (total % 11)
    check = 0 if check == 11 else check
    return check != 10 and check == d[9]


def _valid_name(match: str) -> bool:
    words = re.findall(r"[A-Za-z][A-Za-z'-]+", match)
    tail = [w for w in words[1:] if w.lower().rstrip(".") not in {"mr", "mrs", "ms", "dr", "miss"}]
    return bool(tail) and not any(w.lower() in _NOT_NAMES for w in tail)


_Validator = Callable[[str], bool]
_VALIDATORS: dict[str, _Validator] = {
    "nhs_number": lambda m: _nhs_valid(re.sub(r"\D", "", m)),
    "name_cue": _valid_name,
}


@dataclass(frozen=True)
class Finding:
    type: str
    file: str
    line: int

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "file": self.file, "line": self.line}


@dataclass
class PiiReport:
    target: str
    findings: list[Finding] = field(default_factory=list)
    files_scanned: int = 0
    files_skipped: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.findings

    def counts(self) -> dict[str, int]:
        return dict(sorted(Counter(f.type for f in self.findings).items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "passed": self.passed,
            "files_scanned": self.files_scanned,
            "files_skipped": self.files_skipped,
            "counts_by_type": self.counts(),
            "total_findings": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
            "recommendation": RECOMMENDATION if self.findings else "",
            "note": "Matched values are never reported; use file and line to locate them.",
        }


def scan_text(text: str, file: str = "") -> list[Finding]:
    found: list[Finding] = []
    for ln, line in enumerate(text.splitlines(), start=1):
        claimed: list[tuple[int, int]] = []
        for kind in ("ssn", "nhs_number", "email", "date_of_birth", "mrn", "street_address",
                     "name_cue", "phone"):  # fmt: skip
            for m in PATTERNS[kind].finditer(line):
                if any(a < m.end() and m.start() < b for a, b in claimed):
                    continue
                check = _VALIDATORS.get(kind)
                if check is not None and not check(m.group(0)):
                    continue
                claimed.append(m.span())
                found.append(Finding(kind, file, ln))
    return found


def _iter_files(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root
        return
    for p in sorted(root.rglob("*")):
        if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts):
            yield p


def detect_pii(path: Path | str) -> PiiReport:
    root = Path(path)
    if not root.exists():
        raise FileNotFoundError(f"path not found: {root}")
    report = PiiReport(target=str(root))
    for f in _iter_files(root):
        rel = f.name if root.is_file() else f.relative_to(root).as_posix()
        if f.suffix.lower() not in SCANNED_SUFFIXES:
            report.files_skipped.append(rel)
            continue
        try:
            text = (
                f.read_text(encoding="utf-8", errors="replace")
                if f.suffix.lower() == ".rtf"
                else read_text(f)
            )
        except Exception:  # noqa: BLE001 - unreadable file is reported as skipped
            report.files_skipped.append(rel)
            continue
        report.files_scanned += 1
        report.findings += scan_text(text, rel)
    return report
