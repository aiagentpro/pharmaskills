#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Stage the publishable npm launcher package into dist/npm/.

The version and agent table are generated from ``src/pharmaskills/_meta.py`` and
``src/pharmaskills/data/agents.yaml`` so nothing is hand-edited. Run from anywhere:

    uv run python scripts/build_npm_package.py [--out dist/npm]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
NPM_SRC = ROOT / "npm"
ENTRIES = ("SKILL.md", "references", "templates", "scripts")
MCP_NAME = "io.github.aiagentpro/pharmaskills"
REPO_URL = "https://github.com/aiagentpro/pharmaskills"


def read_meta() -> dict[str, str]:
    text = (ROOT / "src" / "pharmaskills" / "_meta.py").read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for key in ("NAME", "VERSION", "TAGLINE"):
        m = re.search(rf'^{key} = "([^"]+)"', text, re.MULTILINE)
        if not m:
            raise SystemExit(f"{key} not found in _meta.py")
        out[key] = m.group(1)
    return out


def read_agents() -> dict[str, dict[str, str]]:
    raw = yaml.safe_load((ROOT / "src" / "pharmaskills" / "data" / "agents.yaml").read_text())
    return {str(k): {str(s): str(p) for s, p in v.items()} for k, v in raw["agents"].items()}


def package_json(meta: dict[str, str]) -> dict[str, Any]:
    return {
        "name": meta["NAME"],
        "version": meta["VERSION"],
        "description": meta["TAGLINE"]
        + " Launcher for the PyPI package: runs the pinned version through uvx or pipx.",
        "license": "Apache-2.0",
        # Ownership marker for the official MCP Registry listing (server.json, D63).
        "mcpName": MCP_NAME,
        "bin": {meta["NAME"]: "bin/pharmaskills.js"},
        "files": ["bin/", "skills/", ".claude-plugin/", "README.md", "LICENSE", "NOTICE"],
        "engines": {"node": ">=18"},
        "repository": {"type": "git", "url": f"git+{REPO_URL}.git"},
        "homepage": REPO_URL,
        "bugs": {"url": f"{REPO_URL}/issues"},
        "keywords": [
            "pharma", "drug-development", "clinical-trials", "cdisc", "sdtm", "define-xml",
            "pharmacovigilance", "regulatory", "agent-skills", "mcp", "claude-code", "ai-agents",
        ],
        "publishConfig": {"access": "public", "provenance": True},
    }


def render_launcher(version: str, agents: dict[str, dict[str, str]]) -> str:
    text = (NPM_SRC / "bin" / "pharmaskills.js").read_text(encoding="utf-8")
    text = text.replace("__PHARMASKILLS_VERSION__", version, 1)
    text = text.replace("__PHARMASKILLS_AGENTS__", json.dumps(agents, indent=2, sort_keys=True), 1)
    if "__PHARMASKILLS_" in text.split("GENERATED", 1)[1].split("*/", 1)[1]:
        raise SystemExit("launcher still contains unreplaced placeholders")
    return text


def copy_skills(dest: Path) -> int:
    count = 0
    for skill in sorted((ROOT / "skills").iterdir()):
        if not skill.is_dir() or skill.name.startswith("."):
            continue
        for entry in ENTRIES:
            src = skill / entry
            if src.is_file():
                files = [src]
            elif src.is_dir():
                files = [p for p in sorted(src.rglob("*")) if p.is_file()]
            else:
                continue
            for f in files:
                if "__pycache__" in f.parts or f.name.startswith("."):
                    continue
                out = dest / skill.name / f.relative_to(skill)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, out)
        count += 1
    return count


def build(out: Path | None = None) -> Path:
    target = (out or ROOT / "dist" / "npm").resolve()
    if target.exists():
        shutil.rmtree(target)
    (target / "bin").mkdir(parents=True)
    meta = read_meta()
    (target / "package.json").write_text(
        json.dumps(package_json(meta), indent=2) + "\n", encoding="utf-8"
    )
    launcher = target / "bin" / "pharmaskills.js"
    launcher.write_text(render_launcher(meta["VERSION"], read_agents()), encoding="utf-8")
    launcher.chmod(0o755)
    shutil.copy2(NPM_SRC / "README.md", target / "README.md")
    for name in ("LICENSE", "NOTICE"):
        shutil.copy2(ROOT / name, target / name)
    shutil.copytree(ROOT / ".claude-plugin", target / ".claude-plugin")
    copy_skills(target / "skills")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=None, help="Output folder (default dist/npm).")
    args = parser.parse_args()
    out = build(args.out)
    print(f"staged npm package at {out}")


if __name__ == "__main__":
    main()
