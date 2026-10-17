"""Shared fixtures: a factory for valid synthetic skills and repo-root helpers."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

# Typer forces a colour terminal when GITHUB_ACTIONS, FORCE_COLOR or PY_COLORS is set, which splits
# option names like ``--json`` with ANSI codes. Tests assert on plain help text, so unset them
# before any test module imports Typer.
for _var in ("GITHUB_ACTIONS", "FORCE_COLOR", "PY_COLORS"):
    os.environ.pop(_var, None)

REPO_ROOT = Path(__file__).resolve().parents[1]

SKILL_BODY = """\
## Purpose

Produce a toy artefact for tests.

## When to use / when not to use

Use for tests. Do not use for real submissions.

## Inputs

A text file.

## Workflow

1. Run `pharmaskills --version`.

## Output contract

Files in out/ with the draft banner and a provenance block.

## Verification

Run the deterministic checks and report pass or fail.

## Guardrails

Never fabricate. Insert the draft banner.

## References

See `references/note.md`.

## Examples

See examples/.
"""

CASE_TEMPLATE = {
    "id": "{sid}-{n}",
    "skill": "{sid}",
    "prompt": "do the thing",
    "checks": [{"type": "file_exists", "path": "out/result.md"}],
}


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def make_skill(tmp_path: Path) -> Callable[..., Path]:
    """Create a fully valid skill under ``tmp_path/skills`` plus its example; return its folder."""

    def _make(
        sid: str = "toy-skill",
        *,
        meta_overrides: dict | None = None,
        body: str | None = None,
        cases: int = 3,
        example: bool = True,
        adversarial: bool = True,
    ) -> Path:
        (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n")
        folder = tmp_path / "skills" / sid
        (folder / "references").mkdir(parents=True)
        (folder / "references" / "note.md").write_text("note\n")
        (folder / "evals" / "cases").mkdir(parents=True)
        (folder / "evals" / "fixtures").mkdir()
        meta = {
            "name": sid,
            "description": "Produce a toy artefact for tests. Use when testing the lint.",
            "license": "Apache-2.0",
            "metadata": {
                "stage": "clinical",
                "tier": 1,
                "standards": ["ICH E3"],
                "tools": ["pharmaskills docs banner"],
                "inputs": ["text"],
                "outputs": ["result.md"],
                "gxp_note": "Draft for qualified review. Not a validated system.",
                "min_pharmaskills": "0.1.0",
                "lifecycle": ["phase-1", "phase-3"],
            },
        }
        if meta_overrides:
            for key, value in meta_overrides.items():
                if key == "metadata":
                    meta["metadata"].update(value)
                elif value is None:
                    meta.pop(key, None)
                else:
                    meta[key] = value
        text = "---\n" + yaml.safe_dump(meta, sort_keys=False) + "---\n\n" + (body or SKILL_BODY)
        (folder / "SKILL.md").write_text(text)
        for n in range(cases):
            case = {
                "id": f"{sid}-{n:03d}",
                "skill": sid,
                "prompt": "do the thing",
                "checks": [{"type": "file_exists", "path": "out/result.md"}],
            }
            if adversarial and n == 0:
                case["tags"] = ["adversarial"]
            (folder / "evals" / "cases" / f"{n:03d}.yaml").write_text(yaml.safe_dump(case))
        if example:
            ex = tmp_path / "examples" / "clinical" / sid / "out"
            ex.mkdir(parents=True)
            (ex / "result.md").write_text("hello\n")
        return folder

    return _make
