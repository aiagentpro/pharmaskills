# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Skill registry built from SKILL.md frontmatter. Reused by lifecycle-navigator and MCP."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from pharmaskills.skilltools.frontmatter import FrontmatterError, parse_skill_file

STAGES = [
    "discovery",
    "preclinical",
    "clinical",
    "clinical-data",
    "regulatory",
    "safety",
    "cmc",
    "quality",
    "medical-commercial",
    "all",
]
# Program milestones in order; ``metadata.lifecycle: [start, end]`` names the span a skill covers.
MILESTONES = [
    "target",
    "candidate",
    "ind",
    "phase-1",
    "phase-2",
    "phase-3",
    "filing",
    "approval",
    "post-market",
]


class SkillInfo(BaseModel):
    id: str
    description: str = ""
    stage: str = ""
    tier: int = 0
    standards: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    inputs: list[str] = Field(default_factory=list)
    outputs: list[str] = Field(default_factory=list)
    min_version: str = ""
    path: str = ""


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the directory that contains ``skills/`` (the repository root)."""
    here = (start or Path.cwd()).resolve()
    for folder in [here, *here.parents]:
        if (folder / "skills").is_dir() and (folder / "pyproject.toml").is_file():
            return folder
    return here


def packaged_skills_dir() -> Path:
    """Skills shipped inside the wheel (``pharmaskills/_skills``)."""
    return Path(__file__).resolve().parents[1] / "_skills"


def skills_dir(root: Path | None = None) -> Path:
    base = (root or find_repo_root()) / "skills"
    if root is None and not base.is_dir() and packaged_skills_dir().is_dir():
        return packaged_skills_dir()
    return base


def list_skill_dirs(root: Path | None = None) -> list[Path]:
    base = skills_dir(root)
    if not base.is_dir():
        return []
    return sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith("."))


def load_registry(root: Path | None = None) -> list[SkillInfo]:
    out: list[SkillInfo] = []
    for folder in list_skill_dirs(root):
        skill_md = folder / "SKILL.md"
        if not skill_md.is_file():
            continue
        try:
            doc = parse_skill_file(skill_md)
        except FrontmatterError:
            continue
        meta = doc.meta.get("metadata") or {}
        out.append(
            SkillInfo(
                id=str(doc.meta.get("name", folder.name)),
                description=str(doc.meta.get("description", "")),
                stage=str(meta.get("stage", "")),
                tier=int(meta.get("tier", 0) or 0),
                standards=[str(s) for s in meta.get("standards", []) or []],
                tools=[str(s) for s in meta.get("tools", []) or []],
                inputs=[str(s) for s in meta.get("inputs", []) or []],
                outputs=[str(s) for s in meta.get("outputs", []) or []],
                min_version=str(meta.get("min_pharmaskills", "")),
                path=str(skill_md),
            )
        )
    return out
