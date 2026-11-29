# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Never silently overwrite generated files: previous versions move to ``.history/``."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

HISTORY_DIR = ".history"


def archive_existing(path: Path | str) -> Path | None:
    """Move an existing file into ``<dir>/.history/<name>.<UTC timestamp>``; return the new path."""
    p = Path(path)
    if not p.exists():
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    dest_dir = p.parent / HISTORY_DIR
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{p.name}.{stamp}"
    n = 1
    while dest.exists():  # same clock tick (coarse on Windows): never overwrite an archive
        dest = dest_dir / f"{p.name}.{stamp}-{n}"
        n += 1
    shutil.move(str(p), dest)
    return dest


def safe_write_bytes(path: Path | str, data: bytes) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    archive_existing(p)
    p.write_bytes(data)
    return p


def safe_write_text(path: Path | str, text: str) -> Path:
    return safe_write_bytes(path, text.encode("utf-8"))
