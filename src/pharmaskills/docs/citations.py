# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Citation presence and source-link checks for narrative regulatory documents.

Heuristic (documented, deterministic):

* The document is split into paragraphs (blank-line separated; a list item or table row counts
  as its own block). Headings, the draft banner, tables, ``[DATA NEEDED: ...]`` placeholders,
  and everything under a restated-question, commitments, bibliography or provenance heading are
  not assertion paragraphs.
* An assertion paragraph must carry at least one citation marker: a bracketed id such as
  ``[ICH E3 12.2]``, ``[Study report TOX-201]`` or ``[Source: fixtures/data.csv]``.
* Every marker must resolve to a bibliography entry (prefix match on the entry id) or, for a
  ``[Source: <file or url>]`` marker, to a supplied source file or a URL in the bibliography.
* Optionally: commitments must sit in their own section, links must be on official domains and
  not paywalled, and an effective date must be stated or marked unknown.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from pharmaskills.docs.reader import read_text

_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_MARKER = re.compile(r"\[([^\[\]\n]{2,200})\](?!\()")
_URL = re.compile(r"https?://[^\s<>\")\]]+")
_LIST_PREFIX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_COMMIT = re.compile(
    r"\b(?:we|sponsor|applicant)\s+(?:commit|will submit|will provide|will conduct|undertake)",
    re.I,
)
_EFFECTIVE = re.compile(r"effective(?:\s+date)?\s*[:\-]?\s*(.{0,60})", re.I)
_DATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|(?:\d{1,2}\s+)?(?:January|February|March|April|May|June|July|"
    r"August|September|October|November|December)\s+(?:\d{1,2},\s+)?\d{4}|\d{4})\b"
)

QUESTION_HEADS = ("restated question", "agency question", "restatement", "questions")
COMMIT_HEADS = ("commitment",)
BIB_HEADS = ("bibliography", "references", "sources", "citations")
SKIP_HEADS = ("provenance", "open items", "data gaps", "insufficient data")


class CitationError(ValueError):
    """Raised for unreadable domain files or sources."""


@dataclass(frozen=True)
class DomainPolicy:
    official: tuple[str, ...]
    paywalled: tuple[str, ...]


def default_domains_path() -> Path:
    return Path(__file__).parent / "data" / "official_domains.yaml"


def load_domains(path: Path | str | None = None) -> DomainPolicy:
    p = Path(path) if path else default_domains_path()
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
        return DomainPolicy(
            tuple(str(d).lower() for d in raw["official"]),
            tuple(str(d).lower() for d in raw.get("paywalled", [])),
        )
    except (OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        raise CitationError(f"cannot load domain policy {p}: {exc}") from exc


def _host_matches(host: str, domains: tuple[str, ...]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in domains)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


@dataclass
class _Block:
    line: int
    text: str
    section: str
    kind: str  # paragraph, list, table, quote, heading


@dataclass
class CitationReport:
    paragraphs_checked: int = 0
    cited: int = 0
    uncited: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[dict[str, Any]] = field(default_factory=list)
    markers: list[str] = field(default_factory=list)
    bibliography_entries: list[str] = field(default_factory=list)
    commitments_section: bool = False
    commitment_items: int = 0
    commitments_outside: list[dict[str, Any]] = field(default_factory=list)
    require_commitments: bool = False
    links: list[str] = field(default_factory=list)
    unofficial_links: list[str] = field(default_factory=list)
    paywalled_links: list[str] = field(default_factory=list)
    require_official_links: bool = False
    effective_date: str | None = None
    require_effective_date: bool = False
    messages: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        if self.uncited or self.unresolved:
            return False
        if self.require_commitments and (not self.commitments_section or self.commitments_outside):
            return False
        if self.require_official_links and (
            not self.links or self.unofficial_links or self.paywalled_links
        ):
            return False
        return not (self.require_effective_date and self.effective_date is None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "paragraphs_checked": self.paragraphs_checked,
            "cited": self.cited,
            "uncited": self.uncited,
            "unresolved_markers": self.unresolved,
            "markers": self.markers,
            "bibliography_entries": self.bibliography_entries,
            "commitments_section": self.commitments_section,
            "commitment_items": self.commitment_items,
            "commitments_outside_section": self.commitments_outside,
            "links": self.links,
            "unofficial_links": self.unofficial_links,
            "paywalled_links": self.paywalled_links,
            "effective_date": self.effective_date,
            "messages": self.messages,
        }


def _blocks(text: str) -> list[_Block]:
    """Split text into blocks, tracking the current heading."""
    out: list[_Block] = []
    section = ""
    buf: list[str] = []
    start = 0
    list_open = False  # the previous line belonged to a list item (continuation lines join it)

    def flush() -> None:
        nonlocal buf
        if buf:
            joined = " ".join(s.strip() for s in buf).strip()
            first = buf[0].lstrip()
            kind = "quote" if first.startswith(">") else "paragraph"
            if joined:
                out.append(_Block(start, joined, section, kind))
            buf = []

    for i, raw in enumerate(text.splitlines(), start=1):
        h = _HEADING.match(raw)
        if h:
            flush()
            list_open = False
            section = h.group(1).strip()
            out.append(_Block(i, section, section, "heading"))
            continue
        if not raw.strip():
            flush()
            list_open = False
            continue
        stripped = raw.lstrip()
        if stripped.startswith("|"):
            flush()
            list_open = False
            out.append(_Block(i, stripped, section, "table"))
            continue
        if _LIST_PREFIX.match(raw):
            flush()
            list_open = True
            out.append(_Block(i, _LIST_PREFIX.sub("", raw).strip(), section, "list"))
            continue
        if list_open and out and out[-1].kind == "list":
            out[-1].text += " " + stripped.strip()
            continue
        if not buf:
            start = i
        buf.append(raw)
    flush()
    return out


def _head_kind(section: str) -> str:
    low = section.lower().strip()
    if any(n in low for n in COMMIT_HEADS):
        return "commitments"
    if low == "question" or low.startswith(QUESTION_HEADS):
        return "question"
    if low.startswith(BIB_HEADS):
        return "bibliography"
    if low.startswith(SKIP_HEADS):
        return "skip"
    return "body"


def _markers(text: str) -> list[str]:
    found: list[str] = []
    for m in _MARKER.finditer(text):
        inner = m.group(1).strip()
        low = inner.lower()
        if low.startswith("data needed") or not re.search(r"[A-Za-z]", inner):
            continue
        if low in {"x", "ok"}:
            continue
        found.append(inner)
    return found


def _bib_id(entry: str) -> str:
    m = re.match(r"^\[([^\[\]]+)\]", entry)
    if m:
        return m.group(1).strip()
    return re.split(r"\s[:\-]\s|:\s", entry, maxsplit=1)[0].strip()


def _resolves(marker: str, bib_ids: list[str], bib_text: str, sources: list[str]) -> bool:
    nm = _norm(marker)
    if nm.startswith("source "):
        target = marker.split(":", 1)[1].strip() if ":" in marker else marker[7:].strip()
        t = target.replace("\\", "/")
        for s in sources:
            sp = s.replace("\\", "/")
            if (
                sp == t
                or sp.endswith("/" + t)
                or t.endswith("/" + sp)
                or Path(sp).name == Path(t).name
            ):
                return True
        if t and t.lower() in bib_text.lower():
            return True
        nt = _norm(target)
        return any(nt and nt == _norm(b) for b in bib_ids)
    for b in bib_ids:
        nb = _norm(b)
        if nb and (nm == nb or nm.startswith(nb + " ")):
            return True
    return False


def _find_effective(text: str) -> str | None:
    for m in _EFFECTIVE.finditer(text):
        tail = m.group(1)
        if re.search(r"\bunknown\b|not stated|not announced|\[data needed", tail, re.I):
            return "unknown"
        d = _DATE.search(tail)
        if d:
            return d.group(0)
    return None


def check_citations(
    path: Path | str,
    sources: list[Path | str] | None = None,
    *,
    require_commitments: bool = False,
    require_official_links: bool = False,
    require_effective_date: bool = False,
    domains: DomainPolicy | None = None,
) -> CitationReport:
    text = read_text(path)
    src = [str(s) for s in (sources or [])]
    rep = CitationReport(
        require_commitments=require_commitments,
        require_official_links=require_official_links,
        require_effective_date=require_effective_date,
    )
    blocks = _blocks(text)
    bib_blocks = [
        b for b in blocks if b.kind != "heading" and _head_kind(b.section) == "bibliography"
    ]
    rep.bibliography_entries = [b.text for b in bib_blocks]
    bib_ids = [_bib_id(b.text) for b in bib_blocks]
    bib_text = "\n".join(b.text for b in bib_blocks)

    seen: list[str] = []
    for b in blocks:
        if b.kind == "heading":
            if _head_kind(b.text) == "commitments":
                rep.commitments_section = True
            continue
        kind = _head_kind(b.section)
        if kind == "commitments":
            if b.kind in {"list", "paragraph"}:
                rep.commitment_items += 1
            continue
        if kind in {"bibliography", "question", "skip"}:
            continue
        if b.kind in {"table", "quote"}:
            continue
        if b.text.lower().startswith(("region assumed", "restated question", "question:")):
            continue
        if _COMMIT.search(b.text):
            rep.commitments_outside.append({"line": b.line, "text": b.text[:120]})
        stripped = re.sub(r"\[DATA NEEDED[^\]]*\]", "", b.text, flags=re.I).strip()
        if len(stripped.split()) < 4:
            continue
        rep.paragraphs_checked += 1
        marks = _markers(b.text)
        if not marks:
            rep.uncited.append({"line": b.line, "section": b.section, "text": b.text[:120]})
            continue
        rep.cited += 1
        for mk in marks:
            if mk not in seen:
                seen.append(mk)
            if not _resolves(mk, bib_ids, bib_text, src):
                rep.unresolved.append({"line": b.line, "marker": mk})
    rep.markers = seen

    if require_commitments and not rep.commitments_section:
        rep.messages.append("no commitments section (a heading containing 'Commitments')")
    if require_commitments and rep.commitments_outside:
        rep.messages.append("commitment wording found outside the commitments section")

    pol = domains or load_domains()
    links: list[str] = []
    for url in _URL.findall(text):
        url = url.rstrip(".,;:")
        if url not in links:
            links.append(url)
    rep.links = links
    for url in links:
        host = urlparse(url).hostname or ""
        if _host_matches(host, pol.paywalled):
            rep.paywalled_links.append(url)
        elif not _host_matches(host, pol.official):
            rep.unofficial_links.append(url)
    if require_official_links and not links:
        rep.messages.append("no source links found")
    rep.effective_date = _find_effective(text)
    if require_effective_date and rep.effective_date is None:
        rep.messages.append("effective date neither stated nor marked unknown")
    return rep
