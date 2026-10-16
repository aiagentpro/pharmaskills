# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Pharmacovigilance helpers: case model, ICH E2D criteria, E2A seriousness, expectedness,
MedDRA hook and ICH E2B(R3) ICSR build and validation.

All code here is deterministic: no network, no model calls. Reporting decisions and timelines
remain the responsibility of the user.
"""

from __future__ import annotations

SAFETY_NOTE = (
    "PharmaSkills output does not replace the user's regulatory reporting obligations and "
    "timelines (for example 15-day expedited reports). A qualified person must assess and "
    "submit every case."
)
