# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Path safety. Every user or tool-supplied path is confined to a base directory."""

from __future__ import annotations

from pathlib import Path


class PathTraversalError(ValueError):
    """A path resolved outside the allowed base directory."""


def resolve_within(base: Path | str, candidate: Path | str) -> Path:
    """Resolve ``candidate`` against ``base`` and require it to stay inside ``base``.

    Absolute candidates are accepted only if they are already inside ``base``.
    Symlinks are resolved before the check.
    """
    base_path = Path(base).resolve()
    cand = Path(candidate)
    target = cand if cand.is_absolute() else base_path / cand
    resolved = target.resolve()
    try:
        resolved.relative_to(base_path)
    except ValueError as exc:
        raise PathTraversalError(f"path escapes project directory: {candidate}") from exc
    return resolved
