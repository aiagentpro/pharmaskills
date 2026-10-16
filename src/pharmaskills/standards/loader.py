# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Loader and validator for structure definitions (id, title, required, parent, citation)."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, ValidationError


class StandardError(ValueError):
    """A structure definition is missing, malformed or inconsistent."""


class Section(BaseModel):
    id: str
    title: str
    required: bool = True
    parent: str | None = None
    citation: str = ""


class Standard(BaseModel):
    id: str
    title: str
    version: str = ""
    citation_prefix: str = ""
    source_url: str = ""
    sections: list[Section] = Field(default_factory=list)

    def effective_citation(self, section: Section) -> str:
        if section.citation:
            return section.citation
        if self.citation_prefix:
            return f"{self.citation_prefix} section {section.id}"
        return ""

    def by_id(self) -> dict[str, Section]:
        return {s.id: s for s in self.sections}

    def required_ids(self) -> list[str]:
        return [s.id for s in self.sections if s.required]

    def children_of(self, parent_id: str | None) -> list[Section]:
        return [s for s in self.sections if s.parent == parent_id]

    def top_level(self) -> list[Section]:
        return self.children_of(None)

    def validate_consistency(self) -> None:
        ids = [s.id for s in self.sections]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise StandardError(f"{self.id}: duplicate section ids: {dupes}")
        known = set(ids)
        for s in self.sections:
            if s.parent is not None and s.parent not in known:
                raise StandardError(f"{self.id}: section {s.id} has unknown parent {s.parent}")
            if not self.effective_citation(s):
                raise StandardError(f"{self.id}: section {s.id} has no citation")
        if not self.sections:
            raise StandardError(f"{self.id}: no sections")


def _coerce(raw: object) -> dict[str, object]:
    if not isinstance(raw, dict):
        raise StandardError("structure file must be a mapping")
    for sec in raw.get("sections", []) or []:
        if isinstance(sec, dict) and "id" in sec:
            sec["id"] = str(sec["id"])
            if sec.get("parent") is not None:
                sec["parent"] = str(sec["parent"])
    return raw


def load_standard_file(path: Path | str) -> Standard:
    try:
        raw = yaml.safe_load(Path(path).read_text())
        std = Standard.model_validate(_coerce(raw))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise StandardError(f"cannot load {path}: {exc}") from exc
    std.validate_consistency()
    return std


def _data_dir() -> Path:
    return Path(str(resources.files("pharmaskills.standards") / "data"))


def list_standards() -> list[str]:
    return sorted(p.stem for p in _data_dir().glob("*.yaml"))


def load_standard(standard_id: str) -> Standard:
    path = _data_dir() / f"{standard_id}.yaml"
    if not path.is_file():
        raise StandardError(f"unknown standard {standard_id!r}; available: {list_standards()}")
    return load_standard_file(path)
