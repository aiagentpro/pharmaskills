# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Check that every primary endpoint has an estimand with the five ICH E9(R1) attributes."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ATTRIBUTES = ["population", "treatment", "variable", "intercurrent_events", "summary_measure"]
ATTRIBUTE_LABELS = {
    "population": "Population",
    "treatment": "Treatment",
    "variable": "Variable (endpoint)",
    "intercurrent_events": "Intercurrent events",
    "summary_measure": "Population-level summary measure",
}
# label text (lower case, as written in documents) to canonical attribute
_SYNONYMS: list[tuple[str, str]] = [
    ("population-level summary", "summary_measure"),
    ("population level summary", "summary_measure"),
    ("summary measure", "summary_measure"),
    ("intercurrent events", "intercurrent_events"),
    ("intercurrent event", "intercurrent_events"),
    ("treatment condition", "treatment"),
    ("treatment", "treatment"),
    ("population", "population"),
    ("variable", "variable"),
    ("endpoint", "variable"),
]
_PLACEHOLDER = re.compile(r"\[DATA NEEDED|\bTBD\b|\bTBC\b|to be determined|^\W*$", re.I)
_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_PRIMARY_HEADING = re.compile(r"(?i)\bprimary\b.*\b(endpoint|estimand|objective)")
_NON_PRIMARY = re.compile(r"(?i)\b(secondary|exploratory|supplementary|sensitivity)\b")
# Statistics headings such as ICH M11 Step 4 "10.4 Analyses associated with the primary
# objective(s)" describe how an estimand is analysed, not the estimand itself.
_ANALYSIS_HEADING = re.compile(r"(?i)\banalys[ie]s\b")
_PRIMARY_LABEL = re.compile(
    r"^\s*(?:[-*]\s+)?\**\s*(primary (?:endpoint|estimand)[^:|]{0,40}?)\s*:\s*\**\s*(.*)$", re.I
)
_ATTR_LINE = re.compile(
    r"^\s*(?:[-*]\s+)?\**\s*([A-Za-z][A-Za-z \-()/]{2,45}?)\s*\**\s*:\s*\**\s*(.*)$"
)
_TABLE_ROW = re.compile(r"^\s*\|\s*\**([^|*]+?)\**\s*\|\s*(.*?)\s*\|?\s*$")


class EstimandInputError(ValueError):
    """The input file is missing, unreadable or of an unsupported type."""


@dataclass
class EndpointBlock:
    name: str
    level: int
    attributes: dict[str, str] = field(default_factory=dict)
    sub_levels_follow: bool = False


def canonical_attribute(label: str) -> str | None:
    low = re.sub(r"\s+", " ", label.lower().strip(" *_"))
    low = re.sub(r"\(.*?\)", "", low).strip()
    for key, attr in _SYNONYMS:
        if low == key or low.startswith(key):
            return attr
    return None


def _docx_lines(path: Path) -> list[str]:
    from docx import Document

    doc: Any = Document(str(path))
    lines: list[str] = []
    for item in doc.iter_inner_content():
        if hasattr(item, "rows"):
            for row in item.rows:
                lines.append("| " + " | ".join(c.text.strip() for c in row.cells) + " |")
        else:
            style = (item.style.name if item.style is not None else "") or ""
            text = item.text.strip()
            m = re.match(r"(?i)heading (\d)", style)
            if m and text:
                lines.append("#" * int(m.group(1)) + " " + text)
            elif style.lower() == "title" and text:
                lines.append("# " + text)
            else:
                lines.append(text)
    return lines


def _parse_text(lines: list[str]) -> list[EndpointBlock]:
    blocks: list[EndpointBlock] = []
    current: EndpointBlock | None = None
    for line in lines:
        h = _HEADING.match(line)
        if h:
            level, text = len(h.group(1)), h.group(2)
            if _ANALYSIS_HEADING.search(text) or (
                _NON_PRIMARY.search(text) and not _PRIMARY_HEADING.search(text)
            ):
                if current is None or level <= current.level:
                    current = None
                continue
            if _PRIMARY_HEADING.search(text):
                name = text.split(":", 1)[1].strip() if ":" in text else text
                current = EndpointBlock(name=name, level=level)
                blocks.append(current)
                continue
            if current is not None and level <= current.level:
                current = None
            elif current is not None:
                current.sub_levels_follow = True
            continue
        lab = _PRIMARY_LABEL.match(line)
        if lab and not _TABLE_ROW.match(line):
            current = EndpointBlock(name=lab.group(2).strip() or lab.group(1).strip(), level=99)
            blocks.append(current)
            continue
        if current is None:
            continue
        m = _TABLE_ROW.match(line) or _ATTR_LINE.match(line)
        if m:
            attr = canonical_attribute(m.group(1))
            if attr and attr not in current.attributes:
                current.attributes[attr] = m.group(2).strip()
    return _merge_same_endpoint(_drop_umbrella(blocks))


def _merge_same_endpoint(blocks: list[EndpointBlock]) -> list[EndpointBlock]:
    """A synopsis mention and the estimand section of one endpoint are one endpoint."""
    merged: dict[str, EndpointBlock] = {}
    order: list[str] = []
    for b in blocks:
        key = re.sub(r"[^a-z0-9]+", " ", b.name.lower()).strip() or b.name
        if key in merged:
            for attr, val in b.attributes.items():
                merged[key].attributes.setdefault(attr, val)
        else:
            merged[key] = b
            order.append(key)
    return [merged[k] for k in order]


def _drop_umbrella(blocks: list[EndpointBlock]) -> list[EndpointBlock]:
    """Drop a heading block without attributes that only introduces deeper endpoint blocks."""
    keep: list[EndpointBlock] = []
    for i, b in enumerate(blocks):
        deeper = i + 1 < len(blocks) and blocks[i + 1].level > b.level
        if not b.attributes and b.level != 99 and deeper:
            continue
        keep.append(b)
    return keep


def _from_yaml(data: Any) -> list[EndpointBlock]:
    if not isinstance(data, dict):
        raise EstimandInputError("YAML input must be a mapping with 'endpoints'")
    estimands = data.get("estimands") or []
    by_ref: dict[str, dict[str, Any]] = {}
    for est in estimands:
        if isinstance(est, dict) and est.get("endpoint"):
            by_ref[str(est["endpoint"]).lower()] = est
    blocks: list[EndpointBlock] = []
    for ep in data.get("endpoints") or []:
        if not isinstance(ep, dict):
            continue
        if str(ep.get("type", "primary")).lower() != "primary":
            continue
        name = str(ep.get("name") or ep.get("id") or "unnamed endpoint")
        src = ep.get("estimand")
        if not isinstance(src, dict):
            src = by_ref.get(str(ep.get("id", "")).lower()) or by_ref.get(name.lower()) or {}
        attrs = {a: str(src[a]) for a in ATTRIBUTES if src.get(a) is not None}
        blocks.append(EndpointBlock(name=name, level=0, attributes=attrs))
    return blocks


def parse_endpoints(path: Path | str) -> list[EndpointBlock]:
    p = Path(path)
    if not p.is_file():
        raise EstimandInputError(f"file not found: {p}")
    suffix = p.suffix.lower()
    try:
        if suffix in (".yaml", ".yml"):
            return _from_yaml(yaml.safe_load(p.read_text(encoding="utf-8")))
        if suffix == ".docx":
            return _parse_text(_docx_lines(p))
        if suffix in (".md", ".markdown", ".txt"):
            return _parse_text(p.read_text(encoding="utf-8").splitlines())
    except (OSError, yaml.YAMLError) as exc:
        raise EstimandInputError(f"cannot read {p}: {exc}") from exc
    raise EstimandInputError(f"unsupported file type {suffix!r}: use Markdown, DOCX or YAML")


def check_estimands(path: Path | str) -> dict[str, Any]:
    blocks = parse_endpoints(path)
    endpoints: list[dict[str, Any]] = []
    for b in blocks:
        present: list[str] = []
        missing: list[str] = []
        placeholders: list[str] = []
        for attr in ATTRIBUTES:
            val = b.attributes.get(attr)
            if val is None:
                missing.append(attr)
            elif _PLACEHOLDER.search(val):
                placeholders.append(attr)
            else:
                present.append(attr)
        endpoints.append(
            {
                "endpoint": b.name,
                "complete": not missing and not placeholders,
                "present": present,
                "missing": missing,
                "placeholder": placeholders,
            }
        )
    issues: list[str] = []
    if not endpoints:
        issues.append("no primary endpoint found (expected a 'Primary endpoint' heading or label)")
    for e in endpoints:
        if e["missing"] or e["placeholder"]:
            gaps = e["missing"] + e["placeholder"]
            issues.append(f"{e['endpoint']}: attributes not stated: {', '.join(gaps)}")
    return {
        "document": Path(path).name,
        "primary_endpoints": len(endpoints),
        "complete": sum(1 for e in endpoints if e["complete"]),
        "attributes": ATTRIBUTES,
        "endpoints": endpoints,
        "issues": issues,
        "passed": not issues,
        "citation": "ICH E9(R1) section A.3 (estimand attributes)",
    }
