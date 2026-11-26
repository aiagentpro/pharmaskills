# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Structure checks of DOCX, Markdown and plain-text documents against a standard."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pharmaskills.docs.reader import UnsupportedDocument, extract_headings, read_text
from pharmaskills.docs.structure import StructureReport, check_headings, heading_number
from pharmaskills.standards import Standard, load_standard

SUPPORTED_SUFFIXES = {".docx", ".md", ".markdown", ".txt", ""}
_MAX_HEADING_CHARS = 110


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def plain_text_headings(text: str, standard: Standard | None = None) -> list[str]:
    """Heuristic headings of a plain-text document.

    A line is a heading when it is short, does not end like a sentence and either starts with a
    section number, is written in capitals, or equals a section title of ``standard``.
    """
    titles = {_norm(s.title) for s in standard.sections} if standard else set()
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or len(line) > _MAX_HEADING_CHARS or line[-1] in ".,;:":
            continue
        letters = [c for c in line if c.isalpha()]
        if not letters:
            continue
        numbered = heading_number(line) is not None and not re.fullmatch(r"[\d.\s]+", line)
        shouting = len(letters) >= 4 and line.upper() == line
        if numbered or shouting or _norm(line) in titles:
            out.append(line)
    return out


def document_headings(path: Path | str, standard: Standard | None = None) -> list[str]:
    """Headings of a DOCX, Markdown or text file; falls back to plain-text heuristics."""
    p = Path(path)
    if p.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise UnsupportedDocument(
            f"cannot check {p.name}: unsupported type {p.suffix!r} (use DOCX, Markdown or text)"
        )
    headings = extract_headings(p)
    if headings or p.suffix.lower() == ".docx":
        return headings
    return plain_text_headings(read_text(p), standard)


def check_structure(path: Path | str, standard_id: str) -> tuple[StructureReport, Standard]:
    standard = load_standard(standard_id)
    report = check_headings(document_headings(path, standard), standard)
    return report, standard


def structure_payload(
    report: StructureReport, standard: Standard, document: str, n_headings: int | None = None
) -> dict[str, Any]:
    """JSON payload with citations for every missing section."""
    by_id = standard.by_id()

    def describe(ids: list[str]) -> list[dict[str, str]]:
        return [
            {
                "id": i,
                "title": by_id[i].title,
                "citation": standard.effective_citation(by_id[i]),
            }
            for i in ids
        ]

    data = report.to_dict()
    data["document"] = document
    data["standard_title"] = standard.title
    data["source_url"] = standard.source_url
    data["missing_required_detail"] = describe(report.missing_required)
    data["missing_optional_detail"] = describe(report.missing_optional)
    data["out_of_order_detail"] = describe(report.out_of_order)
    if n_headings is not None:
        data["headings_found"] = n_headings
    return data
