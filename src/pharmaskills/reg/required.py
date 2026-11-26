# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Required nonclinical studies by modality and clinical stage (ICH M3(R2) and companions).

The table lives in ``reg/data/required_studies.yaml``; this module loads it, validates the
inputs and selects the cumulative set of studies due by a stage. Pure and deterministic.
"""

from __future__ import annotations

from functools import lru_cache
from importlib import resources
from typing import Any

import yaml

MODALITIES = ("small-molecule", "biologic", "oncology")
STAGES = ("first-in-human", "phase2", "phase3", "marketing")


class RequiredStudiesError(ValueError):
    """An input value is not recognised or the data table is malformed."""


@lru_cache(maxsize=1)
def load_table() -> dict[str, Any]:
    text = (resources.files("pharmaskills.reg") / "data" / "required_studies.yaml").read_text(
        encoding="utf-8"
    )
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or not data.get("studies"):
        raise RequiredStudiesError("required_studies.yaml is malformed")
    return dict(data)


def repeat_dose_duration(
    modality: str, duration_weeks: float, table: dict[str, Any]
) -> dict[str, Any]:
    """Minimum repeat-dose toxicology durations supporting a clinical trial of the given length."""
    rule = table["repeat_dose"][modality]
    floor = float(rule["floor_weeks"])
    chronic_rod = float(rule["chronic_rodent_weeks"])
    chronic_non = float(rule["chronic_nonrodent_weeks"])
    if duration_weeks > chronic_rod and modality != "oncology":
        rodent, non_rodent = chronic_rod, chronic_non
    elif modality == "oncology":
        rodent = non_rodent = max(floor, min(float(duration_weeks), chronic_rod))
    else:
        rodent = non_rodent = max(floor, float(duration_weeks))
    return {
        "clinical_duration_weeks": duration_weeks,
        "rodent_weeks": rodent,
        "nonrodent_weeks": non_rodent,
        "species": rule["species"],
        "citation": rule["citation"],
        "uncertain": bool(rule.get("uncertain", False)),
        "note": rule.get("note", ""),
    }


def required_studies(
    modality: str, stage: str, duration_weeks: float | None = None
) -> dict[str, Any]:
    """Studies due on or before ``stage`` for ``modality``, with citations and flags."""
    table = load_table()
    if modality not in MODALITIES:
        raise RequiredStudiesError(f"unknown modality {modality!r}; use one of {list(MODALITIES)}")
    if stage not in STAGES:
        raise RequiredStudiesError(f"unknown stage {stage!r}; use one of {list(STAGES)}")
    if duration_weeks is not None and duration_weeks <= 0:
        raise RequiredStudiesError("duration-weeks must be positive")
    order = {s: i for i, s in enumerate(STAGES)}
    rows: list[dict[str, Any]] = []
    for entry in table["studies"]:
        if modality not in entry["modalities"]:
            continue
        due = str(entry["first_required"])
        if order[due] > order[stage]:
            continue
        rows.append(
            {
                "id": entry["id"],
                "study": entry["study"],
                "category": entry["category"],
                "due_by": due,
                "citation": entry["citation"],
                "uncertain": bool(entry.get("uncertain", False)),
                "note": entry.get("note", ""),
            }
        )
    repeat = (
        repeat_dose_duration(modality, duration_weeks, table)
        if duration_weeks is not None
        else None
    )
    return {
        "modality": modality,
        "stage": stage,
        "duration_weeks": duration_weeks,
        "studies": rows,
        "repeat_dose": repeat,
        "species_rule": table["repeat_dose"][modality]["species"],
        "uncertain_cells": [r["id"] for r in rows if r["uncertain"]],
        "caveat": table["caveat"],
    }
