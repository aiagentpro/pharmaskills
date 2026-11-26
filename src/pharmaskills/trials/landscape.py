# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Competitive landscape: group trials by sponsor, mechanism, phase and status."""

from __future__ import annotations

import csv
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from pharmaskills.trials.studies import Study, phase_rank

UNASSIGNED = "Unassigned (needs review)"
MIN_TRIALS = 10
CSV_COLUMNS = [
    "nct_id",
    "nct_link",
    "title",
    "sponsor",
    "mechanism",
    "phase",
    "status",
    "start_date",
    "completion_date",
    "enrollment",
    "group",
    "readout",
]


def assign_mechanism(study: Study, mapping: dict[str, str]) -> str:
    if study.mechanism:
        return study.mechanism
    names = " ".join(study.interventions + [study.title]).lower()
    for keyword, label in mapping.items():
        if keyword in names:
            return label
    return UNASSIGNED


def _readout(study: Study, as_of: date) -> str:
    if study.completion_date is None:
        return "no completion date"
    return "upcoming" if study.completion_date >= as_of else "past"


def _tally(values: list[str]) -> list[dict[str, Any]]:
    counts = Counter(values)
    return [
        {"name": k, "trials": v} for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


def build_landscape(
    studies: list[Study],
    mapping: dict[str, str] | None = None,
    as_of: date | None = None,
    min_trials: int = MIN_TRIALS,
) -> dict[str, Any]:
    """Group studies; withdrawn trials are separated from the active landscape."""
    mapping = mapping or {}
    today = as_of or date.today()
    invalid = [s.nct_id for s in studies if not s.valid_nct]
    valid = [s for s in studies if s.valid_nct]
    rows: list[dict[str, Any]] = []
    for s in valid:
        withdrawn = s.status_code == "WITHDRAWN"
        rows.append(
            {
                "nct_id": s.nct_id,
                "nct_link": s.link,
                "title": s.title,
                "sponsor": s.sponsor or "Not stated",
                "mechanism": assign_mechanism(s, mapping),
                "phase": s.phase,
                "status": s.status_code or "UNKNOWN",
                "start_date": s.start_raw,
                "completion_date": s.completion_raw,
                "enrollment": s.enrollment if s.enrollment is not None else "",
                "group": "withdrawn" if withdrawn else "active",
                "readout": "withdrawn" if withdrawn else _readout(s, today),
            }
        )
    active = [r for r in rows if r["group"] == "active"]
    withdrawn_rows = [r for r in rows if r["group"] == "withdrawn"]
    phases = _tally([r["phase"] for r in active])
    phases.sort(key=lambda d: (phase_rank(d["name"]), d["name"]))
    upcoming = sorted(
        (r for r in active if r["readout"] == "upcoming"),
        key=lambda r: (r["completion_date"], r["nct_id"]),
    )
    sponsors: dict[str, list[str]] = {}
    for r in active:
        sponsors.setdefault(r["sponsor"], []).append(r["nct_id"])
    warnings: list[str] = []
    if len(valid) < min_trials:
        warnings.append(
            f"only {len(valid)} trials returned; at least {min_trials} are expected for a "
            "common indication. Broaden the search or state the limitation."
        )
    if invalid:
        warnings.append(f"{len(invalid)} record(s) with an invalid NCT id were excluded")
    unassigned = sum(1 for r in active if r["mechanism"] == UNASSIGNED)
    if unassigned:
        warnings.append(f"{unassigned} active trial(s) have no mechanism assigned; review them")
    return {
        "as_of": today.isoformat(),
        "total_studies": len(valid),
        "active_studies": len(active),
        "withdrawn_studies": len(withdrawn_rows),
        "invalid_nct_ids": invalid,
        "meets_minimum": len(valid) >= min_trials,
        "by_sponsor": _tally([r["sponsor"] for r in active]),
        "by_mechanism": _tally([r["mechanism"] for r in active]),
        "by_phase": phases,
        "by_status": _tally([r["status"] for r in active]),
        "upcoming_readouts": [
            {
                "nct_id": r["nct_id"],
                "completion_date": r["completion_date"],
                "phase": r["phase"],
                "sponsor": r["sponsor"],
            }
            for r in upcoming
        ],
        "withdrawn": withdrawn_rows,
        "programs": rows,
        "warnings": warnings,
    }


def write_programs_csv(report: dict[str, Any], path: Path | str) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for row in report["programs"]:
            w.writerow({k: row[k] for k in CSV_COLUMNS})
    return p
