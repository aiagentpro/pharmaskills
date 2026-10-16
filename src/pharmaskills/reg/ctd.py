# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Map content types to ICH M4 CTD module and section numbers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from pharmaskills.standards import Standard, load_standard

CAVEAT = (
    "Numbering follows ICH M4 (Modules 2 to 5). Module 1 is regional; check the current "
    "regional specification (for the US, the FDA eCTD Module 1 specification) before filing."
)


@dataclass(frozen=True)
class ContentType:
    key: str
    section: str
    label: str
    aliases: tuple[str, ...] = ()
    title: str = ""  # used when the section id is not in the ich-m4 YAML (deeper levels)
    note: str = ""


def _c(
    key: str, section: str, label: str, *aliases: str, title: str = "", note: str = ""
) -> ContentType:
    return ContentType(key, section, label, tuple(aliases), title, note)


CONTENT_TYPES: tuple[ContentType, ...] = (
    _c("ctd-table-of-contents", "2.1", "CTD table of contents", "toc", "table of contents"),
    _c("ctd-introduction", "2.2", "CTD introduction", "introduction"),
    _c("quality-overall-summary", "2.3", "Quality overall summary", "qos", "quality summary"),
    _c("nonclinical-overview", "2.4", "Nonclinical overview"),
    _c("clinical-overview", "2.5", "Clinical overview"),
    _c(
        "written-summary-pharmacology",
        "2.6.2",
        "Nonclinical written summary: pharmacology",
        "pharmacology written summary",
    ),
    _c("tabulated-summary-pharmacology", "2.6.3", "Nonclinical tabulated summary: pharmacology"),
    _c(
        "written-summary-pharmacokinetics",
        "2.6.4",
        "Nonclinical written summary: pharmacokinetics",
        "pk written summary",
    ),
    _c(
        "tabulated-summary-pharmacokinetics",
        "2.6.5",
        "Nonclinical tabulated summary: pharmacokinetics",
    ),
    _c(
        "written-summary-toxicology",
        "2.6.6",
        "Nonclinical written summary: toxicology",
        "toxicology written summary",
    ),
    _c("tabulated-summary-toxicology", "2.6.7", "Nonclinical tabulated summary: toxicology"),
    _c(
        "summary-biopharmaceutics",
        "2.7.1",
        "Summary of biopharmaceutic studies",
        "biopharmaceutics summary",
    ),
    _c(
        "summary-clinical-pharmacology",
        "2.7.2",
        "Summary of clinical pharmacology studies",
        "clinical pharmacology summary",
    ),
    _c(
        "clinical-efficacy-summary",
        "2.7.3",
        "Summary of clinical efficacy",
        "summary of clinical efficacy",
        "efficacy summary",
    ),
    _c(
        "clinical-safety-summary",
        "2.7.4",
        "Summary of clinical safety",
        "summary of clinical safety",
        "safety summary",
    ),
    _c("clinical-literature-references", "2.7.5", "Literature references (clinical summary)"),
    _c("study-synopses", "2.7.6", "Synopses of individual studies", "synopsis", "synopses"),
    _c(
        "drug-substance",
        "3.2.S",
        "Drug substance (quality body of data)",
        "api",
        "cmc drug substance",
    ),
    _c("drug-product", "3.2.P", "Drug product (quality body of data)", "cmc drug product"),
    _c(
        "stability-data-drug-substance",
        "3.2.S.7",
        "Drug substance stability",
        "stability data",
        title="Stability",
        note="Drug substance stability is 3.2.S.7; drug product stability is 3.2.P.8.",
    ),
    _c(
        "stability-data-drug-product",
        "3.2.P.8",
        "Drug product stability",
        "stability data",
        title="Stability",
    ),
    _c("quality-literature-references", "3.3", "Literature references (Module 3)"),
    _c(
        "study-report-pharmacology",
        "4.2.1",
        "Nonclinical study report: pharmacology",
        "pharmacology study report",
    ),
    _c(
        "study-report-pharmacokinetics",
        "4.2.2",
        "Nonclinical study report: pharmacokinetics",
        "pk study report",
    ),
    _c(
        "study-report-toxicology",
        "4.2.3",
        "Nonclinical study report: toxicology",
        "toxicology study report",
    ),
    _c(
        "study-report-single-dose-toxicity",
        "4.2.3.1",
        "Single-dose toxicity study report",
        title="Single-dose toxicity",
    ),
    _c(
        "study-report-repeat-dose-toxicity",
        "4.2.3.2",
        "Repeat-dose toxicity study report",
        title="Repeat-dose toxicity",
    ),
    _c("study-report-genotoxicity", "4.2.3.3", "Genotoxicity study report", title="Genotoxicity"),
    _c(
        "study-report-carcinogenicity",
        "4.2.3.4",
        "Carcinogenicity study report",
        title="Carcinogenicity",
    ),
    _c(
        "study-report-reproductive-toxicity",
        "4.2.3.5",
        "Reproductive and developmental toxicity study report",
        title="Reproductive and developmental toxicity",
    ),
    _c("nonclinical-literature-references", "4.3", "Literature references (Module 4)"),
    _c(
        "clinical-tabular-listing",
        "5.2",
        "Tabular listing of all clinical studies",
        "tabular listing",
    ),
    _c("biopharmaceutic-study-report", "5.3.1", "Biopharmaceutic study report"),
    _c(
        "pk-human-biomaterials-study-report",
        "5.3.2",
        "Pharmacokinetic study using human biomaterials",
    ),
    _c("human-pk-study-report", "5.3.3", "Human pharmacokinetic study report"),
    _c("human-pd-study-report", "5.3.4", "Human pharmacodynamic study report"),
    _c(
        "csr",
        "5.3.5",
        "Clinical study report (efficacy and safety)",
        "clinical study report",
        "study report",
        "clinical study report csr",
    ),
    _c(
        "csr-controlled",
        "5.3.5.1",
        "Controlled clinical study report pertinent to the claimed indication",
        title="Study reports of controlled clinical studies pertinent to the claimed indication",
    ),
    _c(
        "csr-uncontrolled",
        "5.3.5.2",
        "Uncontrolled clinical study report",
        title="Study reports of uncontrolled clinical studies",
    ),
    _c(
        "integrated-analysis",
        "5.3.5.3",
        "Integrated analyses (ISS, ISE)",
        "iss",
        "ise",
        title="Reports of analyses of data from more than one study",
    ),
    _c("postmarketing-report", "5.3.6", "Post-marketing experience reports"),
    _c(
        "crf-and-listings",
        "5.3.7",
        "Case report forms and individual patient listings",
        "crf",
        "patient listings",
    ),
    _c("clinical-literature", "5.4", "Literature references (Module 5)"),
    _c(
        "regional-administrative",
        "1",
        "Regional administrative information and labeling",
        "module 1",
        "labeling",
        "cover letter",
        "forms",
        note="Module 1 content is region specific and is not defined by ICH M4.",
    ),
)


def normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def resolve(query: str, std: Standard | None = None) -> list[ContentType]:
    """Exact key or alias first; then every entry whose key, label or alias contains the query."""
    q = normalise(query)
    if not q:
        return []

    def names(c: ContentType) -> list[str]:
        return [normalise(c.key), normalise(c.label), *(normalise(a) for a in c.aliases)]

    exact = [c for c in CONTENT_TYPES if q in names(c)]
    if exact:
        return exact
    return [c for c in CONTENT_TYPES if any(q in n for n in names(c))]


def describe(entry: ContentType, std: Standard | None = None) -> dict[str, Any]:
    std = std or load_standard("ich-m4")
    sec = std.by_id().get(entry.section)
    chain: list[str] = []
    node = sec
    by_id = std.by_id()
    while node is not None:
        chain.append(node.id)
        node = by_id.get(node.parent) if node.parent else None
    module = entry.section.split(".")[0]
    return {
        "content_type": entry.key,
        "label": entry.label,
        "module": f"Module {module}",
        "section": entry.section,
        "section_title": sec.title if sec else entry.title,
        "in_ich_m4_standard": sec is not None,
        "path": list(reversed(chain)),
        "citation": std.effective_citation(sec) if sec else f"ICH M4 section {entry.section}",
        "note": entry.note,
    }


def list_content_types() -> list[dict[str, Any]]:
    std = load_standard("ich-m4")
    return [describe(c, std) for c in CONTENT_TYPES]
