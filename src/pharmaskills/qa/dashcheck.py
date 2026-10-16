# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Dash check: no em dashes or en dashes anywhere in the repository (PRD s0 rule 9)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

EM_DASH = chr(0x2014)
EN_DASH = chr(0x2013)
DASHES = (EM_DASH, EN_DASH)

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "_bmad",
    ".claude",
    ".agents",
    ".history",
    "site",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".idea",
    ".vscode",
}
TEXT_SUFFIXES = {
    ".md",
    ".txt",
    ".py",
    ".yaml",
    ".yml",
    ".toml",
    ".json",
    ".csv",
    ".cfg",
    ".ini",
    ".html",
    ".xml",
    ".tape",
    ".sh",
    ".rst",
    "",
}
# Third-party licence text legitimately contains typographic dashes in some copies.
EXCLUDED_FILES = {"LICENSE"}


@dataclass(frozen=True)
class DashHit:
    path: Path
    line: int
    char: str


def find_dashes(path: Path) -> list[DashHit]:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    hits: list[DashHit] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for ch in DASHES:
            if ch in line:
                hits.append(DashHit(path, number, ch))
    return hits


def iter_text_files(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in path.relative_to(root).parts[:-1]):
            continue
        if path.name in EXCLUDED_FILES:
            continue
        if path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def scan(root: Path, paths: Iterable[Path] | None = None) -> list[DashHit]:
    hits: list[DashHit] = []
    for path in paths if paths is not None else iter_text_files(root):
        hits.extend(find_dashes(path))
    return hits
