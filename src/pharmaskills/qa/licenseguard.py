# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Licence guards: dictionary lookalikes and the dependency licence allow-list (PRD s13)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from pharmaskills.qa.dashcheck import EXCLUDED_DIRS

PSK_DICT_MARKER = "PSK-DICT"
# YAML is configuration and documentation, not a dictionary export format
DATA_SUFFIXES = {".csv", ".tsv", ".asc", ".txt", ".json", ".xml", ".dat"}
NAME_PATTERN = re.compile(r"meddra|whodrug|who[-_ ]?dd|snomed|umls|mdhier|llt\.asc|pt\.asc", re.I)
HEADER_TOKENS = (
    "llt_code",
    "llt_name",
    "pt_code",
    "pt_name",
    "soc_code",
    "soc_name",
    "hlt_code",
    "hlgt_code",
    "meddra",
    "whodrug",
    "drug_record_number",
    "medicinalprod_id",
    "atc_code",
    "snomed_ct",
    "conceptid",
    "cui",
)
# Build-time tools pulled in transitively by cdisc-rules-engine to build its own binaries.
# They are never imported at runtime (asserted by tests); see docs/DECISIONS.md D17.
BUILD_ONLY_EXCEPTIONS = frozenset({"pyinstaller", "pyinstaller-hooks-contrib"})

ALLOWED_LICENSE_TOKENS = (
    "mit",
    "bsd",
    "apache",
    "psf",
    "python software foundation",
    "lgpl",
    "mpl",
    "isc",
    "hpnd",
    "unlicense",
    "public domain",
)


@dataclass(frozen=True)
class GuardIssue:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


def _head(path: Path, lines: int = 5) -> str:
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            return "".join(next(fh, "") for _ in range(lines))
    except OSError:
        return ""


def is_dictionary_like(path: Path) -> bool:
    if NAME_PATTERN.search(path.name):
        return True
    head = _head(path, 3).lower()
    hits = sum(1 for tok in HEADER_TOKENS if tok in head)
    return hits >= 2


def scan_dictionaries(root: Path, paths: Iterable[Path] | None = None) -> list[GuardIssue]:
    """Flag dictionary-like data files that lack the PSK-DICT header."""
    issues: list[GuardIssue] = []
    candidates = paths if paths is not None else sorted(root.rglob("*"))
    for path in candidates:
        if not path.is_file() or path.suffix.lower() not in DATA_SUFFIXES:
            continue
        rel = path.relative_to(root) if path.is_relative_to(root) else path
        if any(part in EXCLUDED_DIRS for part in rel.parts[:-1]):
            continue
        if not is_dictionary_like(path):
            continue
        if PSK_DICT_MARKER not in _head(path):
            issues.append(
                GuardIssue(
                    str(rel),
                    "dictionary-like file without the PSK-DICT header "
                    "(licensed dictionaries must never be committed)",
                )
            )
    return issues


def _short(text: str) -> str:
    """Some distributions paste whole licence files into the License field; keep the first line."""
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    return first[:120]


def _license_of(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    parts = [
        _short((meta.get_all("License-Expression") or [""])[0]),
        _short((meta.get_all("License") or [""])[0]),
    ]
    parts += [c for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    parts = [p for p in parts if p and p.upper() != "UNKNOWN"]
    if not parts:
        parts = [_license_file_head(dist)]
    return " | ".join(p for p in parts if p).lower()


def _license_file_head(dist: metadata.Distribution) -> str:
    """Fall back to the first line of a bundled LICENSE or COPYING file."""
    for f in dist.files or []:
        if re.match(r"(licen[cs]e|copying)", f.name, re.I):
            try:
                return _short(Path(str(f.locate())).read_text(errors="replace"))
            except OSError:
                continue
    return ""


def license_allowed(text: str) -> bool:
    low = text.lower()
    if not low:
        return False
    if re.search(r"\bgpl\b|\bagpl\b|\bgnu general public", low) and "lgpl" not in low:
        return False
    return any(tok in low for tok in ALLOWED_LICENSE_TOKENS)


def check_dependency_licenses(roots: Iterable[str], skip: Iterable[str] = ()) -> list[GuardIssue]:
    """Walk installed distributions reachable from ``roots`` and flag disallowed licences."""
    seen: set[str] = set()
    stack = [r.lower().replace("_", "-") for r in roots]
    skipped = {s.lower().replace("_", "-") for s in skip} | BUILD_ONLY_EXCEPTIONS
    issues: list[GuardIssue] = []
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.add(name)
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        for req in dist.requires or []:
            if "extra ==" in req:
                continue
            dep = re.split(r"[ ;<>=!~\[(]", req.strip(), maxsplit=1)[0]
            if dep:
                stack.append(dep.lower().replace("_", "-"))
        if name in skipped:
            continue
        lic = _license_of(dist)
        if not license_allowed(lic):
            issues.append(GuardIssue(name, f"licence not on allow-list: {lic or 'unknown'}"))
    return issues
