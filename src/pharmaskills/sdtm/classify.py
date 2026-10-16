# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Heuristic classification of raw files to target SDTM domains (pipeline step 2, fallback).

The agent (or the configured model) refines this; the heuristic is deterministic and offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

FILE_HINTS: dict[str, list[str]] = {
    "DM": ["demog", "demo", "dm", "subject", "dm_form"],
    "AE": ["ae", "adverse", "event"],
    "CM": ["cm", "conmed", "con_med", "medic", "prior"],
    "VS": ["vs", "vital"],
    "LB": ["lb", "lab", "chem", "hemat"],
    "EX": ["ex", "dosing", "dose", "exposure", "study_drug"],
}
COLUMN_HINTS: dict[str, list[str]] = {
    "DM": ["brth", "dob", "birth", "sex", "gender", "race", "ethnic", "country", "ctry"],
    "AE": [
        "verbatim",
        "aeterm",
        "aetext",
        "onset",
        "sev",
        "serious",
        "sae",
        "causal",
        "outcome",
        "grade",
    ],
    "CM": ["med_name", "drug", "medication", "indic", "route", "cmtrt", "began", "stopped"],
    "VS": ["sysbp", "diabp", "pulse", "temp", "weight", "height", "systolic", "diastolic", "uom"],
    "LB": [
        "test_name",
        "lbtest",
        "gluc",
        "alt",
        "ast",
        "hgb",
        "wbc",
        "plat",
        "creat",
        "ref_low",
        "ref_high",
        "colldat",
        "samp",
    ],
    "EX": ["dose", "amt", "product", "exstdtc", "ex_start", "ex_end", "dose_from", "dose_to"],
}
AUXILIARY = {
    "consent": re.compile(r"consent|icf", re.I),
    "randomisation": re.compile(r"rand", re.I),
}


@dataclass
class Classification:
    file: str
    domain: str  # DM | AE | ... | AUX | unmapped
    confidence: float
    reason: str
    role: str = ""  # for auxiliary files

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def classify_file(name: str, columns: list[str]) -> Classification:
    for role, rx in AUXILIARY.items():
        if rx.search(name):
            return Classification(
                name, "AUX", 0.85, f"file name looks like a {role} form (used for DM lookups)", role
            )
    scores: dict[str, float] = {}
    low_name = name.lower()
    low_cols = [c.lower() for c in columns]
    for dom, hints in FILE_HINTS.items():
        s = sum(
            3.0 for h in hints if low_name == h or low_name.startswith(h + "_") or h == low_name
        )
        s += sum(1.0 for h in hints if len(h) > 3 and h in low_name)
        scores[dom] = s
    for dom, hints in COLUMN_HINTS.items():
        scores[dom] = scores.get(dom, 0.0) + sum(
            1.0 for h in hints if any(h in c for c in low_cols)
        )
    total = sum(scores.values())
    if total == 0:
        return Classification(name, "unmapped", 0.0, "no file name or column hints matched")
    best = max(scores, key=lambda d: (scores[d], d))
    conf = round(min(0.95, 0.4 + 0.6 * scores[best] / total), 2)
    return Classification(
        name, best, conf, f"hint scores {dict(sorted(scores.items()))}; best {best}"
    )


def classify_files(columns_by_file: dict[str, list[str]]) -> dict[str, Classification]:
    return {f: classify_file(f, cols) for f, cols in sorted(columns_by_file.items())}
