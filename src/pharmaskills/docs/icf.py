# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Detect the elements of informed consent (21 CFR 50.25(a) and (b)) by phrase evidence."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from pharmaskills.docs.checks import document_headings
from pharmaskills.docs.reader import read_text


class IcfRulesError(ValueError):
    pass


@dataclass
class ElementRule:
    id: str
    kind: str
    citation: str
    label: str
    headings: list[str]
    groups: list[list[str]]


@dataclass
class IcfRules:
    elements: list[ElementRule]
    placebo_trigger: list[str]
    placebo_citation: str
    randomisation_groups: list[list[str]]
    chance_groups: list[list[str]]


def default_rules_path() -> Path:
    return Path(str(resources.files("pharmaskills.docs") / "data" / "icf_elements.yaml"))


def load_rules(path: Path | str | None = None) -> IcfRules:
    p = Path(path) if path else default_rules_path()
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
        elements = [
            ElementRule(
                id=str(e["id"]),
                kind=str(e["kind"]),
                citation=str(e["citation"]),
                label=str(e["label"]),
                headings=[str(h) for h in e.get("headings", [])],
                groups=[[str(x) for x in g] for g in e["groups"]],
            )
            for e in raw["elements"]
        ]
        pl = raw["placebo"]
        rules = IcfRules(
            elements,
            [str(t) for t in pl["trigger"]],
            str(pl["citation"]),
            [[str(x) for x in g] for g in pl["randomisation_groups"]],
            [[str(x) for x in g] for g in pl["chance_groups"]],
        )
    except (OSError, yaml.YAMLError, KeyError, TypeError) as exc:
        raise IcfRulesError(f"cannot load ICF rules {p}: {exc}") from exc
    return rules


def _find(text: str, phrase: str) -> re.Match[str] | None:
    if phrase.startswith("re:"):
        try:
            return re.search(phrase[3:], text, re.I)
        except re.error as exc:
            raise IcfRulesError(f"invalid regular expression {phrase!r}: {exc}") from exc
    return re.search(re.escape(phrase), text, re.I)


def _snippet(text: str, m: re.Match[str], width: int = 70) -> tuple[str, int]:
    lo, hi = max(0, m.start() - width), min(len(text), m.end() + width)
    line = text.count("\n", 0, m.start()) + 1
    return " ".join(text[lo:hi].split()), line


def _group_hits(text: str, groups: list[list[str]]) -> list[dict[str, Any]] | None:
    """Return one evidence record per group, or None when any group has no hit."""
    evidence: list[dict[str, Any]] = []
    for group in groups:
        found: dict[str, Any] | None = None
        for phrase in group:
            m = _find(text, phrase)
            if m:
                snip, line = _snippet(text, m)
                found = {"type": "phrase", "match": m.group(0), "line": line, "snippet": snip}
                break
        if found is None:
            return None
        evidence.append(found)
    return evidence


@dataclass
class IcfReport:
    document: str
    elements: list[dict[str, Any]] = field(default_factory=list)
    additional_checks: list[dict[str, Any]] = field(default_factory=list)

    @property
    def missing_basic(self) -> list[str]:
        return [e["id"] for e in self.elements if e["kind"] == "basic" and not e["present"]]

    @property
    def passed(self) -> bool:
        failed_extra = any(not c["present"] for c in self.additional_checks)
        return not self.missing_basic and not failed_extra

    def to_dict(self) -> dict[str, Any]:
        return {
            "document": self.document,
            "passed": self.passed,
            "missing_basic": self.missing_basic,
            "missing_additional": [
                e["id"] for e in self.elements if e["kind"] == "additional" and not e["present"]
            ],
            "elements": self.elements,
            "additional_checks": self.additional_checks,
            "note": (
                "Detection is by wording evidence only. Additional elements (b) apply "
                "'when appropriate'; element (a)(6) applies to research of more than minimal "
                "risk. A qualified person must judge adequacy."
            ),
        }


def check_icf(path: Path | str, rules: IcfRules | None = None) -> IcfReport:
    rules = rules or load_rules()
    p = Path(path)
    text = read_text(p)
    try:
        headings = [h.lower() for h in document_headings(p)]
    except ValueError:
        headings = []
    report = IcfReport(document=p.name)
    for el in rules.elements:
        evidence: list[dict[str, Any]] = []
        head_hit = next((h for h in headings if any(k.lower() in h for k in el.headings)), None)
        phrase_ev = _group_hits(text, el.groups)
        if phrase_ev:
            evidence = phrase_ev
        elif head_hit:
            evidence = [{"type": "heading", "match": head_hit, "line": 0, "snippet": head_hit}]
        report.elements.append(
            {
                "id": el.id,
                "kind": el.kind,
                "citation": el.citation,
                "label": el.label,
                "present": bool(evidence),
                "evidence": evidence,
            }
        )
    trig = next((m for t in rules.placebo_trigger if (m := _find(text, t))), None)
    if trig is not None:
        rand = _group_hits(text, rules.randomisation_groups)
        chance = _group_hits(text, rules.chance_groups)
        ev = (rand or []) + (chance or [])
        report.additional_checks.append(
            {
                "id": "placebo_randomisation",
                "citation": rules.placebo_citation,
                "label": "Placebo design: explanation of randomisation and chance of placebo",
                "present": rand is not None and chance is not None,
                "randomisation_explained": rand is not None,
                "chance_explained": chance is not None,
                "evidence": ev,
            }
        )
    return report
