# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Load and normalise ClinicalTrials.gov study records (connector output or raw API v2 JSON)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

NCT_RE = re.compile(r"^NCT\d{8}$")
CT_GOV_STUDY_URL = "https://clinicaltrials.gov/study/"
DAYS_PER_MONTH = 30.4375

_PHASE_ORDER = [
    "Early Phase 1",
    "Phase 1",
    "Phase 1/2",
    "Phase 2",
    "Phase 2/3",
    "Phase 3",
    "Phase 4",
]
PHASE_NOT_STATED = "Not applicable or not stated"
_PHASE_TOKENS = {
    "EARLY_PHASE1": "EARLY1",
    "EARLYPHASE1": "EARLY1",
    "PHASE0": "EARLY1",
    "PHASE1": "1",
    "PHASE2": "2",
    "PHASE3": "3",
    "PHASE4": "4",
}


class StudyInputError(ValueError):
    """The studies file cannot be read or has an unknown layout."""


@dataclass
class Study:
    nct_id: str
    title: str = ""
    sponsor: str = ""
    status_code: str = ""
    phase: str = PHASE_NOT_STATED
    conditions: list[str] = field(default_factory=list)
    interventions: list[str] = field(default_factory=list)
    enrollment: int | None = None
    start_date: date | None = None
    completion_date: date | None = None
    start_raw: str = ""
    completion_raw: str = ""
    site_count: int | None = None
    countries: list[str] = field(default_factory=list)
    eligibility: str = ""
    mechanism: str = ""
    has_results: bool = False

    @property
    def link(self) -> str:
        return f"{CT_GOV_STUDY_URL}{self.nct_id}"

    @property
    def valid_nct(self) -> bool:
        return bool(NCT_RE.match(self.nct_id))


def normalise_phase(value: Any) -> str:
    """Map API enums, lists and free text to one label: ``Phase 1/2``, ``Phase 3`` ..."""
    items: list[str]
    if value is None or value == "":
        return PHASE_NOT_STATED
    if isinstance(value, str):
        items = [v for v in re.split(r"[/,;|]+", value) if v.strip()]
    else:
        items = [str(v) for v in value]
    nums: list[str] = []
    early = False
    for raw in items:
        key = re.sub(r"[\s_\-]+", "", raw.upper())
        key = _PHASE_TOKENS.get(key, key.replace("PHASE", ""))
        if key in ("EARLY1", "EARLY", "0"):
            early = True
        elif key in ("1", "I"):
            nums.append("1")
        elif key in ("2", "II"):
            nums.append("2")
        elif key in ("3", "III"):
            nums.append("3")
        elif key in ("4", "IV"):
            nums.append("4")
    if early and not nums:
        return "Early Phase 1"
    uniq = sorted(set(nums))
    if not uniq:
        return PHASE_NOT_STATED
    return "Phase " + "/".join(uniq)


def phase_rank(label: str) -> int:
    return _PHASE_ORDER.index(label) if label in _PHASE_ORDER else len(_PHASE_ORDER)


def parse_date(text: str | None, end: bool = False) -> date | None:
    """Parse ``YYYY-MM-DD`` or ``YYYY-MM`` (mapped to the first or, when ``end``, last day)."""
    if not text:
        return None
    m = re.match(r"^(\d{4})-(\d{2})(?:-(\d{2}))?$", str(text).strip())
    if not m:
        return None
    year, month = int(m.group(1)), int(m.group(2))
    try:
        if m.group(3):
            return date(year, month, int(m.group(3)))
        if end:
            nxt = date(year + (month == 12), month % 12 + 1, 1)
            return date.fromordinal(nxt.toordinal() - 1)
        return date(year, month, 1)
    except ValueError:
        return None


def _as_int(value: Any) -> int | None:
    try:
        if value is None or isinstance(value, bool):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _from_raw(raw: dict[str, Any]) -> Study:
    p = raw.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    design = p.get("designModule", {})
    locs = p.get("contactsLocationsModule", {}).get("locations")
    start = status.get("startDateStruct", {}).get("date") or ""
    comp = status.get("completionDateStruct", {}).get("date") or ""
    countries = [str(loc.get("country")) for loc in locs or [] if loc.get("country")]
    return Study(
        nct_id=str(ident.get("nctId", "")).strip().upper(),
        title=str(ident.get("briefTitle", "") or ""),
        sponsor=str(
            p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("name") or ""
        ),
        status_code=str(status.get("overallStatus", "") or "").upper(),
        phase=normalise_phase(design.get("phases")),
        conditions=list(p.get("conditionsModule", {}).get("conditions", []) or []),
        interventions=[
            str(i.get("name", ""))
            for i in p.get("armsInterventionsModule", {}).get("interventions", []) or []
            if i.get("name")
        ],
        enrollment=_as_int(design.get("enrollmentInfo", {}).get("count")),
        start_date=parse_date(start),
        completion_date=parse_date(comp, end=True),
        start_raw=start,
        completion_raw=comp,
        site_count=len(locs) if locs is not None else None,
        countries=countries,
        eligibility=str(p.get("eligibilityModule", {}).get("eligibilityCriteria", "") or ""),
        has_results=bool(raw.get("hasResults", False)),
    )


def _from_connector(raw: dict[str, Any]) -> Study:
    """Connector ``normalise_study`` layout, optionally with ``site_count``/``locations``."""
    locs = raw.get("locations")
    site_count = _as_int(raw.get("site_count"))
    countries = [str(c) for c in raw.get("countries", []) or []]
    if isinstance(locs, list):
        site_count = len(locs) if site_count is None else site_count
        countries = countries or [
            str(loc.get("country")) for loc in locs if isinstance(loc, dict) and loc.get("country")
        ]
    status = str(raw.get("status_code") or raw.get("status") or "").upper().replace(" ", "_")
    phases = raw.get("phases") or raw.get("phase")
    ivs = raw.get("interventions", []) or []
    start = str(raw.get("start_date") or "")
    comp = str(raw.get("completion_date") or "")
    return Study(
        nct_id=str(raw.get("nct_id", "")).strip().upper(),
        title=str(raw.get("title", "") or ""),
        sponsor=str(raw.get("sponsor") or ""),
        status_code=status,
        phase=normalise_phase(phases),
        conditions=[str(c) for c in raw.get("conditions", []) or []],
        interventions=[str(i.get("name", "")) if isinstance(i, dict) else str(i) for i in ivs],
        enrollment=_as_int(raw.get("enrollment")),
        start_date=parse_date(start),
        completion_date=parse_date(comp, end=True),
        start_raw=start,
        completion_raw=comp,
        site_count=site_count,
        countries=countries,
        eligibility=str(raw.get("eligibility", "") or ""),
        mechanism=str(raw.get("mechanism", "") or ""),
        has_results=bool(raw.get("has_results", False)),
    )


def _study_list(data: Any, depth: int = 0) -> list[Any]:
    """Find the list of studies in a bare list, ``{'studies': [...]}`` or nested ``data`` keys."""
    if isinstance(data, list):
        return list(data)
    if isinstance(data, dict) and depth < 4:
        studies = data.get("studies")
        if isinstance(studies, list):
            return list(studies)
        if "protocolSection" in data or "nct_id" in data:
            return [data]
        if isinstance(data.get("data"), (dict, list)):
            return _study_list(data["data"], depth + 1)
    raise StudyInputError(
        "unrecognised studies JSON: expected a list, {'studies': [...]} or connector output"
    )


def load_studies(path: Path | str) -> list[Study]:
    """Read studies from a JSON file. Duplicates by NCT id are dropped (first wins)."""
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except OSError as exc:
        raise StudyInputError(f"cannot read {p}: {exc}") from exc
    except ValueError as exc:
        raise StudyInputError(f"{p} is not valid JSON: {exc}") from exc
    out: list[Study] = []
    seen: set[str] = set()
    for item in _study_list(data):
        if not isinstance(item, dict):
            raise StudyInputError("each study must be a JSON object")
        study = _from_raw(item) if "protocolSection" in item else _from_connector(item)
        if study.nct_id in seen:
            continue
        seen.add(study.nct_id)
        out.append(study)
    return out


def load_many(paths: list[Path] | list[str]) -> list[Study]:
    """Read several studies files and merge them, dropping duplicate NCT ids."""
    merged: list[Study] = []
    seen: set[str] = set()
    for path in paths:
        for study in load_studies(path):
            if study.nct_id not in seen:
                seen.add(study.nct_id)
                merged.append(study)
    return merged


def load_mechanism_map(path: Path | str) -> dict[str, str]:
    """YAML or JSON mapping of intervention keyword (case-insensitive) to mechanism label."""
    import yaml

    p = Path(path)
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise StudyInputError(f"cannot read mechanism map {p}: {exc}") from exc
    if not isinstance(data, dict):
        raise StudyInputError("mechanism map must be a mapping of keyword to mechanism")
    return {str(k).lower(): str(v) for k, v in data.items()}
