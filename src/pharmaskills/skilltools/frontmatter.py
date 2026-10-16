# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""SKILL.md parsing: YAML frontmatter plus markdown body."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_FM = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)
_H2 = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


class FrontmatterError(ValueError):
    pass


@dataclass
class SkillDoc:
    path: Path
    meta: dict[str, Any]
    body: str
    headings: list[str] = field(default_factory=list)

    @property
    def body_lines(self) -> int:
        return len(self.body.splitlines())


def parse_skill_text(text: str, path: Path | None = None) -> SkillDoc:
    m = _FM.match(text)
    if not m:
        raise FrontmatterError("SKILL.md must start with YAML frontmatter between --- lines")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as exc:
        raise FrontmatterError(f"invalid YAML frontmatter: {exc}") from exc
    if not isinstance(meta, dict):
        raise FrontmatterError("frontmatter must be a mapping")
    body = m.group(2)
    headings = [h.strip() for h in _H2.findall(body)]
    return SkillDoc(path=path or Path("SKILL.md"), meta=meta, body=body, headings=headings)


def parse_skill_file(path: Path | str) -> SkillDoc:
    p = Path(path)
    return parse_skill_text(p.read_text(encoding="utf-8"), p)
