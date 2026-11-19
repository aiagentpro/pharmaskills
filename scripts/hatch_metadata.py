# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Hatch metadata hook: the package README with absolute image and link URLs (D59)."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any

from hatchling.metadata.plugin.interface import MetadataHookInterface


class ReadmeMetadataHook(MetadataHookInterface):  # type: ignore[misc]
    PLUGIN_NAME = "custom"

    def update(self, metadata: dict[str, Any]) -> None:
        root = Path(self.root)
        spec = importlib.util.spec_from_file_location(
            "pypi_readme", root / "scripts" / "pypi_readme.py"
        )
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        meta = (root / "src" / "pharmaskills" / "_meta.py").read_text(encoding="utf-8")
        found = re.search(r'VERSION = "([^"]+)"', meta)
        assert found, "VERSION not found in _meta.py"
        text = (root / "README.md").read_text(encoding="utf-8")
        metadata["readme"] = {
            "content-type": "text/markdown",
            "text": mod.absolutize(text, f"v{found.group(1)}"),
        }
