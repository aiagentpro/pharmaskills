# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Read text and headings from markdown, text, JSON, CSV and DOCX files."""

from __future__ import annotations

import re
from pathlib import Path

_MD_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".json", ".csv", ".yaml", ".yml", ".xml", ".html"}


class UnsupportedDocument(ValueError):
    pass


def read_text(path: Path | str) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".docx":
        return "\n".join(_docx_paragraphs(p))
    if suffix in _TEXT_SUFFIXES or suffix == "":
        return p.read_text(encoding="utf-8", errors="replace")
    raise UnsupportedDocument(f"cannot read {p.name}: unsupported type {suffix!r}")


def _docx_paragraphs(path: Path) -> list[str]:
    from docx import Document

    doc = Document(str(path))
    parts: list[str] = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    for section in doc.sections:
        parts.extend(p.text for p in section.header.paragraphs)
        parts.extend(p.text for p in section.footer.paragraphs)
    return parts


def extract_headings(path: Path | str) -> list[str]:
    """Return heading texts in document order (markdown ``#`` or DOCX heading styles)."""
    p = Path(path)
    if p.suffix.lower() == ".docx":
        from docx import Document

        doc = Document(str(p))
        out: list[str] = []
        for para in doc.paragraphs:
            style = (para.style.name if para.style is not None else "") or ""
            if style.lower().startswith(("heading", "title")) and para.text.strip():
                out.append(para.text.strip())
        return out
    headings: list[str] = []
    for line in read_text(p).splitlines():
        m = _MD_HEADING.match(line)
        if m:
            headings.append(m.group(2).strip())
    return headings


def docx_table_header_rows(path: Path | str) -> list[bool]:
    """For each table: whether its first row is marked as a header row (accessibility)."""
    from docx import Document
    from docx.oxml.ns import qn

    doc = Document(str(path))
    flags: list[bool] = []
    for table in doc.tables:
        first = table.rows[0]._tr if table.rows else None
        trpr = first.find(qn("w:trPr")) if first is not None else None
        flags.append(trpr is not None and trpr.find(qn("w:tblHeader")) is not None)
    return flags
