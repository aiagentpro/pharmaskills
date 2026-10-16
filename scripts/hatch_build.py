# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Hatch build hook: ship skills (SKILL.md, references, templates, scripts) in the wheel.

The dev layout ``skills/`` is unchanged; files appear under ``pharmaskills/_skills/<id>/``.
``evals/`` and ``examples/`` are never included.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface

ENTRIES = ("SKILL.md", "references", "templates", "scripts")


class SkillsBuildHook(BuildHookInterface):  # type: ignore[misc]
    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        if self.target_name != "wheel":
            return
        root = Path(self.root) / "skills"
        if not root.is_dir():
            return
        force: dict[str, str] = build_data.setdefault("force_include", {})
        for skill in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
            for entry in ENTRIES:
                item = skill / entry
                files = [item] if item.is_file() else sorted(item.rglob("*"))
                for f in files:
                    if not f.is_file() or "__pycache__" in f.parts or f.name.startswith("."):
                        continue
                    rel = f.relative_to(root).as_posix()
                    force[str(f)] = f"pharmaskills/_skills/{rel}"
