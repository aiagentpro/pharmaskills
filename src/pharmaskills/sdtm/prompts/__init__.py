# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Prompt templates (YAML). Prompts live here, never inline in code."""

from __future__ import annotations

from importlib import resources
from string import Template
from typing import Any

import yaml


def load_prompt(name: str) -> dict[str, str]:
    path = resources.files("pharmaskills.sdtm.prompts") / f"{name}.yaml"
    data: dict[str, str] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data


def render(name: str, **values: Any) -> tuple[str, str]:
    """Return (system, user) with ``$placeholders`` substituted."""
    p = load_prompt(name)
    sub = {k: str(v) for k, v in values.items()}
    return Template(p["system"]).safe_substitute(sub), Template(p["user"]).safe_substitute(sub)
