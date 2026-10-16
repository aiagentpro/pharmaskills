# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Draft Clinical Study Data Reviewer's Guide (PHUSE cSDRG structure), markdown and DOCX."""

from __future__ import annotations

import io
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from pharmaskills.banners import Provenance, inject_markdown
from pharmaskills.history import safe_write_bytes, safe_write_text
from pharmaskills.sdtm.engine import BuildIssue, BuildResult, Dataset
from pharmaskills.sdtm.metadata import SdtmigMetadata
from pharmaskills.sdtm.spec import Spec, StudyConfig, VarSpec
from pharmaskills.validators import ValidationIssue, ValidationReport

EXPLANATION_REQUIRED = "Explanation required from the study programmer"
SDTM_VERSION = "2.0"

# Descriptions of the mapper's own build codes; conformance-engine rule ids are never guessed.
_RULE_TEXT = {
    "B000": "A domain could not be built because of a structural problem in the mapping spec.",
    "B001": "A source value has no entry in the controlled terminology mapping table.",
    "B002": "A value is not a submission value of its controlled terminology codelist.",
    "B003": "A source date could not be interpreted and was left blank for a data query.",
    "B004": "A numeric variable received values that are not numeric.",
    "B005": "Some records had no match in the lookup source; the variable is blank there.",
    "B006": "A lookup matched several different values; the first was used.",
    "B007": "A unit conversion problem was recorded for some records.",
    "B008": "A join had duplicate keys; the first matching row was kept.",
    "B010": "A mapping operation failed; the variable was left blank.",
    "B011": "Source rows were removed by the row filter or distinct specification.",
    "B012": "Study day could not be derived because the reference start date is missing.",
    "B013": "A variable is not an SDTMIG variable of the domain; it belongs in SUPP.",
}


def explain_issue(issue: ValidationIssue) -> str:
    """Deterministic rule-text lookup; unknown rules are never explained by guesswork."""
    return _RULE_TEXT.get(issue.rule, EXPLANATION_REQUIRED)


def _esc(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def _table(header: list[str], rows: list[list[object]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    lines.extend("| " + " | ".join(_esc(c) for c in r) + " |" for r in rows)
    return [*lines, ""]


def _origins(spec: Spec, domain: str, variable: str) -> str:
    dom = spec.domains.get(domain)
    vs = dom.variables.get(variable) if dom else None
    if vs is None:
        return "Derived (identifier or structural variable)"
    if vs.op in ("direct", "ct_map", "iso8601", "concat"):
        return "Collected" if vs.op != "concat" else "Assigned/derived"
    if vs.op == "constant":
        return "Assigned"
    return "Derived"


def _domain_section(ds: Dataset, spec: Spec, md: SdtmigMetadata) -> list[str]:
    lines = [f"#### 4.2.{{n}} {ds.name} - {ds.label}", ""]
    lines.append(f"Records: {ds.df.height}. Variables: {len(ds.df.columns)}.")
    lines.append("")
    meta = md.domain("SUPPQUAL" if ds.supp else ds.domain)
    labels = ds.column_labels(md)
    rows: list[list[object]] = []
    for c in ds.df.columns:
        vm = meta.var(c) if meta else None
        rows.append([c, labels.get(c, c), vm.core if vm else "", _origins(spec, ds.domain, c)])
    if ds.supp:
        rows = [
            [c, labels.get(c, c), "", "Supplemental qualifier structure"] for c in ds.df.columns
        ]
    lines += _table(["Variable", "Label", "Core", "Origin"], rows)
    return lines


def _supp_section(ds: Dataset, spec: Spec) -> list[str]:
    dom = spec.domains.get(ds.domain)
    rows: list[list[object]] = []
    if dom is not None:
        for s in dom.supp:
            rows.append([s.qnam or "", s.qlabel or s.qnam or "", s.qorig])
    if not rows:
        return []
    return [
        f"Non-standard variables of {ds.domain} are carried in {ds.name}:",
        "",
        *_table(["QNAM", "QLABEL", "QORIG"], rows),
    ]


def _issue_table(validation: ValidationReport) -> list[str]:
    grouped: dict[str, list[ValidationIssue]] = defaultdict(list)
    for i in validation.issues:
        grouped[i.rule].append(i)
    rows: list[list[object]] = []
    for rule in sorted(grouped):
        items = grouped[rule]
        sev = sorted({i.severity for i in items})
        where = sorted({f"{i.domain}.{i.variable}" if i.variable else i.domain for i in items})
        msgs = sorted({i.message for i in items if i.message})
        rows.append(
            [
                rule,
                ", ".join(sev),
                sum(i.count for i in items),
                ", ".join(w for w in where if w),
                "; ".join(msgs),
                explain_issue(items[0]),
            ]
        )
    return _table(
        ["Rule", "Severity", "Count", "Domain / variable", "Message", "Explanation"], rows
    )


def _dictionary_lines(dictionaries: dict[str, bool] | None) -> list[str]:
    lines = [
        "MedDRA and WHODrug are licensed and are not bundled with this tool.",
        "",
    ]
    if dictionaries:
        rows: list[list[object]] = [
            [
                name,
                "licensed dictionary applied"
                if licensed
                else "synthetic PSK-DICT used (not a licensed dictionary)",
            ]
            for name, licensed in sorted(dictionaries.items())
        ]
        lines += _table(["Dictionary", "Status"], rows)
    else:
        lines += [
            "No dictionary was supplied: AEDECOD and CMDECOD are empty in this draft "
            "and must be coded by the sponsor.",
            "",
        ]
    return lines


def _limitations(result: BuildResult) -> list[str]:
    lines: list[str] = []
    sig = [i for i in result.issues if i.severity in ("warning", "error")]
    dates = [
        i
        for i in result.issues
        if i.severity == "info" and i.variable.endswith(("DTC", "DT", "DTM"))
    ]

    def fmt(i: BuildIssue) -> str:
        loc = f"{i.domain}.{i.variable}" if i.variable else i.domain
        return f"- {i.severity.upper()} {i.code} {loc}: {i.message} (records: {i.count})"

    if sig:
        lines.append("Build issues raised while generating the datasets:")
        lines.append("")
        lines += [fmt(i) for i in sorted(sig, key=lambda x: (x.domain, x.variable, x.code))]
        lines.append("")
    if dates:
        lines.append("Dates left blank or not derived:")
        lines.append("")
        lines += [fmt(i) for i in sorted(dates, key=lambda x: (x.domain, x.variable, x.code))]
        lines.append("")
    if not lines:
        lines = ["No limitations were recorded by the build.", ""]
    return lines


def build_csdrg(
    study: StudyConfig,
    spec: Spec,
    result: BuildResult,
    validation: ValidationReport | None,
    metadata: SdtmigMetadata,
    ct_version: str,
    unapproved: list[tuple[str, str, VarSpec]],
    dictionaries: dict[str, bool] | None = None,
    engine_note: str = "",
    on: date | None = None,
) -> str:
    L: list[str] = [f"# Clinical Study Data Reviewer's Guide - {study.studyid}", ""]
    L += ["## 1 Introduction", ""]
    L += [
        "This guide describes the SDTM datasets submitted for the study, how they were "
        "derived from the raw data and where reviewers should take care.",
        "",
        "Acronyms used: SDTM (Study Data Tabulation Model), SDTMIG (SDTM Implementation "
        "Guide), CT (Controlled Terminology), SUPP (Supplemental Qualifiers), "
        "cSDRG (Clinical Study Data Reviewer's Guide).",
        "",
    ]
    L += ["## 2 Protocol description", ""]
    L += [
        f"- Study: {study.studyid}",
        f"- Title: {study.title or 'not provided'}",
        f"- Sponsor: {study.sponsor or 'not provided'}",
        f"- Phase: {study.phase or 'not provided'}",
        "",
    ]
    if study.arms:
        L += ["Arms:", ""] + _table(["ARMCD", "ARM"], [[a.armcd, a.arm] for a in study.arms])
    if study.epochs:
        L += ["Epochs:", ""] + _table(
            ["Epoch", "Start day", "End day"],
            [[e.name, e.start_day, e.end_day] for e in study.epochs],
        )
    L += ["## 3 Data standards, dictionaries and terminology", ""]
    L += ["### 3.1 Standards and versions", ""]
    L += _table(
        ["Standard", "Version"],
        [
            ["SDTMIG", metadata.version or spec.sdtmig],
            ["SDTM", SDTM_VERSION],
            ["CDISC Controlled Terminology", ct_version or "not specified"],
        ],
    )
    L += ["### 3.2 Dictionaries", ""] + _dictionary_lines(dictionaries)
    L += ["### 3.3 Validation results", ""]
    if validation is None:
        L += ["Conformance validation was not run for this draft.", ""]
    else:
        L += [
            f"Engine: {validation.engine} {validation.engine_version}".rstrip(),
            "",
            f"Errors: {validation.errors}. Warnings: {validation.warnings}.",
            "",
        ]
        if engine_note:
            L += [engine_note, ""]
        if validation.issues:
            L += _issue_table(validation)
        else:
            L += ["No validation issues were reported.", ""]
    L += ["## 4 Data description", "", "### 4.1 Datasets", ""]
    L += _table(
        ["Dataset", "Label", "Structure", "Records"],
        [
            [
                n,
                d.label,
                (d.meta.structure if d.meta else ""),
                d.df.height,
            ]
            for n, d in sorted(result.datasets.items())
        ],
    )
    L += ["### 4.2 Dataset details", ""]
    for n, name in enumerate(sorted(result.datasets), start=1):
        ds = result.datasets[name]
        sec = _domain_section(ds, spec, metadata)
        sec[0] = sec[0].replace("{n}", str(n))
        L += sec
        if ds.supp:
            L += _supp_section(ds, spec)
    L += ["## 5 Mapping review status", ""]
    if unapproved:
        L += _table(
            ["Domain", "Variable", "Operation", "Confidence", "Rationale"],
            [[d, v, s.op, f"{s.confidence:.2f}", s.rationale] for d, v, s in unapproved],
        )
    else:
        L += ["All mappings approved.", ""]
    L += ["## 6 Known limitations", ""] + _limitations(result)
    prov = Provenance(
        skill="sdtm-csdrg",
        on=on,
        inputs=[f"spec {spec.studyid}", f"SDTMIG {metadata.version}", f"CT {ct_version}"],
        verification=(
            f"{validation.engine} {validation.engine_version}".strip()
            if validation
            else "validation not run"
        ),
    )
    return inject_markdown("\n".join(L).rstrip() + "\n", prov, on=on)


# --------------------------------------------------------------------------- DOCX
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^[-*]\s+(.*)$")


def _split_row(line: str) -> list[str]:
    inner = line.strip()[1:-1]
    cells = re.split(r"(?<!\\)\|", inner)
    return [c.strip().replace("\\|", "|") for c in cells]


def _is_sep(line: str) -> bool:
    return bool(re.match(r"^\|\s*:?-{3,}", line.strip()))


def _mark_header(row: Any) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def markdown_to_docx(markdown: str, path: Path | str) -> Path:
    doc: Any = Document()
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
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
            doc.add_paragraph(_BULLET.match(s).group(1), style="List Bullet")  # type: ignore[union-attr]
            i += 1
        elif s.startswith(">"):
            doc.add_paragraph(s.lstrip("> ").strip(), style="Intense Quote")
            i += 1
        else:
            doc.add_paragraph(s)
            i += 1
    buf = io.BytesIO()
    doc.save(buf)
    return safe_write_bytes(path, buf.getvalue())


def write_csdrg(markdown: str, md_path: Path, docx_path: Path | None = None) -> list[Path]:
    """Write the markdown (archiving any previous file) and optionally a DOCX rendering."""
    out = [safe_write_text(md_path, markdown)]
    if docx_path is not None:
        out.append(markdown_to_docx(markdown, docx_path))
    return out
