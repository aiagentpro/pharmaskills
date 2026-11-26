# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Trace numbers in a document to TLF outputs.

Numbers are extracted from the document with documented exclusion heuristics, then verified
against an index of every numeric token in the supplied tables. A number is traced when some table
cell rounds to it at the precision it is printed with. Anything else is reported as untraceable.
Nothing is ever invented, adjusted or corrected here.

Exclusion heuristics (a number is NOT treated as a result):
  * section numbers at the start of a line (``9.1 Design``), ``Section 9.1``, ``Appendix 2``
  * table, figure, listing and module references (``Table 14.1.1``, ``Figure 3``)
  * dotted identifiers with three or more parts (versions, ``14.1.1``)
  * dates (ISO, ``12 Mar 2024``, ``12/03/2024``, ``March 2024``) and bare years 1900 to 2100
  * citation numbers (``[12]``, ``[1-3]``, ``[4,5]``) and numbered list markers
  * digits attached to letters or hyphens (``PSK-001``, ``E3``, ``Cmax2``)
  * counts of time and schedule words (``12 weeks``, ``Day 14``, ``Visit 3``, ``Phase 2``)
"""

from __future__ import annotations

import csv
import importlib
import re
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from pharmaskills.docs.reader import read_text

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d)")
_MONTHS = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_MASKS: list[re.Pattern[str]] = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?\b"),
    re.compile(rf"\b\d{{1,2}}\s*{_MONTHS}\s*,?\s*\d{{4}}\b", re.I),
    re.compile(rf"\b{_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b", re.I),
    re.compile(rf"\b{_MONTHS}\s+\d{{4}}\b", re.I),
    re.compile(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b"),
    re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b"),
    re.compile(
        r"\b(?:Tables?|Figures?|Fig\.|Listings?|Appendix|Appendices|Modules?|Sections?|"
        r"Annex|Part|Chapter|Page|Pages|Study|Protocol|Amendment|Version|Visit|Day|Week|"
        r"Cohort|Phase|Period|Arm|Group|Cycle|Step|Grade|Stage)\s+[A-Za-z]?\d+(?:\.\d+)*"
        r"(?:\s*(?:-|to|and)\s*\d+(?:\.\d+)*)?",
        re.I,
    ),
    re.compile(r"\b\d+(?:\.\d+){2,}\b"),
    re.compile(r"\[\s*\d+(?:\s*[-,;]\s*\d+)*\s*\]"),
    re.compile(r"\b[A-Za-z]+[-_/]\d+(?:[-_/]\w+)*\b"),
    re.compile(r"\b\d+[-_/][A-Za-z]+\w*\b"),
    re.compile(r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b"),
]
_LINE_START_SECTION = re.compile(r"^\s*(?:#+\s*)?\d+(?:\.\d+)*[.)]?\s+(?=[A-Z])")
_LIST_MARKER = re.compile(r"^\s*(?:[-*]\s+)?\d{1,2}[.)]\s")
_YEAR = re.compile(r"^(?:19|20)\d{2}$")
_TIME_AFTER = re.compile(
    r"^\s*(?:-|to)?\s*(?:weeks?|wks?|days?|months?|years?|yrs?|hours?|hrs?|minutes?|mins?|"
    r"visits?|cycles?|doses?\b(?!\s*group)|times|fold|-fold|-week|-day|-month|-year)\b",
    re.I,
)
_PCT_AFTER = re.compile(r"^\s*%")
_N_BEFORE = re.compile(r"(?:\bN|\bn)\s*=\s*$")
_PAIR_RE = re.compile(
    r"(?<![\d.])(\d+)\s*\(\s*(\d+(?:\.\d+)?)\s*%\s*\)|"
    r"(?<![\d.])(\d+)\s*(?:/|of|out of)\s*(\d+)\s*\(\s*(\d+(?:\.\d+)?)\s*%\s*\)"
)
SOURCE_LINK_REQUIREMENT = (
    "Every traced number carries the table id and source file of the TLF output it was found "
    "in (CSR source-link requirement). Untraceable numbers are flagged and must be resolved by "
    "a person; this tool never edits or invents values."
)


# ----------------------------------------------------------------------------- index
@dataclass(frozen=True)
class IndexedNumber:
    value: Decimal
    decimals: int
    pct: bool
    table_id: str
    file: str
    location: str
    cell_text: str

    def source(self) -> dict[str, str]:
        return {
            "table_id": self.table_id,
            "file": self.file,
            "location": self.location,
            "cell": self.cell_text[:80],
        }


@dataclass
class TableIndex:
    numbers: list[IndexedNumber] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    _by_int: dict[int, list[IndexedNumber]] = field(default_factory=lambda: defaultdict(list))

    def add_cell(self, table_id: str, file: str, row: int, col: int, text: str) -> None:
        loc = f"row {row}, column {col}"
        for m in NUMBER_RE.finditer(text):
            parsed = parse_number(m.group(0))
            if parsed is None:
                continue
            value, decimals = parsed
            pct = text[m.end() : m.end() + 2].lstrip().startswith("%")
            item = IndexedNumber(value, decimals, pct, table_id, file, loc, text.strip())
            self.numbers.append(item)
            self._by_int[int(value)].append(item)

    def candidates(self, value: Decimal) -> list[IndexedNumber]:
        base = int(value)
        out: list[IndexedNumber] = []
        for k in (base - 1, base, base + 1):
            out.extend(self._by_int.get(k, []))
        return out

    def in_table(self, table_id: str, file: str) -> list[IndexedNumber]:
        return [n for n in self.numbers if n.table_id == table_id and n.file == file]


def parse_number(token: str) -> tuple[Decimal, int] | None:
    clean = token.replace(",", "")
    try:
        value = Decimal(clean)
    except InvalidOperation:
        return None
    decimals = len(clean.split(".")[1]) if "." in clean else 0
    return value, decimals


def _matches(cell: IndexedNumber, value: Decimal, decimals: int) -> bool:
    """True if the table value rounds to the printed value at the printed precision."""
    if cell.decimals < decimals:
        return False  # the document would claim more precision than the table has
    q = Decimal(1).scaleb(-decimals)
    return any(
        cell.value.quantize(q, rounding=r) == value for r in (ROUND_HALF_UP, ROUND_HALF_EVEN)
    )


# ----------------------------------------------------------------------------- readers
_TABLE_ID_RE = re.compile(r"\b(?:Table|Figure|Listing)\s+([0-9]+(?:\.[0-9]+)*)", re.I)
_CAPTION_RE = re.compile(r"\s*(?:Table|Figure|Listing)\s+([0-9]+(?:\.[0-9]+)*)", re.I)
_FILE_ID_RE = re.compile(r"^[tfl]((?:\d+_)*\d+)(?:_|$)", re.I)


def table_id_from_filename(name: str) -> str | None:
    m = _FILE_ID_RE.match(Path(name).stem)
    return m.group(1).replace("_", ".") if m else None


def _csv_index_ids(folder: Path) -> dict[str, str]:
    """Map file name to table id using a ``tlf_index.csv`` (table_id,title,file) when present."""
    idx = folder / "tlf_index.csv"
    out: dict[str, str] = {}
    if idx.is_file():
        try:
            with idx.open(newline="", encoding="utf-8-sig") as fh:
                for r in csv.DictReader(fh):
                    if r.get("file") and r.get("table_id"):
                        out[r["file"].strip()] = r["table_id"].strip()
        except (OSError, csv.Error):
            return {}
    return out


def _strip_rtf(raw: str) -> str:
    text = re.sub(r"\\(?:cell|nestcell)\b ?", " | ", raw)
    text = re.sub(r"\\(?:row|nestrow|par|line)\b ?", "\n", text)
    text = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), text)
    text = re.sub(r"\{\\\*[^{}]*\}", "", text)
    text = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", text)
    text = re.sub(r"\\[^a-zA-Z]", "", text)
    return text.replace("{", "").replace("}", "")


def _index_rows(
    index: TableIndex, rows: list[list[str]], table_id: str, file: str, title: str = ""
) -> None:
    index.tables.append({"table_id": table_id, "file": file, "title": title, "rows": len(rows)})
    for r, row in enumerate(rows, start=1):
        for c, cell in enumerate(row, start=1):
            index.add_cell(table_id, file, r, c, cell)


def _text_to_tables(text: str, default_id: str) -> list[tuple[str, str, list[list[str]]]]:
    """Split text into (table_id, title, rows). Rows are pipe, tab or 2+ space separated."""
    tables: list[tuple[str, str, list[list[str]]]] = []
    cur_id, cur_title = default_id, ""
    rows: list[list[str]] = []

    def flush() -> None:
        nonlocal rows
        if rows:
            tables.append((cur_id, cur_title, rows))
        rows = []

    for line in text.splitlines():
        m = _CAPTION_RE.match(line)
        if m and len(line) < 200 and "|" not in line:
            flush()
            cur_id, cur_title = m.group(1), line.strip()
            continue
        s = line.strip()
        if not s or re.fullmatch(r"[|\-:\s=+]+", s):
            continue
        if "|" in s:
            rows.append([c.strip() for c in s.strip("|").split("|")])
        else:
            rows.append([c.strip() for c in re.split(r"\t|\s{2,}", s)])
    flush()
    return tables


def _docx_tables(path: Path) -> list[tuple[str, str, list[list[str]]]]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(path))
    out: list[tuple[str, str, list[list[str]]]] = []
    last_caption = ""
    n = 0
    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            text = Paragraph(child, doc).text.strip()
            if text:
                last_caption = text
        elif tag == "tbl":
            n += 1
            table = Table(child, doc)
            rows = [[c.text for c in r.cells] for r in table.rows]
            m = _TABLE_ID_RE.search(last_caption)
            tid = m.group(1) if m else f"{path.stem}#table{n}"
            out.append((tid, last_caption if m else "", rows))
            last_caption = ""
    return out


def _read_pdf(path: Path) -> str | None:
    try:
        pypdf = importlib.import_module("pypdf")
    except ImportError:
        return None
    reader = pypdf.PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def build_index(paths: list[Path]) -> TableIndex:
    """Index every numeric token of every table in the given TLF files or folders."""
    index = TableIndex()
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.is_file() and not f.name.startswith("."))
        elif p.is_file():
            files.append(p)
        else:
            index.messages.append(f"TLF path not found: {p}")
    for f in files:
        suffix = f.suffix.lower()
        name = f.name
        if name == "tlf_index.csv":
            continue
        if suffix == ".csv":
            ids = _csv_index_ids(f.parent)
            tid = ids.get(name) or table_id_from_filename(name) or f.stem
            with f.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
                rows = [list(r) for r in csv.reader(fh)]
            _index_rows(index, rows, tid, name)
        elif suffix == ".docx":
            for tid, title, rows in _docx_tables(f):
                _index_rows(index, rows, tid, name, title)
        elif suffix == ".rtf":
            text = _strip_rtf(f.read_text(encoding="utf-8", errors="replace"))
            for tid, title, rows in _text_to_tables(text, table_id_from_filename(name) or f.stem):
                _index_rows(index, rows, tid, name, title)
        elif suffix == ".pdf":
            pdf_text = _read_pdf(f)
            if pdf_text is None:
                index.messages.append(
                    f"{name}: PDF TLF skipped because pypdf is not installed "
                    "(pip install pypdf, or supply CSV, DOCX or RTF outputs)"
                )
                continue
            for tid, title, rows in _text_to_tables(
                pdf_text, table_id_from_filename(name) or f.stem
            ):
                _index_rows(index, rows, tid, name, title)
        elif suffix in {".txt", ".md", ".markdown", ".lst", ".out"}:
            for tid, title, rows in _text_to_tables(
                f.read_text(encoding="utf-8", errors="replace"),
                table_id_from_filename(name) or f.stem,
            ):
                _index_rows(index, rows, tid, name, title)
        else:
            index.messages.append(f"{name}: unsupported TLF type {suffix!r}, skipped")
    return index


# ----------------------------------------------------------------------------- extraction
@dataclass(frozen=True)
class DocNumber:
    text: str
    value: Decimal
    decimals: int
    pct: bool
    line: int
    context: str
    pair_n: int | None = None  # n of an "n (x%)" pair
    pair_total: int | None = None  # N of an "n/N (x%)" pair


def _masked_spans(line: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for pat in _MASKS:
        spans += [m.span() for m in pat.finditer(line)]
    return spans


def _snippet(line: str, start: int, end: int, width: int = 48) -> str:
    lo, hi = max(0, start - width), min(len(line), end + width)
    return ("..." if lo else "") + line[lo:hi].strip() + ("..." if hi < len(line) else "")


def extract_numbers(text: str) -> list[DocNumber]:
    out: list[DocNumber] = []
    for ln, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        spans = _masked_spans(line)
        start_mask = _LINE_START_SECTION.match(line) or _LIST_MARKER.match(line)
        if start_mask:
            spans.append((0, start_mask.end()))
        pairs: dict[int, tuple[int | None, int | None]] = {}
        for pm in _PAIR_RE.finditer(line):
            if pm.group(1) is not None:
                pairs[pm.start(2)] = (int(pm.group(1)), None)
            else:
                pairs[pm.start(5)] = (int(pm.group(3)), int(pm.group(4)))
        for m in NUMBER_RE.finditer(line):
            if any(a <= m.start() < b for a, b in spans):
                continue
            tok = m.group(0)
            if tok.startswith("-") and m.start() > 0 and line[m.start() - 1].isalnum():
                continue
            parsed = parse_number(tok)
            if parsed is None:
                continue
            value, decimals = parsed
            pct = bool(_PCT_AFTER.match(line[m.end() :]))
            after = line[m.end() : m.end() + 14]
            if not pct and _TIME_AFTER.match(after):
                continue
            if (
                decimals == 0
                and not pct
                and _YEAR.match(tok)
                and not _N_BEFORE.search(line[: m.start()])
            ):
                continue
            n, total = pairs.get(m.start(), (None, None))
            out.append(
                DocNumber(
                    tok, value, decimals, pct, ln, _snippet(line, m.start(), m.end()), n, total
                )
            )
    return out


# ----------------------------------------------------------------------------- tracing
def _recompute_ok(num: DocNumber, index: TableIndex) -> list[IndexedNumber]:
    """Cells of tables holding ``n`` whose some integer N reproduces the printed percentage."""
    if num.pair_n is None:
        return []
    q = Decimal(1).scaleb(-num.decimals)
    n_dec = Decimal(num.pair_n)
    hits: list[IndexedNumber] = []
    for cell in index.candidates(n_dec):
        if cell.value != n_dec or cell.pct:
            continue
        table = index.in_table(cell.table_id, cell.file)
        totals = {t.value for t in table if t.decimals == 0 and t.value > 0 and t.value >= n_dec}
        if num.pair_total is not None:
            totals &= {Decimal(num.pair_total)}
        for total in totals:
            pct = n_dec / total * 100
            if any(
                pct.quantize(q, rounding=r) == num.value for r in (ROUND_HALF_UP, ROUND_HALF_EVEN)
            ):
                hits.append(cell)
                break
    return hits


@dataclass
class TraceReport:
    document: str
    sources: list[str]
    traced: list[dict[str, Any]] = field(default_factory=list)
    untraceable: list[dict[str, Any]] = field(default_factory=list)
    inconsistent: list[dict[str, Any]] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    tables_indexed: int = 0

    @property
    def passed(self) -> bool:
        return not self.untraceable and not self.inconsistent

    def to_dict(self) -> dict[str, Any]:
        return {
            "document": self.document,
            "sources": self.sources,
            "passed": self.passed,
            "tables_indexed": self.tables_indexed,
            "numbers_checked": len(self.traced) + len(self.untraceable),
            "traced_count": len(self.traced),
            "untraceable_count": len(self.untraceable),
            "inconsistent_count": len(self.inconsistent),
            "traced": self.traced,
            "untraceable": self.untraceable,
            "inconsistent_percentages": self.inconsistent,
            "messages": self.messages,
            "source_link_requirement": SOURCE_LINK_REQUIREMENT,
        }


def _check_pair_consistency(num: DocNumber) -> dict[str, Any] | None:
    """For explicit ``n/N (x%)`` text, recompute x and report a disagreement."""
    if not num.pct or num.pair_n is None or not num.pair_total:
        return None
    q = Decimal(1).scaleb(-num.decimals)
    pct = Decimal(num.pair_n) / Decimal(num.pair_total) * 100
    if any(pct.quantize(q, rounding=r) == num.value for r in (ROUND_HALF_UP, ROUND_HALF_EVEN)):
        return None
    return {
        "line": num.line,
        "printed": f"{num.text}%",
        "n": num.pair_n,
        "N": num.pair_total,
        "recomputed": str(pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "context": num.context,
    }


def trace_numbers(
    document: Path | str, tlf_paths: list[Path], text: str | None = None
) -> TraceReport:
    doc = Path(document)
    index = build_index(tlf_paths)
    body = text if text is not None else read_text(doc)
    report = TraceReport(
        document=doc.name, sources=sorted({n.file for n in index.numbers}), messages=index.messages
    )
    report.tables_indexed = len(index.tables)
    for num in extract_numbers(body):
        matches = [c for c in index.candidates(num.value) if _matches(c, num.value, num.decimals)]
        method = "direct"
        if not matches and num.pct:
            matches = _recompute_ok(num, index)
            method = "recomputed from n/N"
        entry: dict[str, Any] = {
            "number": num.text + ("%" if num.pct else ""),
            "line": num.line,
            "context": num.context,
        }
        bad = _check_pair_consistency(num)
        if bad is not None:
            report.inconsistent.append(bad)
        if matches:
            seen: set[tuple[str, str, str]] = set()
            sources = []
            for c in matches:
                key = (c.table_id, c.file, c.location)
                if key not in seen:
                    seen.add(key)
                    sources.append(c.source())
            entry["method"] = method
            entry["sources"] = sources[:5]
            entry["table_id"] = sources[0]["table_id"]
            entry["file"] = sources[0]["file"]
            report.traced.append(entry)
        else:
            report.untraceable.append(entry)
    return report
