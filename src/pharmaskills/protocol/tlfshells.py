# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Cross-check a TLF shell index against the analyses planned in a SAP.

SAP analyses are found by two documented marker syntaxes, anywhere in the SAP text:

* a planned-table reference such as ``Table 14.1.1``, ``Listing 16.2.1`` or ``Figure 14.2.1``
* an explicit marker ``[TLF: 14.2.1]``

The index is a CSV with header ``table_id,title`` (optional ``type``, ``population``, ``file``,
``sap_ref``). Optionally the shell document is checked: every index id must appear in it and
adverse event shells by SOC and PT must show SOC and PT placeholders.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from pharmaskills.docs.reader import UnsupportedDocument, read_text

_REF = re.compile(r"\b(?:Table|Listing|Figure)\s+(\d+(?:\.\d+)+)", re.I)
_MARKER = re.compile(r"\[TLF:\s*(\d+(?:\.\d+)+)\s*\]", re.I)
_AE_SOC_PT = re.compile(r"(?i)\badverse events?\b.*\bby\b.*\bsoc\b.*\bpt\b|\bby soc and pt\b")
CITATION = "ICH E3 section 14 (tables, listings and figures numbering)"


class TlfInputError(ValueError):
    """An input file is missing, unreadable or has the wrong shape."""


def sap_analyses(sap: Path | str) -> list[str]:
    p = Path(sap)
    if not p.is_file():
        raise TlfInputError(f"SAP not found: {p}")
    try:
        text = read_text(p)
    except (UnsupportedDocument, OSError) as exc:
        raise TlfInputError(f"cannot read SAP {p}: {exc}") from exc
    found = list(_REF.findall(text)) + list(_MARKER.findall(text))
    seen: dict[str, None] = {}
    for f in found:
        seen.setdefault(f, None)
    return list(seen)


def read_index(index: Path | str) -> list[dict[str, str]]:
    p = Path(index)
    if not p.is_file():
        raise TlfInputError(f"index not found: {p}")
    try:
        with p.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            fields = [f.strip() for f in (reader.fieldnames or [])]
            rows = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in reader]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise TlfInputError(f"cannot read {p}: {exc}") from exc
    if "table_id" not in fields or "title" not in fields:
        raise TlfInputError("index needs columns table_id and title")
    return rows


def check_tlf_shells(
    index: Path | str, sap: Path | str, shells: Path | str | None = None
) -> dict[str, Any]:
    rows = read_index(index)
    analyses = sap_analyses(sap)
    errors: list[str] = []
    warnings: list[str] = []
    ids = [r.get("table_id", "") for r in rows]
    if not rows:
        errors.append("index is empty")
    for tid in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"{tid}: numbering is not unique")
    for r in rows:
        if not r.get("table_id"):
            errors.append("a row has no table_id")
        elif not r.get("title"):
            errors.append(f"{r['table_id']}: title is empty")
    if not analyses:
        errors.append("no planned analyses found in the SAP (expected 'Table n.n' or [TLF: n.n])")
    missing = [a for a in analyses if a not in set(ids)]
    for a in missing:
        errors.append(f"{a}: SAP analysis has no shell in the index")
    extra = [i for i in ids if i and i not in set(analyses)]
    for i in extra:
        warnings.append(f"{i}: shell is not referenced in the SAP")
    shell_report: dict[str, Any] | None = None
    if shells is not None:
        shell_report = _check_shell_document(rows, Path(shells), errors)
    return {
        "index": Path(index).name,
        "sap": Path(sap).name,
        "shells": len(rows),
        "sap_analyses": len(analyses),
        "missing_from_index": missing,
        "not_in_sap": extra,
        "shell_document": shell_report,
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
        "citation": CITATION,
    }


def _ordered_text(path: Path) -> str:
    """Document text with tables kept in body order (DOCX tables as ``| a | b |`` lines)."""
    if path.suffix.lower() != ".docx":
        return read_text(path)
    from docx import Document

    doc: Any = Document(str(path))
    lines: list[str] = []
    for item in doc.iter_inner_content():
        if hasattr(item, "rows"):
            for row in item.rows:
                lines.append("| " + " | ".join(c.text.strip() for c in row.cells) + " |")
        else:
            lines.append(item.text)
    return "\n".join(lines)


def _check_shell_document(
    rows: list[dict[str, str]], path: Path, errors: list[str]
) -> dict[str, Any]:
    if not path.is_file():
        raise TlfInputError(f"shell document not found: {path}")
    try:
        text = _ordered_text(path)
    except (UnsupportedDocument, OSError, ValueError) as exc:
        raise TlfInputError(f"cannot read shell document {path}: {exc}") from exc
    absent = [r["table_id"] for r in rows if r.get("table_id") and r["table_id"] not in text]
    for tid in absent:
        errors.append(f"{tid}: not present in the shell document")
    ae_checked: list[str] = []
    for r in rows:
        if _AE_SOC_PT.search(r.get("title", "")):
            ae_checked.append(r["table_id"])
            section = _section_text(text, r["table_id"])
            for token in ("SOC", "PT"):
                if not re.search(rf"\b{token}\b", section):
                    errors.append(f"{r['table_id']}: AE shell lacks a {token} placeholder")
    return {"document": path.name, "ids_absent": absent, "ae_soc_pt_shells": ae_checked}


def _section_text(text: str, table_id: str) -> str:
    """Text of the shell headed by ``table_id``, up to the next shell heading.

    The heading is a line that starts (after optional ``#`` marks) with Table, Listing or
    Figure and the id; a bare mention elsewhere (for example a list of shells) is ignored when
    a heading exists.
    """
    head = re.compile(
        rf"(?im)^[ \t]*#{{0,6}}[ \t]*(?:Table|Listing|Figure)[ \t]+{re.escape(table_id)}\b"
    )
    m = head.search(text)
    if m:
        eol = text.find("\n", m.end())
        rest = text[eol:] if eol >= 0 else ""
    else:
        start = text.find(table_id)
        if start < 0:
            return ""
        rest = text[start + len(table_id) :]
    nxt = re.search(r"(?im)^[ \t]*#{0,6}[ \t]*(?:Table|Listing|Figure)[ \t]+\d+\.\d+", rest)
    return rest[: nxt.start()] if nxt else rest
