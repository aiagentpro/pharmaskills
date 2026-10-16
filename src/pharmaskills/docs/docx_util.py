# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic DOCX saving: fixed core properties and fixed zip entry timestamps."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

FIXED_STAMP = datetime(2025, 10, 1, 0, 0, 0)


def save_docx_deterministic(
    doc: Any, path: Path | str, stamp: datetime = FIXED_STAMP, author: str = "PharmaSkills"
) -> Path:
    """Save a python-docx document so identical content gives byte-identical files."""
    cp = doc.core_properties
    cp.created = cp.modified = cp.last_printed = stamp
    cp.author = cp.last_modified_by = author
    cp.revision = 1
    buf = io.BytesIO()
    doc.save(buf)
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    out = io.BytesIO()
    date_time = (stamp.year, stamp.month, stamp.day, stamp.hour, stamp.minute, stamp.second)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in sorted(src.infolist(), key=lambda i: i.filename):
            zi = zipfile.ZipInfo(info.filename, date_time=date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            dst.writestr(zi, src.read(info.filename))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(out.getvalue())
    return p
