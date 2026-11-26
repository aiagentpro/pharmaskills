# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Draft banner and provenance block (PRD s13). Inserted into every generated document."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from pharmaskills._meta import DISPLAY_NAME, VERSION

BANNER_TEMPLATE = (
    "DRAFT - generated with {name} {version} on {date}. "
    "For review by qualified personnel only.\n"
    "Not validated GxP software output. Not medical, legal or regulatory advice. "
    "Verify all content against source data and current guidance before use."
)

# Matches any rendered banner regardless of version and date.
BANNER_REGEX = re.compile(
    r"DRAFT - generated with .+ on .+\. For review by qualified personnel only\.\s+"
    r"Not validated GxP software output\. Not medical, legal or regulatory advice\. "
    r"Verify all content against source data and current guidance before use\."
)

PROVENANCE_HEADING = "Provenance"


def banner_text(version: str = VERSION, on: date | None = None, name: str = DISPLAY_NAME) -> str:
    return BANNER_TEMPLATE.format(name=name, version=version, date=(on or date.today()).isoformat())


_QUOTE_PREFIX = re.compile(r"^[ \t]*>[ \t]?", re.MULTILINE)


def has_banner(text: str) -> bool:
    """True if the banner appears, also when rendered inside a markdown blockquote."""
    return BANNER_REGEX.search(_QUOTE_PREFIX.sub("", text)) is not None


@dataclass
class Provenance:
    skill: str
    skill_version: str = VERSION
    model: str = ""
    on: date | None = None
    inputs: Sequence[str] = field(default_factory=list)
    verification: str = "not run"

    def lines(self) -> list[str]:
        when = (self.on or date.today()).isoformat()
        return [
            f"Skill: {self.skill} {self.skill_version}",
            f"Model: {self.model or 'unknown'}",
            f"Date: {when}",
            f"Inputs: {', '.join(self.inputs) if self.inputs else 'none supplied'}",
            f"Verification: {self.verification}",
        ]

    def to_markdown(self) -> str:
        body = "\n".join(f"- {line}" for line in self.lines())
        return f"## {PROVENANCE_HEADING}\n\n{body}\n"


def inject_markdown(
    body: str, provenance: Provenance, version: str = VERSION, on: date | None = None
) -> str:
    """Return markdown with the banner first and the provenance block last. Idempotent."""
    out = body
    if not has_banner(out):
        out = f"> {banner_text(version, on).replace(chr(10), chr(10) + '> ')}\n\n{out}"
    if f"## {PROVENANCE_HEADING}" not in out:
        out = out.rstrip() + "\n\n" + provenance.to_markdown()
    return out
