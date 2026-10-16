# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Logging that is safe on confidential data: paths and counts, never record values."""

from __future__ import annotations

import logging

from pharmaskills._meta import NAME

_CONFIGURED = False


def get_logger(name: str | None = None) -> logging.Logger:
    global _CONFIGURED
    if not _CONFIGURED:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        root = logging.getLogger(NAME)
        root.addHandler(handler)
        root.setLevel(logging.WARNING)
        root.propagate = False
        _CONFIGURED = True
    return logging.getLogger(f"{NAME}.{name}" if name else NAME)


def set_verbosity(verbose: int) -> None:
    """0 warning, 1 info, 2 debug. Debug may include more detail but still avoids record values."""
    get_logger()
    level = {0: logging.WARNING, 1: logging.INFO}.get(verbose, logging.DEBUG)
    logging.getLogger(NAME).setLevel(level)


def describe_frame(path: str, rows: int, cols: int) -> str:
    """Counts-only description of a data file for log lines."""
    return f"{path}: {rows} rows x {cols} columns"
