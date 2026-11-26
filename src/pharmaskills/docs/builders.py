# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Build DOCX (with Markdown alongside) from Markdown or simple blocks.

The DOCX has real heading styles, a title page, the draft banner in the header and as the first
paragraph, a provenance block, and table header rows marked ``w:tblHeader`` (accessibility). It is
saved with ``save_docx_deterministic`` so identical input gives byte-identical files.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from pharmaskills.banners import (
    PROVENANCE_HEADING,
    Provenance,
    banner_text,
    has_banner,
    inject_markdown,
)
from pharmaskills.docs.docx_util import save_docx_deterministic
from pharmaskills.history import archive_existing, safe_write_text

Block = dict[str, Any]
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^[-*]\s+(.*)$")
_NUMBERED = re.compile(r"^\d+[.)]\s+(.*)$")


def blocks_to_markdown(blocks: Sequence[Block]) -> str:
    """Render blocks to Markdown. Types: heading(level,text), paragraph(text), bullets(items),
    numbered(items), table(header, rows)."""
    out: list[str] = []
    for b in blocks:
        kind = b.get("type")
        if kind == "heading":
            out.append("#" * max(1, min(int(b.get("level", 1)), 6)) + " " + str(b["text"]))
        elif kind == "paragraph":
            out.append(str(b["text"]))
        elif kind == "bullets":
            out.append("\n".join(f"- {i}" for i in b["items"]))
        elif kind == "numbered":
            out.append("\n".join(f"{n}. {i}" for n, i in enumerate(b["items"], start=1)))
        elif kind == "table":
            header = [str(c) for c in b["header"]]
            lines = [
                "| " + " | ".join(header) + " |",
                "|" + "|".join(" --- " for _ in header) + "|",
            ]
            for row in b["rows"]:
                lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
            out.append("\n".join(lines))
        else:
            raise ValueError(f"unknown block type {kind!r}")
    return "\n\n".join(out) + "\n"


def _split_row(line: str) -> list[str]:
    inner = line.strip().strip("|")
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", inner)]


def _is_sep(line: str) -> bool:
    return bool(re.match(r"^\|?\s*:?-{3,}", line.strip()))


def _mark_header(row: Any) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def _add_runs(paragraph: Any, text: str) -> None:
    for i, part in enumerate(re.split(r"\*\*", text)):
        if part:
            run = paragraph.add_run(part)
            run.bold = i % 2 == 1


def _strip_banner_quote(markdown: str) -> str:
    """Remove a leading blockquoted banner and a trailing provenance block (added structurally)."""
    body = markdown
    m = re.match(r"\s*(?:[ \t]*>.*(?:\n|$))+", body)
    if m and has_banner(m.group(0)):
        body = body[m.end() :]
    idx = body.find(f"## {PROVENANCE_HEADING}")
    return body[:idx] if idx != -1 else body


def build_docx(
    markdown_or_blocks: str | Sequence[Block],
    path: Path | str,
    title: str = "Draft document",
    provenance: Provenance | None = None,
    on: date | None = None,
    write_markdown: bool = True,
) -> tuple[Path, Path | None]:
    """Write ``path`` (DOCX) and, by default, ``path`` with suffix ``.md``. Returns both paths."""
    markdown = (
        markdown_or_blocks
        if isinstance(markdown_or_blocks, str)
        else blocks_to_markdown(markdown_or_blocks)
    )
    prov = provenance or Provenance(skill="pharmaskills docs builders", on=on)
    banner = banner_text(on=on)
    body_md = markdown

    doc: Any = Document()
    section = doc.sections[0]
    hp = section.header.paragraphs[0]
    hp.text = banner.replace("\n", " ")
    doc.add_paragraph(banner)
    doc.add_heading(title, level=0)
    doc.add_paragraph(f"Generated on {(on or date.today()).isoformat()}")
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    lines = _strip_banner_quote(body_md).splitlines()
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        h = _HEADING.match(s)
        if h:
            doc.add_heading(h.group(2), level=min(len(h.group(1)), 9))
            i += 1
        elif s.startswith("|"):
            block: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            rows = [_split_row(r) for r in block if not _is_sep(r)]
            ncol = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=ncol)
            table.style = "Table Grid"
            for r, cells in enumerate(rows):
                for c in range(ncol):
                    table.cell(r, c).text = cells[c] if c < len(cells) else ""
            _mark_header(table.rows[0])
            for cell in table.rows[0].cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.bold = True
        elif _BULLET.match(s):
            m = _BULLET.match(s)
            assert m is not None
            _add_runs(doc.add_paragraph(style="List Bullet"), m.group(1))
            i += 1
        elif _NUMBERED.match(s):
            m = _NUMBERED.match(s)
            assert m is not None
            _add_runs(doc.add_paragraph(style="List Number"), m.group(1))
            i += 1
        else:
            _add_runs(doc.add_paragraph(), s)
            i += 1

    doc.add_heading(PROVENANCE_HEADING, level=1)
    for line in prov.lines():
        doc.add_paragraph(line, style="List Bullet")

    out = Path(path)
    archive_existing(out)
    save_docx_deterministic(doc, out)
    md_path: Path | None = None
    if write_markdown:
        md_path = out.with_suffix(".md")
        full = inject_markdown(
            f"# {title}\n\n{_strip_banner_quote(body_md).strip()}\n", prov, on=on
        )
        safe_write_text(md_path, full)
    return out, md_path


def apply_banner_markdown(path: Path | str, on: date | None = None) -> bool:
    """Insert banner and provenance into a Markdown file; True if the file changed."""
    p = Path(path)
    original = p.read_text(encoding="utf-8")
    updated = inject_markdown(original, Provenance(skill="pharmaskills docs banner", on=on), on=on)
    if updated == original:
        return False
    safe_write_text(p, updated)
    return True


def apply_banner_docx(path: Path | str, on: date | None = None) -> bool:
    """Insert banner (first paragraph and header) and provenance into a DOCX; idempotent."""
    p = Path(path)
    doc: Any = Document(str(p))
    changed = False
    banner = banner_text(on=on)
    if not any(has_banner(par.text) for par in doc.paragraphs):
        first = doc.paragraphs[0] if doc.paragraphs else None
        if first is not None:
            first.insert_paragraph_before(banner)
        else:
            doc.add_paragraph(banner)
        changed = True
    for sec in doc.sections:
        if not any(has_banner(par.text) for par in sec.header.paragraphs):
            hp = sec.header.paragraphs[0]
            hp.text = (hp.text + " " if hp.text.strip() else "") + banner.replace("\n", " ")
            changed = True
    if not any(par.text.strip() == PROVENANCE_HEADING for par in doc.paragraphs):
        doc.add_heading(PROVENANCE_HEADING, level=1)
        for line in Provenance(skill="pharmaskills docs banner", on=on).lines():
            doc.add_paragraph(line, style="List Bullet")
        changed = True
    if changed:
        archive_existing(p)
        save_docx_deterministic(doc, p)
    return changed
